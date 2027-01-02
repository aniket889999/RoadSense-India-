"""One immutable result per drive session. Reruns use a distinct session ID."""
from __future__ import annotations

import asyncio
import hashlib
import math
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
from sqlalchemy import select, update

from services.api.app.core.config import REPO_ROOT, settings
from services.api.app.core.logging import logger
from services.api.app.db.session import async_session_factory
from services.api.app.models.entities import Artifact, DriveSession, RawDetection, RoadEvent
from services.api.app.schemas.session import SessionProcessRequest, SessionProgressEvent
from services.api.app.services import gps_track as gt
from services.api.app.services.event_fusion import DetectionCandidate, cluster_detections_into_road_events
from services.api.app.services.live_manager import ws_manager
from services.api.app.services.model_loader import get_verified_model
from src.media.frame_pipeline import (
    FrameProcessingOptions, extract_evidence_crop, stream_video_frames,
)
from src.media.inspector import inspect_media_file
from src.media.road_markers import ReplayMarkers, detect_road_boxes
from src.parking.video_annotator import FFmpegStreamEncoder
from src.tracking.bytetrack_adapter import ByteTrackAdapter, load_bytetrack_config

ACTIVE = ("reserved", "processing", "validating", "sampling", "model_loading",
          "decoding", "detecting", "tracking", "fusing_events", "encoding")
# The frozen model and the upstream track ID allocator are shared in this process.
_pipeline = asyncio.Semaphore(1)


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


async def transition(db, sid, previous, state, **values):
    result = await db.execute(
        update(DriveSession).where(DriveSession.id == sid, DriveSession.processing_state.in_(previous))
        .values(processing_state=state, **values)
    )
    if result.rowcount != 1:
        await db.rollback()
        return False
    await db.commit()
    return True


async def notify(sid, stage, message, **fields):
    event = SessionProgressEvent(session_id=sid, stage=stage, message=message, **fields)
    await ws_manager.broadcast_progress(sid, event)


def _sample(model, tracker, sid, sha, sample, request, folder, encoder):
    index, timestamp, frame = sample
    candidates = detect_road_boxes(model, frame, request.confidence_threshold,
                                   request.iou_threshold, settings.ROADSENSE_DEVICE,
                                   detailed=request.detailed or request.grid, grid=request.grid)
    rows = [dict(box, id=str(uuid.uuid4()), frame_index=index, timestamp_seconds=timestamp,
                 track_id=None) for box in candidates]
    matches = tracker.update(frame_number=index, timestamp_seconds=timestamp, detections=rows,
                             session_id=sid, model_sha256=sha, frame_shape=frame.shape[:2])
    for match in matches:
        rows[match.detection_index]["track_id"] = match.track_id
    # Capture from the actual source frame before drawing anything. Never index
    # a compact list of sampled images by a (possibly very large) source index.
    if request.apply_privacy_mask:
        strip = frame[:max(1, int(frame.shape[0] * .12))]
        strip[:] = cv2.GaussianBlur(strip, (31, 31), 0)
    for row in rows:
        bbox = tuple(row[key] for key in ("x_min", "y_min", "x_max", "y_max"))
        crop = extract_evidence_crop(frame, bbox)
        if not crop:
            raise RuntimeError("Cannot encode road-event evidence")
        (folder / (row["id"] + ".jpg")).write_bytes(crop)
    encoder.add(index, timestamp, frame, rows)
    return rows


def _finish(encoder, folder, count):
    path = encoder.finish()
    info = inspect_media_file(path, base_dir=folder)
    if info.video_codec != "h264" or info.frame_count != count or not count:
        raise RuntimeError("Encoded replay failed frame count or codec verification")
    return file_digest(path), path.stat().st_size


async def process_video_session(session_id: str, request: SessionProcessRequest) -> None:
    sid = session_id
    start = time.monotonic()
    async with async_session_factory() as db:
        try:
            async with _pipeline:
                if not await transition(db, sid, ("reserved",), "validating"):
                    return
                await notify(sid, "validating", "Checking the clip and model")
                session = await db.get(DriveSession, sid)
                directory = settings.session_dir / sid
                source = directory / "raw_video.mp4"
                if directory.is_symlink() or source.is_symlink() or not source.is_file():
                    raise RuntimeError("Drive source unavailable")
                if await asyncio.to_thread(file_digest, source) != session.source_hash:
                    raise RuntimeError("Drive source changed since upload")
                media = await asyncio.to_thread(inspect_media_file, source, base_dir=settings.session_dir)
                rate = min(media.avg_fps, request.sampling_fps)
                seconds = min(media.duration_seconds - request.window_start_seconds, request.window_duration_seconds)
                if seconds <= 0:
                    raise ValueError("Selected window starts beyond the video")
                expected = min(request.max_frames, math.ceil(seconds * rate))
                model, info = await asyncio.to_thread(get_verified_model)
                cfg = load_bytetrack_config(REPO_ROOT / "configs/tracking/bytetrack_default.yaml")
                tracker = ByteTrackAdapter(cfg, frame_rate=rate)
                opts = FrameProcessingOptions(target_fps=rate, start_seconds=request.window_start_seconds,
                    max_duration_seconds=seconds, max_frames=request.max_frames)
                if not await transition(db, sid, ("validating",), "detecting",
                        source_width=media.width, source_height=media.height, source_fps=media.avg_fps,
                        total_source_frames=media.frame_count, source_duration_seconds=media.duration_seconds,
                        media_metadata=media.to_dict()):
                    return
                frames = stream_video_frames(source, media, opts)
                rows, frame_times = [], []
                with tempfile.TemporaryDirectory(prefix=".drive-", dir=directory) as temp:
                    folder = Path(temp)
                    encoder = None
                    try:
                        while (sample := await asyncio.to_thread(next, frames, None)) is not None:
                            if encoder is None:
                                height, width = sample[2].shape[:2]
                                encoder = FFmpegStreamEncoder(folder / "annotated_replay.mp4", width, height, rate)
                                # Limit the life of low-score grid estimates in crowded scenes.
                                replay = ReplayMarkers(encoder, request.confidence_threshold,
                                                       max_age=.24 if request.grid else .65)
                            chunk = await asyncio.to_thread(_sample, model, tracker, sid, info.checkpoint_sha256,
                                                           sample, request, folder, replay)
                            rows.extend(chunk)
                            frame_times.append(sample[1])
                            n = len(frame_times)
                            if n == 1 or n % 5 == 0:
                                if not await transition(db, sid, ("detecting",), "detecting",
                                        sampled_frames_count=n, total_detections_count=len(rows)):
                                    return
                                await notify(sid, "detecting", f"Inspected {n} frames", processed_frames=n,
                                             total_frames=expected, detections_found=len(rows),
                                             percentage=min(90, 90*n/expected))
                        if encoder is None:
                            raise RuntimeError("No frames decoded for this window")
                        if not await transition(db, sid, ("detecting",), "encoding"):
                            return
                        await notify(sid, "encoding", "Checking replay and preparing evidence", percentage=95)
                        await asyncio.to_thread(replay.finish)
                        digest, size = await asyncio.to_thread(_finish, encoder, folder, len(frame_times))
                    finally:
                        frames.close()
                        if encoder is not None:
                            await asyncio.to_thread(encoder.cleanup)

                    # Tracked and unmatched observations go through the same grouping pass.
                    proposals = cluster_detections_into_road_events([DetectionCandidate(**d) for d in rows])
                    membership = {}
                    events = []
                    evidence = directory / "evidence"
                    evidence.mkdir(exist_ok=False)
                    for proposal in proposals:
                        eid = str(uuid.uuid4())
                        crop_id = proposal.representative_detection_id
                        os.replace(folder / f"{crop_id}.jpg", evidence / f"{eid}.jpg")
                        events.append(RoadEvent(id=eid, session_id=sid,
                            evidence_crop_path=f"sessions/{sid}/evidence/{eid}.jpg",
                            **proposal.model_dump(exclude={"detections"})))
                        membership.update({d.id: eid for d in proposal.detections})
                    provenance = dict(run_id=info.run_id, checkpoint_sha256=info.checkpoint_sha256,
                        tracker_sha256=cfg.config_sha256, git_sha=info.git_sha, device=settings.ROADSENSE_DEVICE,
                        confidence_threshold=request.confidence_threshold, iou_threshold=request.iou_threshold,
                        privacy_masked=request.apply_privacy_mask, sample_times=frame_times, replay_fps=rate,
                        window_start_seconds=request.window_start_seconds, request=request.model_dump(),
                        proposal_filter="wide_low_score_v1" if request.detailed or request.grid else None,
                        overlay_version=2, marked_frames=replay.visible_frames,
                        motion_frames=replay.motion_frames, marker_counts=replay.display_counts,
                        motion_max_seconds=replay.max_age,
                        views=(["square", "luminance", "mirror"] if request.detailed or request.grid else ["native"]),
                        grid="overlap_2x2_v1" if request.grid else None,
                        tracked_count=sum(d["track_id"] is not None for d in rows), candidate_events=len(events))
                    # Cancellation and publication race on the same DB row. Only the
                    # winning transaction may make evidence available for download.
                    result = await db.execute(update(DriveSession).where(
                        DriveSession.id == sid, DriveSession.processing_state == "encoding"
                    ).values(processing_state="complete", sampled_frames_count=len(frame_times),
                        frames_with_detections=len({d["frame_index"] for d in rows}),
                        total_detections_count=len(rows), model_provenance=provenance,
                        completed_at=datetime.now(timezone.utc), processing_duration_seconds=time.monotonic()-start))
                    if result.rowcount != 1:
                        await db.rollback()
                        return
                    # Read the track only now, holding the write lock, so one uploaded during processing counts.
                    track = gt.points_from_json(await db.scalar(
                        select(DriveSession.route_telemetry).where(DriveSession.id == sid)))
                    for road_event in events:
                        position = gt.locate(track, gt.event_time(road_event.first_seen_seconds,
                                                                  road_event.last_seen_seconds))
                        if position:
                            road_event.latitude, road_event.longitude = position
                    db.add_all(events)
                    await db.flush()
                    db.add_all(RawDetection(**row, session_id=sid, road_event_id=membership[row["id"]])
                               for row in rows)
                    db.add(Artifact(session_id=sid, artifact_type="annotated_video",
                        relative_path=f"sessions/{sid}/annotated_replay.mp4", sha256=digest, file_size_bytes=size))
                    os.replace(folder / "annotated_replay.mp4", directory / "annotated_replay.mp4")
                    await db.commit()
                    await notify(sid, "complete", f"{len(events)} candidates for review", percentage=100,
                        processed_frames=len(frame_times), total_frames=len(frame_times), detections_found=len(rows))
        except Exception as exc:
            await db.rollback()
            logger.exception("Drive processing failed", extra={"session_id": sid})
            reason = str(exc).replace(str(settings.session_dir), "[session storage]")[:500]
            if await transition(db, sid, ACTIVE, "failed", error_message=reason,
                                completed_at=datetime.now(timezone.utc)):
                await notify(sid, "failed", reason)
