"""Road model views and short-lived image motion estimates for the replay only."""
from __future__ import annotations

from collections import deque
import cv2
import numpy as np

_FIELDS = ("x_min", "y_min", "x_max", "y_max")


def _tile_windows(width, height):
    # 2x2 windows with a quarter frame of overlap at each internal seam.
    w, h = (5 * width + 7) // 8, (5 * height + 7) // 8
    return [(x, y, w, h) for y in (0, height - h) for x in (0, width - w)]


def detect_road_boxes(model, frame, threshold, iou, device, *, detailed, grid=False):
    full, tiles = predict_views(model, frame, threshold, iou, device, detailed=detailed, grid=grid)
    if grid:
        return merge_grid(full, tiles, iou)
    return merge_views(full, iou) if detailed else full


def predict_views(model, frame, threshold, iou, device, *, detailed, grid):
    """Return separate full-frame and tile proposals in oriented source pixels."""
    detailed = detailed or grid
    h, w = frame.shape[:2]
    windows = _tile_windows(w, h) if grid and min(h, w) >= 64 else []
    if detailed:
        # The detector was trained on square road images. Include a luminance
        # view for low contrast, and undo the mirrored view in source pixels.
        square = cv2.resize(frame, (640, 640), interpolation=cv2.INTER_LINEAR)
        gray = cv2.cvtColor(cv2.cvtColor(square, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        source = [square, gray, cv2.flip(square, 1)]
    else:
        source = frame.copy()
    if windows:
        for x, y, tw, th in windows:
            crop = frame[y:y + th, x:x + tw]
            source.append(cv2.resize(crop, (640, 640), interpolation=cv2.INTER_LINEAR))
    results = model.predict(source=source, conf=threshold, iou=iou, imgsz=640,
                            device=device, verbose=False)
    full_count = 3 if detailed else 1
    if len(results) != full_count + len(windows) or any(r.boxes is None for r in results):
        raise RuntimeError("Road detector returned incomplete results")
    full, tiles = [], []
    for view, result in enumerate(results):
        for box in result.boxes:
            x1, y1, x2, y2 = map(float, box.xyxy[0].tolist())
            score = float(box.conf[0].item())
            if not np.isfinite([x1, y1, x2, y2, score]).all() or not threshold <= score <= 1:
                continue
            tile = view >= full_count
            if tile:
                left, top, tw, th = windows[view - full_count]
                # A box clipped by an internal seam is better covered by a neighbour.
                if ((left and x1 < 4) or (top and y1 < 4) or
                        (left + tw < w and x2 > 636) or (top + th < h and y2 > 636)):
                    continue
                x1, x2 = left + x1*tw/640, left + x2*tw/640
                y1, y2 = top + y1*th/640, top + y2*th/640
            elif detailed:
                if view == 2:
                    x1, x2 = 640 - x2, 640 - x1
                x1, y1, x2, y2 = x1*w/640, y1*h/640, x2*w/640, y2*h/640
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
            if x2 <= x1 or y2 <= y1:
                continue
            # Suppress weak, road-sized regions from augmented views. A single
            # broad outline over multiple lanes obscures the smaller proposals.
            if detailed and score < .20 and (x2-x1 > .36*w or y2-y1 > .30*h):
                continue
            candidates = tiles if tile else full
            candidates.append(dict(x_min=x1, y_min=y1, x_max=x2, y_max=y2,
                                   confidence=score, class_id=int(box.cls[0].item())))
    return full, tiles


def merge_views(candidates, iou):
    if not candidates:
        return candidates
    rects = [[d['x_min'], d['y_min'], d['x_max']-d['x_min'], d['y_max']-d['y_min']] for d in candidates]
    keep = cv2.dnn.NMSBoxes(rects, [d['confidence'] for d in candidates], 0., iou)
    selected = []
    for i in np.asarray(keep).reshape(-1):
        box = candidates[int(i)]
        # Cross-view boxes can nest even when their IoU is small.
        if not any(_overlap(box, old) >= .75 for old in selected):
            selected.append(box)
    return selected


def _overlap(a, b):
    x, y, r, t = (a[k] for k in _FIELDS)
    u, v, s, z = (b[k] for k in _FIELDS)
    intersection = max(0, min(r,s)-max(x,u)) * max(0, min(t,z)-max(y,v))
    return intersection / max(1., min((r-x)*(t-y), (s-u)*(z-v)))


def _refine_boxes(candidates, iou):
    # A second view can correct the edges of a detection. Keep the best
    # observed score rather than adding correlated scores from the same frame.
    seeds = merge_views(candidates, iou)
    groups = [[] for _ in seeds]
    for candidate in candidates:
        matches = []
        for i, seed in enumerate(seeds):
            ratio_x = (candidate["x_max"] - candidate["x_min"]) / (seed["x_max"] - seed["x_min"])
            ratio_y = (candidate["y_max"] - candidate["y_min"]) / (seed["y_max"] - seed["y_min"])
            overlap = _overlap(seed, candidate)
            if candidate is seed:
                matches = [(2., i)]
                break
            if overlap >= .65 and .5 < ratio_x < 2 and .5 < ratio_y < 2:
                matches.append((overlap, i))
        if matches:
            groups[max(matches)[1]].append(candidate)
    refined = []
    for seed, group in zip(seeds, groups):
        weight = sum(b["confidence"] for b in group)
        if len(group) <= 1 or weight <= 0:
            refined.append(seed)
            continue
        coords = {k: sum(b[k] * b["confidence"] for b in group) / weight for k in _FIELDS}
        refined.append(dict(seed, **coords))
    return refined


def merge_grid(full, tiles, iou):
    """Retain whole-frame proposals. Add only distinct local observations."""
    base = _refine_boxes(full, iou)
    extra = [b for b in _refine_boxes(tiles, iou)
             if not any(_overlap(b, other) >= .5 for other in base)]
    return sorted(base + extra, key=lambda b: -b["confidence"])


def _move(previous, current, box, scale):
    """Estimate local motion. Require matching corners in both directions."""
    x, y, r, t = (box[k] * scale for k in _FIELDS)
    left, top = max(0, int(x)), max(0, int(y))
    patch = previous[top:int(t), left:int(r)]
    if min(patch.shape) < 6:
        return None
    points = cv2.goodFeaturesToTrack(patch, 40, .025, 4)
    if points is None or len(points) < 6:
        return None
    points += (left, top)
    opts = dict(winSize=(21, 21), maxLevel=3)
    forward, ok, error = cv2.calcOpticalFlowPyrLK(previous, current, points, None, **opts)
    if forward is None:
        return None
    back, good, _ = cv2.calcOpticalFlowPyrLK(current, previous, forward, None, **opts)
    if back is None:
        return None
    valid = ((ok & good).ravel() > 0) & (error.ravel() < 26)
    valid &= np.linalg.norm((points-back).reshape(-1, 2), axis=1) < 1.25
    if valid.sum() < max(5, len(points)*.5):
        return None
    matrix, inliers = cv2.estimateAffinePartial2D(points[valid], forward[valid],
                                                ransacReprojThreshold=2, maxIters=100)
    if matrix is None or inliers.sum() < max(5, valid.sum()*.7):
        return None
    zoom = np.linalg.norm(matrix[:, 0])
    if not .84 <= zoom <= 1.19 or abs(matrix[1, 0]) > .15:
        return None
    center = np.array([(x+r)/2, (y+t)/2])
    c = matrix[:, :2] @ center + matrix[:, 2]
    if np.linalg.norm(c - center) > .15 * current.shape[1]:
        return None
    delta = np.array([r-x, t-y]) * zoom / 2
    start = np.maximum(c - delta, 0)
    end = np.minimum(c + delta, current.shape[::-1])
    if np.any(end - start < 1.5 * delta):
        return None
    coords = np.r_[start, end] / scale
    if coords[2] - coords[0] > .5 * current.shape[1] / scale:
        return None
    return dict(box, **dict(zip(_FIELDS, map(float, coords))), motion_only=True)


class ReplayMarkers:
    """Bounded look-ahead. Predictions stay immutable and never include flow positions."""

    def __init__(self, encoder, threshold, max_age=.65):
        self.encoder = encoder
        self.threshold = threshold
        self.max_age = max_age
        self.queue = deque()
        self.visible_frames = 0
        self.motion_frames = 0
        self.display_counts = []

    def _flush_one(self):
        from src.media.frame_pipeline import render_detection_overlays
        index, timestamp, image, _, markers = self.queue.popleft()
        self.visible_frames += int(bool(markers))
        self.motion_frames += int(any(b.get("motion_only") for b in markers))
        self.display_counts.append(len(markers))
        self.encoder.write_frame(render_detection_overlays(
            image, markers, frame_index=index, timestamp_seconds=timestamp,
            confidence_threshold=self.threshold))

    def add(self, index, timestamp, frame, observations):
        h, w = frame.shape[:2]
        scale = min(1., 800 / w)
        gray = cv2.cvtColor(cv2.resize(frame, (round(w*scale), round(h*scale))), cv2.COLOR_BGR2GRAY)
        markers = [dict(b, seen=timestamp) for b in observations]
        while self.queue and timestamp - self.queue[0][1] > self.max_age:
            self._flush_one()
        if self.queue:
            _, _, _, prev, prior = self.queue[-1]
            for previous in prior:
                if not 0 < timestamp - previous["seen"] <= self.max_age:
                    continue
                if any(_overlap(previous, b) > .5 for b in markers):
                    continue
                moved = _move(prev, gray, previous, scale)
                if moved and not any(_overlap(moved, b) > .35 for b in markers):
                    markers.append(moved)
            # Backfill only from an actual observation, never from another estimate.
            for observed in observations:
                newer, box = gray, dict(observed, seen=timestamp)
                for _, _, _, older, targets in reversed(self.queue):
                    if any(_overlap(box, b) > .5 for b in targets):
                        break
                    box = _move(newer, older, box, scale)
                    if not box or any(_overlap(box, b) > .35 for b in targets):
                        break
                    targets.append(box)
                    newer = older
        self.queue.append((index, timestamp, frame, gray, markers))
        # Cap retained pixels even at 4K; retain at least one frame.
        if len(self.queue) >= max(2, min(24, (80 << 20) // (frame.nbytes + gray.nbytes))):
            self._flush_one()

    def finish(self):
        while self.queue:
            self._flush_one()
