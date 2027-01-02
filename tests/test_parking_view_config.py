"""The overhead view selects its own detector; anything else fails closed."""

import pytest

from src.parking.occupancy_config import load_parking_occupancy_config


def test_ground_is_the_default(monkeypatch):
    monkeypatch.delenv("ROADSENSE_PARKING_VIEW", raising=False)
    assert load_parking_occupancy_config().detector.model_path == "models/yolov8n.pt"


def test_overhead_uses_the_aerial_detector_and_its_class_numbers(monkeypatch):
    monkeypatch.setenv("ROADSENSE_PARKING_VIEW", "overhead")
    config = load_parking_occupancy_config()
    assert config.detector.model_path.endswith(".onnx")
    assert config.detector.expected_model_sha256
    assert config.detector.class_names[0] == "car"
    assert config.detector.allowed_classes == [0, 1, 2, 3]


def test_unknown_view_is_refused(monkeypatch):
    monkeypatch.setenv("ROADSENSE_PARKING_VIEW", "satellite")
    with pytest.raises(ValueError):
        load_parking_occupancy_config()
