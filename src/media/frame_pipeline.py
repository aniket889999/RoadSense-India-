"""Bounded OpenCV streaming frame pipeline and visual overlay engine.

Processes video frames sequentially through a memory-bounded streaming generator,
applying orientation correction, visual quality checks, neon-green target overlays,
evidence crops, and optional privacy masking.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Sequence, Tuple
import cv2
import numpy as np

from src.media.inspector import MediaMetadata, inspect_media_file


@dataclass(frozen=True)
class FrameProcessingOptions:
    """Configurable controls for bounded frame streaming."""
    target_fps: float = 5.0
    max_duration_seconds: float = 120.0
    max_frames: int = 300
    start_seconds: float = 0.0
    apply_privacy_mask: bool = False
    confidence_display_threshold: float = 0.25


@dataclass
class ProcessedFrame:
    """A processed video frame ready for display, tracking, and encoding."""
    frame_index: int
    timestamp_seconds: float
    raw_frame_bgr: np.ndarray
    annotated_frame_bgr: np.ndarray
    detections: List[Dict[str, Any]]
    active_tracks: List[Any]


def rotate_frame(frame: np.ndarray, rotation_degrees: int) -> np.ndarray:
    """Apply lossless 90/180/270 degree rotation if indicated by container metadata."""
    if rotation_degrees == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    elif rotation_degrees == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    elif rotation_degrees == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return frame


def stream_video_frames(
    video_path: Path | str,
    metadata: MediaMetadata,
    options: FrameProcessingOptions,
) -> Generator[Tuple[int, float, np.ndarray], None, None]:
    """Yield frames sequentially without loading the full video into memory.

    Yields:
        (frame_index, timestamp_seconds, oriented_bgr_frame)
    """
    cap = cv2.VideoCapture(str(Path(video_path).resolve()))
    if not cap.isOpened():
        raise RuntimeError(f"Unable to open video for streaming: {video_path}")

    try:
        source_fps = metadata.avg_fps if metadata.avg_fps > 0 else 30.0
        rate = min(source_fps, options.target_fps)
        start_frame = math.floor(options.start_seconds * source_fps)
        stop = math.ceil((options.start_seconds + options.max_duration_seconds) * source_fps)
        if metadata.frame_count:
            stop = min(stop, metadata.frame_count)
        # Apply rotation once, including on OpenCV builds which auto-rotate.
        if hasattr(cv2, "CAP_PROP_ORIENTATION_AUTO"):
            cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
        if start_frame and not cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame):
            raise RuntimeError("Video cannot seek to the selected window")
        sample = 0
        target = start_frame
        for index in range(start_frame, stop):
            if sample >= options.max_frames or target >= stop:
                break
            if not cap.grab():
                raise RuntimeError(f"Decoder stopped before expected frame {target}")
            if index != target:
                continue
            ok, frame = cap.retrieve()
            if not ok or frame is None:
                raise RuntimeError(f"Cannot decode source frame {index}")
            yield index, index / source_fps, rotate_frame(frame, metadata.rotation_degrees)
            sample += 1
            target = start_frame + round(sample * source_fps / rate)
    finally:
        cap.release()


def render_detection_overlays(
    frame: np.ndarray,
    detections: Sequence[Dict[str, Any]],
    *,
    frame_index: int,
    timestamp_seconds: float,
    confidence_threshold: float = 0.25,
    apply_privacy_mask: bool = False,
) -> np.ndarray:
    """Render green circular pothole suggestions, track IDs, and HUD banners on a frame copy."""
    canvas = frame.copy()
    height, width = canvas.shape[:2]

    # 1. Optional Privacy Masking (e.g. blur top 12% windscreen region if requested)
    if apply_privacy_mask:
        mask_h = int(height * 0.12)
        top_roi = canvas[0:mask_h, 0:width]
        blurred = cv2.GaussianBlur(top_roi, (31, 31), 0)
        canvas[0:mask_h, 0:width] = blurred

    # Filter detections passing review threshold
    valid_dets = [
        d for d in detections
        if float(d.get("confidence", 0.0)) >= confidence_threshold
    ]

    # A dark outline keeps both shapes readable on asphalt and reflected sky.
    green, gold, ink = (66, 255, 54), (25, 207, 255), (16, 22, 17)
    font = cv2.FONT_HERSHEY_SIMPLEX
    stroke = max(2, min(6, round(width / 380)))
    scale = max(.40, min(.86, width / 2050))
    hud_h = max(25, round(scale * 72))
    for det in valid_dets:
        x, y, r, t = (max(0, min(bound - 1, round(float(det[key])))) for key, bound in
                      zip(("x_min", "y_min", "x_max", "y_max"), (width, height, width, height)))
        if x >= r or y >= t:
            continue
        center = ((x+r)//2, (y+t)//2)
        radius = max(13, math.ceil(math.hypot(r-x, t-y)/2) + stroke*2)
        for color, thickness in [(ink, stroke+3), (green, stroke)]:
            cv2.circle(canvas, center, radius, color, thickness, cv2.LINE_AA)
        for color, thickness in [(ink, stroke+2), (gold, max(2, stroke-1))]:
            cv2.rectangle(canvas, (x,y), (r,t), color, thickness, cv2.LINE_AA)
        flow = det.get("motion_only")
        text = "TRACKED" if flow else f"YOLO  {det['confidence']:.2f}"
        (tw, th), base = cv2.getTextSize(text, font, scale, 1)
        lx = max(6, min(width-tw-10, center[0]-tw//2))
        ly = center[1]-radius-base-9
        if ly < hud_h + th + 5:
            ly = min(height-base-6, center[1]+radius+th+7)
        cv2.rectangle(canvas, (lx-6, ly-th-5), (lx+tw+6, ly+base+2), ink, -1)
        cv2.putText(canvas, text, (lx,ly), font, scale, green if flow else gold, 1, cv2.LINE_AA)

    cv2.rectangle(canvas, (0, 0), (width, hud_h), (19, 21, 15), -1)
    cv2.rectangle(canvas, (0, 0), (stroke+2, hud_h), green, -1)
    cv2.putText(canvas, "ROAD INSPECTION", (14, int(hud_h*.66)), font, scale, green, 1, cv2.LINE_AA)
    if width >= 595:
        cv2.putText(canvas, "POTHOLE CANDIDATES   /   REVIEW REQUIRED",
                    (round(width*.265), int(hud_h*.64)), font, scale*.76, (225,230,225), 1, cv2.LINE_AA)
    info = f"{timestamp_seconds:.2f}s    {len(valid_dets)} marked"
    tw = cv2.getTextSize(info, font, scale*.82, 1)[0][0]
    if width > 340:
        cv2.putText(canvas, info, (width-tw-14,int(hud_h*.65)), font, scale*.82, (235,238,247), 1, cv2.LINE_AA)
    return canvas


def extract_evidence_crop(
    frame: np.ndarray,
    bbox: tuple[float, float, float, float],
    padding_factor: float = 0.25,
) -> bytes:
    """Extract a padded high-resolution JPEG crop of a detected pothole."""
    h, w = frame.shape[:2]
    x_min, y_min, x_max, y_max = bbox

    box_w = x_max - x_min
    box_h = y_max - y_min

    pad_x = box_w * padding_factor
    pad_y = box_h * padding_factor

    crop_x1 = max(0, int(round(x_min - pad_x)))
    crop_y1 = max(0, int(round(y_min - pad_y)))
    crop_x2 = min(w, int(round(x_max + pad_x)))
    crop_y2 = min(h, int(round(y_max + pad_y)))

    if crop_x2 <= crop_x1 or crop_y2 <= crop_y1:
        crop_x1, crop_y1, crop_x2, crop_y2 = 0, 0, min(100, w), min(100, h)

    crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]
    success, buffer = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    if not success:
        return b""
    return buffer.tobytes()
