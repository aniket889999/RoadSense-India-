"""Road Event Fusion: Temporal, Spatial, and ByteTrack Clustering for Repeated Pothole Detections."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence
from pydantic import BaseModel

from src.tracking.bytetrack_adapter import TrackSummary


class DetectionCandidate(BaseModel):
    id: str | None = None
    frame_index: int
    timestamp_seconds: float
    confidence: float
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    track_id: int | None = None


class ProposedRoadEvent(BaseModel):
    first_seen_seconds: float
    last_seen_seconds: float
    first_frame_index: int
    last_frame_index: int
    representative_detection_id: str | None = None
    representative_confidence: float
    representative_bbox: dict[str, float]
    support_count: int
    track_id: int | None = None
    detections: List[DetectionCandidate] = []


def _compute_iou(box1: tuple[float, float, float, float], box2: tuple[float, float, float, float]) -> float:
    x1_min, y1_min, x1_max, y1_max = box1
    x2_min, y2_min, x2_max, y2_max = box2

    inter_x_min = max(x1_min, x2_min)
    inter_y_min = max(y1_min, y2_min)
    inter_x_max = min(x1_max, x2_max)
    inter_y_max = min(y1_max, y2_max)

    if inter_x_max <= inter_x_min or inter_y_max <= inter_y_min:
        return 0.0

    inter_area = (inter_x_max - inter_x_min) * (inter_y_max - inter_y_min)
    area1 = (x1_max - x1_min) * (y1_max - y1_min)
    area2 = (x2_max - x2_min) * (y2_max - y2_min)
    union_area = area1 + area2 - inter_area

    if union_area <= 0.0:
        return 0.0
    return inter_area / union_area


def _compute_centroid_distance(box1: tuple[float, float, float, float], box2: tuple[float, float, float, float]) -> float:
    c1_x = (box1[0] + box1[2]) / 2.0
    c1_y = (box1[1] + box1[3]) / 2.0
    c2_x = (box2[0] + box2[2]) / 2.0
    c2_y = (box2[1] + box2[3]) / 2.0
    return math.sqrt((c1_x - c2_x) ** 2 + (c1_y - c2_y) ** 2)


def _box(d: "DetectionCandidate") -> tuple[float, float, float, float]:
    return (d.x_min, d.y_min, d.x_max, d.y_max)


def _continues(last: "DetectionCandidate", det: "DetectionCandidate", max_gap: float, min_iou: float,
               max_distance: float) -> bool:
    """Whether ``det`` can be the next sighting of the object last seen as ``last``."""
    if det.frame_index <= last.frame_index or det.timestamp_seconds - last.timestamp_seconds > max_gap:
        return False
    return (_compute_iou(_box(last), _box(det)) >= min_iou
            or _compute_centroid_distance(_box(last), _box(det)) <= max_distance)


def fuse_tracks_into_road_events(
    tracks: Sequence[TrackSummary],
    *,
    min_confidence: float = 0.25,
) -> List[ProposedRoadEvent]:
    """Convert stable ByteTrack tracks into candidate ProposedRoadEvent records."""
    events: List[ProposedRoadEvent] = []

    for track in tracks:
        if not track.is_stable or track.max_confidence < min_confidence:
            continue

        rep_box = track.representative_bbox
        candidates = [
            DetectionCandidate(
                frame_index=obs.frame_number,
                timestamp_seconds=obs.timestamp_seconds,
                confidence=obs.confidence,
                x_min=obs.bbox[0],
                y_min=obs.bbox[1],
                x_max=obs.bbox[2],
                y_max=obs.bbox[3],
                track_id=track.track_id,
            )
            for obs in track.observations
        ]

        event = ProposedRoadEvent(
            first_seen_seconds=track.first_seen_seconds,
            last_seen_seconds=track.last_seen_seconds,
            first_frame_index=track.first_frame,
            last_frame_index=track.last_frame,
            representative_confidence=track.max_confidence,
            representative_bbox={
                "x_min": rep_box[0],
                "y_min": rep_box[1],
                "x_max": rep_box[2],
                "y_max": rep_box[3],
            },
            support_count=track.observation_count,
            track_id=track.track_id,
            detections=candidates,
        )
        events.append(event)

    return sorted(events, key=lambda e: (e.first_seen_seconds, e.first_frame_index))


def cluster_detections_into_road_events(
    detections: Sequence[DetectionCandidate],
    *,
    max_time_gap_seconds: float = 1.5,
    min_iou: float = 0.15,
    max_centroid_distance_px: float = 80.0,
) -> List[ProposedRoadEvent]:
    """Cluster consecutive frame detections into deduplicated Road Events.

    If detections have track_id assigned, they group by track_id first.
    Otherwise, temporal and spatial clustering (IoU or centroid distance) is applied.
    """
    if not detections:
        return []

    # 1. Check if track_ids are present
    tracked_groups: Dict[int, List[DetectionCandidate]] = {}
    untracked_dets: List[DetectionCandidate] = []

    for d in detections:
        if d.track_id is not None:
            tracked_groups.setdefault(d.track_id, []).append(d)
        else:
            untracked_dets.append(d)

    # One segment per track, plus spatial clusters of the detections the tracker left unmatched.
    segments: List[List[DetectionCandidate]] = [
        sorted(group, key=lambda d: (d.timestamp_seconds, d.frame_index)) for group in tracked_groups.values()
    ]
    clusters: List[List[DetectionCandidate]] = []
    for det in sorted(untracked_dets, key=lambda d: (d.timestamp_seconds, d.frame_index)):
        for cluster in reversed(clusters):
            if _continues(cluster[-1], det, max_time_gap_seconds, min_iou, max_centroid_distance_px):
                cluster.append(det)
                break
        else:
            clusters.append([det])

    # A tracker often breaks one pothole into pieces (a first sighting, a miss, a fast jump). Join a
    # piece to the nearest chain that ended just before it; pieces seen at the same time stay apart.
    chains: List[List[DetectionCandidate]] = []
    for segment in sorted(segments + clusters, key=lambda g: (g[0].timestamp_seconds, g[0].frame_index)):
        head = segment[0]
        near = [c for c in chains
                if _continues(c[-1], head, max_time_gap_seconds, min_iou, max_centroid_distance_px)]
        if near:
            min(near, key=lambda c: _compute_centroid_distance(_box(c[-1]), _box(head))).extend(segment)
        else:
            chains.append(list(segment))

    road_events: List[ProposedRoadEvent] = []
    for chain in chains:
        best_det = max(chain, key=lambda d: d.confidence)
        ids = [d.track_id for d in chain if d.track_id is not None]
        road_events.append(ProposedRoadEvent(
            first_seen_seconds=chain[0].timestamp_seconds,
            last_seen_seconds=chain[-1].timestamp_seconds,
            first_frame_index=chain[0].frame_index,
            last_frame_index=chain[-1].frame_index,
            representative_detection_id=best_det.id,
            representative_confidence=best_det.confidence,
            representative_bbox={
                "x_min": best_det.x_min, "y_min": best_det.y_min,
                "x_max": best_det.x_max, "y_max": best_det.y_max,
            },
            support_count=len(chain),
            track_id=max(set(ids), key=ids.count) if ids else None,
            detections=chain,
        ))

    return sorted(road_events, key=lambda e: (e.first_seen_seconds, e.first_frame_index))
