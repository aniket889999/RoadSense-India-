"""K1 in the occupancy job manager: only the assessed clip is processed. Own database and media folder."""
from datetime import datetime, timezone
import hashlib

import cv2
import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from services.api.app.db.base import Base
from services.api.app.models.entities import (
    Camera, CameraStabilityAssessment, ParkingLayoutRevision, ParkingOccupancyJob, ParkingSpace, Site,
)
from services.api.app.services.parking_occupancy_job_manager import ParkingOccupancyJobManager
from src.parking.stability_config import load_stability_config


def clip(path, shade):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (320, 240))
    frame = np.full((240, 320, 3), shade, dtype=np.uint8)
    cv2.rectangle(frame, (40, 60), (140, 180), (255, 255, 255), 3)
    for _ in range(12):
        writer.write(frame)
    writer.release()
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Detector:
    checkpoint_sha256 = "c" * 64
    built = 0

    def __init__(self):
        type(self).built += 1

    def detect_vehicles(self, frame):
        return []


async def run_job(tmp_path, assessed_clip, uploaded_clip, during=None):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'k1.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    config = load_stability_config()
    now = datetime.now(timezone.utc)
    async with sessions() as db:
        db.add(Site(id="site", name="s"))
        db.add(Camera(id="cam", site_id="site", name="c", reference_image_sha256="r" * 64))
        db.add(ParkingLayoutRevision(id="layout", camera_id="cam", revision_number=1, status="VERIFIED",
                                     reference_image_sha256="r" * 64, canonical_sha256="l" * 64))
        db.add(ParkingSpace(id="bay", layout_revision_id="layout", operator_label="A1", polygon_normalized=[
            {"x": 0.1, "y": 0.2}, {"x": 0.5, "y": 0.2}, {"x": 0.5, "y": 0.8}, {"x": 0.1, "y": 0.8}]))
        db.add(CameraStabilityAssessment(
            id="assessment", camera_id="cam", layout_revision_id="layout", layout_canonical_sha256="l" * 64,
            reference_image_sha256="r" * 64, video_sha256=assessed_clip, config_sha256=config.config_sha256,
            thresholds_snapshot=config.thresholds_snapshot, status="COMPLETE", aggregate_decision="STABLE",
            operational_gate="ALLOWED", created_at=now))
        db.add(ParkingOccupancyJob(id="job", camera_id="cam", site_id="site", status="QUEUED"))
        await db.commit()

    Detector.built = 0

    def detector():
        if during:
            during()
        return Detector()

    manager = ParkingOccupancyJobManager(detector_factory=detector, db_session_factory=sessions,
                                         media_root=tmp_path / "media")
    await manager.submit_occupancy_job("job", "cam", "site", uploaded_clip)
    async with sessions() as db:
        job = (await db.execute(select(ParkingOccupancyJob))).scalar_one()
    await engine.dispose()
    return job


def published(tmp_path):
    return [p.name for p in (tmp_path / "media").rglob("*") if p.is_file()]


@pytest.mark.asyncio
async def test_the_assessed_clip_is_processed_and_bound(tmp_path):
    sha = clip(tmp_path / "a.mp4", 60)
    job = await run_job(tmp_path, sha, tmp_path / "a.mp4")
    assert (job.status, job.input_video_sha256, job.stability_assessment_id) == ("COMPLETE", sha, "assessment"), job.failure_message
    assert Detector.built == 1 and published(tmp_path)


@pytest.mark.asyncio
async def test_a_swapped_clip_never_reaches_the_detector_or_publishes_counts(tmp_path):
    sha = clip(tmp_path / "a.mp4", 60)
    clip(tmp_path / "b.mp4", 90)
    job = await run_job(tmp_path, sha, tmp_path / "b.mp4")
    assert job.status == "BLOCKED_BY_STABILITY_GATE" and any("K1_VIDEO_MISMATCH" in r for r in job.gate_reasons)
    assert Detector.built == 0 and job.total_bays == 0 and published(tmp_path) == []


@pytest.mark.asyncio
async def test_a_clip_changed_during_processing_is_not_published(tmp_path):
    sha = clip(tmp_path / "a.mp4", 60)
    target = tmp_path / "a.mp4"
    job = await run_job(tmp_path, sha, target, during=lambda: target.open("ab").write(b"x"))
    assert job.status == "BLOCKED_BY_STABILITY_GATE" and any("changed during" in r for r in job.gate_reasons)
    assert published(tmp_path) == []
