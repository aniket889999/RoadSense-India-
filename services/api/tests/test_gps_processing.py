"""A GPS track attached to a drive places the events that processing creates. Synthetic video and track."""
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from services.api.app.services import video_processor

TRACK = b"t,lat,lon\n0,18.5200,73.8560\n10,18.5205,73.8565\n"  # invented coordinates


class Model:
    def predict(self, source, **_):
        box = SimpleNamespace(xyxy=np.array([[40.0, 60.0, 120.0, 140.0]]), cls=np.array([0]), conf=np.array([0.9]))
        return [SimpleNamespace(boxes=[box])]


def clip(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (320, 240))
    for _ in range(20):
        writer.write(np.full((240, 320, 3), 90, dtype=np.uint8))
    writer.release()
    return path.read_bytes()


async def drive_with_track(client, tmp_path):
    video = clip(tmp_path / "synthetic.mp4")
    sid = (await client.post("/api/v1/sessions/upload",
                             files={"file": ("synthetic.mp4", video, "video/mp4")})).json()["id"]
    placed = await client.post(f"/api/v1/sessions/{sid}/gps-track",
                               files={"file": ("t.csv", TRACK, "text/csv")}, data={"offset_seconds": "0"})
    assert placed.status_code == 200, placed.text
    return sid


async def located(client, sid):
    features = (await client.get(f"/api/v1/sessions/{sid}/geojson")).json()["features"]
    return [f["properties"]["kind"] for f in features]


@pytest.fixture
def fake_model(monkeypatch):
    info = SimpleNamespace(run_id="fake", checkpoint_sha256="f" * 64, git_sha="test")
    monkeypatch.setattr(video_processor, "get_verified_model", lambda: (Model(), info))


@pytest.mark.asyncio
async def test_events_from_processing_are_placed_on_the_attached_track(client, fake_model, tmp_path):
    sid = await drive_with_track(client, tmp_path)
    assert (await client.post(f"/api/v1/sessions/{sid}/process", json={})).status_code == 202
    state = (await client.get(f"/api/v1/sessions/{sid}")).json()
    assert state["processing_state"] == "complete", state["error_message"]
    assert await located(client, sid) == ["route", "road_event"]


@pytest.mark.asyncio
async def test_a_rerun_keeps_the_track(client, fake_model, tmp_path):
    sid = await drive_with_track(client, tmp_path)
    await client.post(f"/api/v1/sessions/{sid}/process", json={})
    rerun = await client.post(f"/api/v1/sessions/{sid}/rerun", json={})
    assert rerun.status_code == 202, rerun.text
    new = rerun.json()["session_id"]
    assert new != sid and await located(client, new) == ["route", "road_event"]
