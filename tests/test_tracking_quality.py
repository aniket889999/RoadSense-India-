"""Tracking quality on synthetic detections with known answers: one event per real pothole.

Mirrors the road pipeline: ByteTrack assigns IDs per sampled frame, then event fusion groups detections.
"""
from pathlib import Path

import pytest

from services.api.app.services.event_fusion import DetectionCandidate, cluster_detections_into_road_events
from src.tracking.bytetrack_adapter import ByteTrackAdapter, load_bytetrack_config

FPS = 5.0
CONFIG = Path(__file__).resolve().parents[1] / "configs/tracking/bytetrack_default.yaml"


def approach(start_frame, x, frames=8, confidence=0.6):
    """A pothole coming toward the camera: lower in the image and larger on each sampled frame."""
    return {start_frame + i: (x - 4 * i, 220 + 14 * i, x + 40 + 6 * i, 250 + 18 * i, confidence) for i in range(frames)}


def events_for(objects, during=None):
    """Run the pipeline and return, for every proposed event, the set of real objects inside it."""
    tracker = ByteTrackAdapter(load_bytetrack_config(CONFIG), frame_rate=FPS)
    candidates, truth = [], {}
    for frame in range(max(max(o) for o in objects) + 1):
        if during:
            during(frame)
        rows, names = [], []
        for name, boxes in enumerate(objects):
            if frame in boxes:
                x1, y1, x2, y2, confidence = boxes[frame]
                rows.append(dict(id=f"{name}-{frame}", frame_index=frame, timestamp_seconds=frame / FPS, class_id=0,
                                 confidence=confidence, x_min=x1, y_min=y1, x_max=x2, y_max=y2, track_id=None))
                names.append(name)
        for match in tracker.update(frame_number=frame, timestamp_seconds=frame / FPS, detections=rows,
                                    session_id="s", frame_shape=(720, 1280)):
            rows[match.detection_index]["track_id"] = match.track_id
        for row, name in zip(rows, names):
            truth[row["id"]] = name
        candidates += [DetectionCandidate(**row) for row in rows]
    return [sorted({truth[d.id] for d in event.detections}) for event in cluster_detections_into_road_events(candidates)]


def another_session_starts_at(frame_number):
    def during(frame):
        if frame == frame_number:
            ByteTrackAdapter(load_bytetrack_config(CONFIG))
    return during


def gapped(boxes, *missing):
    return {frame: box for i, (frame, box) in enumerate(boxes.items()) if i not in missing}


SCENARIOS = {
    "one pothole seen from the start": ([approach(0, 300)], None),
    "one pothole appearing mid-drive": ([approach(6, 300)], None),
    "two side by side, mid-drive": ([approach(6, 250), approach(6, 800)], None),
    "missed for two samples": ([gapped(approach(5, 300, 10), 4, 5)], None),
    "same spot, three seconds later": ([approach(2, 300, 6), approach(23, 300, 6)], None),
    "weak detections, confidence 0.3": ([approach(6, 300, confidence=0.3)], None),
    "another tracker created mid-drive": ([approach(2, 200, 6), approach(40, 900, 6)], another_session_starts_at(30)),
}


@pytest.mark.parametrize("name", SCENARIOS)
def test_one_event_per_real_pothole(name):
    objects, during = SCENARIOS[name]
    assert sorted(events_for(objects, during)) == [[i] for i in range(len(objects))]
