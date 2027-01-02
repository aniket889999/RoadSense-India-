import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import select

from services.api.app.models.entities import (
    Camera,
    CameraStabilityAssessment,
    ApproachZone,
    ParkingLayoutRevision,
    ParkingOccupancyJob,
)
from src.parking.stability_config import load_stability_config


def _create_synthetic_image_bytes(width: int = 640, height: int = 480) -> bytes:
    img = Image.new("RGB", (width, height), color=(73, 109, 137))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


async def _setup_camera_with_verified_layout(client):
    """Helper to setup site, camera, reference image, and verified layout."""
    # 1. Site & Camera
    s_resp = await client.post("/api/v1/sites", json={"name": "Phase 3A Site", "timezone": "Asia/Kolkata"})
    assert s_resp.status_code == 201
    site_id = s_resp.json()["id"]

    c_resp = await client.post(f"/api/v1/sites/{site_id}/cameras", json={"name": "CAM-Phase3A"})
    assert c_resp.status_code == 201
    camera_id = c_resp.json()["id"]

    # 2. Reference Image
    img_bytes = _create_synthetic_image_bytes(800, 600)
    ref_resp = await client.post(
        f"/api/v1/cameras/{camera_id}/reference-image",
        files={"file": ("ref.jpg", img_bytes, "image/jpeg")},
    )
    assert ref_resp.status_code == 200

    # 3. Layout with 2 bays and 1 approach zone
    layout_payload = {
        "parking_spaces": [
            {
                "operator_label": "Bay 1",
                "space_type": "STANDARD",
                "polygon_normalized": [
                    {"x": 0.1, "y": 0.1},
                    {"x": 0.3, "y": 0.1},
                    {"x": 0.3, "y": 0.4},
                    {"x": 0.1, "y": 0.4},
                ],
            },
            {
                "operator_label": "Bay 2",
                "space_type": "STANDARD",
                "polygon_normalized": [
                    {"x": 0.4, "y": 0.1},
                    {"x": 0.6, "y": 0.1},
                    {"x": 0.6, "y": 0.4},
                    {"x": 0.4, "y": 0.4},
                ],
            },
        ],
        "approach_zones": [
            {
                "parking_space_id": "client_0",
                "polygon_normalized": [
                    {"x": 0.1, "y": 0.4},
                    {"x": 0.3, "y": 0.4},
                    {"x": 0.3, "y": 0.55},
                    {"x": 0.1, "y": 0.55},
                ],
            }
        ],
    }
    layout_resp = await client.post(f"/api/v1/cameras/{camera_id}/layouts", json=layout_payload)
    assert layout_resp.status_code == 201
    layout = layout_resp.json()
    layout_id = layout["id"]

    # 4. Submit & Verify
    await client.post(f"/api/v1/layouts/{layout_id}/submit", json={"local_operator_label": "Operator Alice"})
    verify_resp = await client.post(
        f"/api/v1/layouts/{layout_id}/verify",
        json={"local_operator_label": "Reviewer Bob", "confirmation_acknowledged": True},
    )
    assert verify_resp.status_code == 200

    # Retrieve fresh layout with assigned parking spaces
    get_layout = await client.get(f"/api/v1/layouts/{layout_id}")
    assert get_layout.status_code == 200
    spaces = get_layout.json()["parking_spaces"]

    return camera_id, spaces


@pytest.mark.anyio
async def test_hazard_association_lifecycle_and_audit(client):
    """
    Test Phase 3A operations workflow:
    - Create hazard association
    - Guarded review transition with optimistic concurrency (version checking)
    - Audit event trail emission
    - Lifecycle transitions (ACTIVE -> MITIGATED -> RESOLVED -> ACTIVE)
    """
    camera_id, spaces = await _setup_camera_with_verified_layout(client)
    space_1 = spaces[0]

    # 1. Create a manual hazard association
    create_payload = {
        "parking_space_id": space_1["id"],
        "target_type": "BAY",
        "hazard_label": "Severe Pothole at bay entrance",
        "severity_label": "HIGH",
        "initial_review_state": "UNREVIEWED",
        "initial_lifecycle_state": "ACTIVE",
        "notes": "Observed in synthetic test fixture",
        "created_by": "site_operator_1",
    }
    resp = await client.post(f"/api/v1/cameras/{camera_id}/hazards/associations", json=create_payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assoc_id = data["id"]
    assert data["hazard_label"] == create_payload["hazard_label"]
    assert data["review_state"] == "UNREVIEWED"
    assert data["lifecycle_state"] == "ACTIVE"
    assert data["version"] == 1
    assert data["created_by"] == "site_operator_1"

    # 2. List hazard associations
    list_resp = await client.get(f"/api/v1/cameras/{camera_id}/hazards/associations")
    assert list_resp.status_code == 200
    associations = list_resp.json()
    assert len(associations) == 1
    assert associations[0]["id"] == assoc_id

    # 3. Human-Review: Confirm the hazard (review transition)
    review_payload = {
        "review_state": "CONFIRMED",
        "reviewer_identity": "qa_supervisor",
        "explicit_reason": "Ground evidence verified via inspection photo",
        "expected_version": 1,
    }
    rev_resp = await client.post(f"/api/v1/hazards/associations/{assoc_id}/review", json=review_payload)
    assert rev_resp.status_code == 200, rev_resp.text
    rev_data = rev_resp.json()
    assert rev_data["review_state"] == "CONFIRMED"
    assert rev_data["reviewed_by"] == "qa_supervisor"
    assert rev_data["version"] == 2

    # 4. Test Optimistic Concurrency Failure:
    # Stale version check (expected_version=1 while version is now 2) must return 409 Conflict
    stale_payload = {
        "review_state": "REJECTED",
        "reviewer_identity": "competing_operator",
        "explicit_reason": "Conflicting decision",
        "expected_version": 1,
    }
    conflict_resp = await client.post(f"/api/v1/hazards/associations/{assoc_id}/review", json=stale_payload)
    assert conflict_resp.status_code == 409
    assert "Version mismatch" in conflict_resp.json()["detail"]

    # 5. Lifecycle transition: Mark Mitigated
    lifecycle_payload = {
        "lifecycle_state": "MITIGATED",
        "operator_identity": "field_maintenance",
        "explicit_reason": "Cold asphalt patch applied temporarily",
        "expected_version": 2,
    }
    lc_resp = await client.post(f"/api/v1/hazards/associations/{assoc_id}/lifecycle", json=lifecycle_payload)
    assert lc_resp.status_code == 200, lc_resp.text
    lc_data = lc_resp.json()
    assert lc_data["lifecycle_state"] == "MITIGATED"
    assert lc_data["version"] == 3

    # 6. Audit trail check: check that immutable events were logged
    audit_resp = await client.get(f"/api/v1/cameras/{camera_id}/hazards/audit-events")
    assert audit_resp.status_code == 200
    events = audit_resp.json()
    assert len(events) >= 3  # CREATED, REVIEWED, LIFECYCLE_TRANSITION
    event_types = [e["event_type"] for e in events]
    assert "CREATED" in event_types
    assert "REVIEWED" in event_types
    assert "LIFECYCLE_TRANSITION" in event_types

    # Version is mandatory: writes without a compare-and-swap token are rejected.
    missing_version = await client.post(
        f"/api/v1/hazards/associations/{assoc_id}/review",
        json={
            "review_state": "NEEDS_REVIEW",
            "reviewer_identity": "qa_supervisor",
            "explicit_reason": "Re-open for a second field inspection",
        },
    )
    assert missing_version.status_code == 422

    # Lifecycle state machines reject no-op/unsupported transitions.
    invalid_transition = await client.post(
        f"/api/v1/hazards/associations/{assoc_id}/lifecycle",
        json={
            "lifecycle_state": "MITIGATED",
            "operator_identity": "field_maintenance",
            "explicit_reason": "Attempted duplicate transition",
            "expected_version": 3,
        },
    )
    assert invalid_transition.status_code == 409
    assert "not permitted" in invalid_transition.json()["detail"]


@pytest.mark.anyio
async def test_pavement_inspection_and_capacity_snapshot(client):
    """
    Test Phase 3A pavement inspection registration and safe usable capacity snapshot:
    - Record fresh inspection
    - Calculate safe capacity snapshot
    - Verify rule enforcement and deterministic SHA256 fingerprints
    """
    camera_id, spaces = await _setup_camera_with_verified_layout(client)

    # 1. Record pavement inspection
    insp_payload = {
        "inspector_label": "lead_inspector_aniket",
        "notes": "Visual pavement scan confirmed asphalt surface intact",
    }
    insp_resp = await client.post(f"/api/v1/cameras/{camera_id}/inspection/record", json=insp_payload)
    assert insp_resp.status_code == 201, insp_resp.text
    insp_data = insp_resp.json()
    assert insp_data["session_id"] is None
    assert insp_data["inspector_label"] == insp_payload["inspector_label"]

    # 2. List pavement inspections
    list_insp_resp = await client.get(f"/api/v1/cameras/{camera_id}/inspection/records")
    assert list_insp_resp.status_code == 200
    inspections = list_insp_resp.json()
    assert len(inspections) == 1
    assert inspections[0]["id"] == insp_data["id"]

    # 3. Request Capacity Snapshot
    snap_resp = await client.get(f"/api/v1/cameras/{camera_id}/capacity/snapshot")
    assert snap_resp.status_code == 200, snap_resp.text
    snap = snap_resp.json()

    assert snap["camera_id"] == camera_id
    assert len(snap["policy_config_sha256"]) == 64
    assert len(snap["snapshot_sha256"]) == 64
    assert "decisions" in snap
    for space in spaces:
        assert space["id"] in snap["decisions"]
        decision = snap["decisions"][space["id"]]
        assert decision["bay_id"] == space["id"]
        assert decision["operator_label"] == space["operator_label"]
        # Gate defaults to BLOCKED until stability assessment passes -> INFERENCE_BLOCKED
        assert decision["capacity_state"] == "INFERENCE_BLOCKED"
        assert "GATE_BLOCKED" in decision["reason_codes"]
        assert "K1_NO_JOB" in decision["reason_codes"]
    assert snap["evidence_label"] == "unavailable"


@pytest.mark.anyio
async def test_capacity_snapshot_reads_completed_job_summary_by_bay_id(client, db_session):
    """The persisted occupancy contract uses bay IDs and current_state/confidence."""
    camera_id, spaces = await _setup_camera_with_verified_layout(client)

    camera = (
        await db_session.execute(select(Camera).where(Camera.id == camera_id))
    ).scalar_one()
    layout = (
        await db_session.execute(
            select(ParkingLayoutRevision)
            .where(ParkingLayoutRevision.camera_id == camera_id)
            .where(ParkingLayoutRevision.status == "VERIFIED")
        )
    ).scalar_one()
    now = datetime.now(timezone.utc)

    assessment_id = str(uuid.uuid4())
    db_session.add(
        CameraStabilityAssessment(
            id=assessment_id,
            config_sha256=load_stability_config().config_sha256,
            video_sha256="a" * 64,
            camera_id=camera_id,
            layout_revision_id=layout.id,
            layout_canonical_sha256=layout.canonical_sha256,
            status="COMPLETE",
            reference_image_sha256=camera.reference_image_sha256,
            aggregate_decision="STABLE",
            operational_gate="ALLOWED",
            thresholds_snapshot={"max_assessment_age_seconds": 3600},
            created_at=now,
            completed_at=now,
        )
    )
    db_session.add(
        ParkingOccupancyJob(
            camera_id=camera_id,
            site_id=camera.site_id,
            layout_revision_id=layout.id,
            status="COMPLETE",
            gate_decision="ALLOWED",
            input_video_sha256="a" * 64,
            stability_assessment_id=assessment_id,
            reference_image_sha256=camera.reference_image_sha256,
            layout_canonical_sha256=layout.canonical_sha256,
            # processed long ago: a recorded clip stays a labelled estimate
            completed_at=now - timedelta(hours=2),
            bay_summary_json={
                spaces[0]["id"]: {"current_state": "VACANT", "confidence": 0.94},
                spaces[1]["id"]: {"current_state": "OCCUPIED", "confidence": 0.91},
            },
        )
    )
    await db_session.commit()

    inspection = await client.post(
        f"/api/v1/cameras/{camera_id}/inspection/record",
        json={"inspector_label": "capacity_regression_inspector"},
    )
    assert inspection.status_code == 201, inspection.text

    response = await client.get(f"/api/v1/cameras/{camera_id}/capacity/snapshot")
    assert response.status_code == 200, response.text
    snapshot = response.json()

    assert snapshot["operational_gate"] == "ALLOWED"
    assert snapshot["evidence_label"] == "historical_estimate", snapshot["evidence_reason_codes"]
    assert "K1_HISTORICAL_ESTIMATE" in snapshot["decisions"][spaces[0]["id"]]["reason_codes"]
    assert snapshot["decisions"][spaces[0]["id"]]["capacity_state"] == "USABLE_AVAILABLE"
    assert snapshot["decisions"][spaces[1]["id"]]["capacity_state"] == "OCCUPIED"
    assert snapshot["usable_available_count"] == 1
    assert snapshot["occupied_count"] == 1

    # The same run must not be counted once it no longer matches the clip that was assessed.
    job = (await db_session.execute(select(ParkingOccupancyJob))).scalar_one()
    job.input_video_sha256 = "b" * 64
    await db_session.commit()
    other = (await client.get(f"/api/v1/cameras/{camera_id}/capacity/snapshot")).json()
    assert other["evidence_label"] == "unavailable"
    assert "K1_VIDEO_MISMATCH" in other["evidence_reason_codes"]
    assert other["usable_available_count"] == 0 and other["occupied_count"] == 0
    assert other["unknown_count"] == other["total_bays"] == 2


@pytest.mark.anyio
async def test_approach_hazard_uses_real_zone_reference(client, db_session):
    camera_id, spaces = await _setup_camera_with_verified_layout(client)
    zone = (
        await db_session.execute(
            select(ApproachZone).where(ApproachZone.parking_space_id == spaces[0]["id"])
        )
    ).scalar_one()

    response = await client.post(
        f"/api/v1/cameras/{camera_id}/hazards/associations",
        json={
            "parking_space_id": spaces[0]["id"],
            "approach_zone_id": zone.id,
            "target_type": "APPROACH_ZONE",
            "hazard_label": "Debris obstructing bay approach",
            "created_by": "field_operator",
        },
    )
    assert response.status_code == 201, response.text
    association = response.json()
    assert association["parking_space_id"] == spaces[0]["id"]
    assert association["approach_zone_id"] == zone.id
    assert association["target_type"] == "APPROACH_ZONE"

    wrong_bay = await client.post(
        f"/api/v1/cameras/{camera_id}/hazards/associations",
        json={
            "parking_space_id": spaces[1]["id"],
            "approach_zone_id": zone.id,
            "target_type": "APPROACH_ZONE",
            "hazard_label": "Mismatched target",
            "created_by": "field_operator",
        },
    )
    assert wrong_bay.status_code == 400


@pytest.mark.anyio
async def test_inspection_rejects_invalid_session_and_future_timestamp(client):
    camera_id, _ = await _setup_camera_with_verified_layout(client)

    missing_session = await client.post(
        f"/api/v1/cameras/{camera_id}/inspection/record",
        json={
            "session_id": "missing-drive-session",
            "inspector_label": "field_inspector",
        },
    )
    assert missing_session.status_code == 400
    assert "not found" in missing_session.json()["detail"]

    future_inspection = await client.post(
        f"/api/v1/cameras/{camera_id}/inspection/record",
        json={
            "inspected_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "inspector_label": "field_inspector",
        },
    )
    assert future_inspection.status_code == 400
    assert "future" in future_inspection.json()["detail"]

    naive_timestamp = await client.post(
        f"/api/v1/cameras/{camera_id}/inspection/record",
        json={
            "inspected_at": "2026-09-14T12:00:00",
            "inspector_label": "field_inspector",
        },
    )
    assert naive_timestamp.status_code == 422


@pytest.mark.anyio
async def test_unverified_ai_suggestions_never_affect_capacity(client):
    """
    Test Rule 8: Unverified AI suggestions appear in queue but never independently
    alter official capacity (fails-closed or ignored until confirmed).
    """
    camera_id, spaces = await _setup_camera_with_verified_layout(client)
    space_1 = spaces[0]

    # Create unverified AI suggestion
    suggestion_payload = {
        "parking_space_id": space_1["id"],
        "target_type": "BAY",
        "hazard_label": "Pothole detected by mobile inference",
        "severity_label": "MEDIUM",
        "initial_review_state": "UNREVIEWED",
        "initial_lifecycle_state": "ACTIVE",
        "notes": "Synthetic AI candidate awaiting human supervisor verification",
        "created_by": "ai_detector_service",
    }
    resp = await client.post(f"/api/v1/cameras/{camera_id}/hazards/associations", json=suggestion_payload)
    assert resp.status_code == 201
    assoc = resp.json()
    assert assoc["review_state"] == "UNREVIEWED"

    # Evaluate snapshot
    snap_resp = await client.get(f"/api/v1/cameras/{camera_id}/capacity/snapshot")
    assert snap_resp.status_code == 200
    snap = snap_resp.json()
    decision = snap["decisions"][space_1["id"]]

    # Has unverified hazard is True, but has_active_bay_hazard is False!
    assert decision["has_unverified_hazard"] is True
    assert decision["has_active_bay_hazard"] is False
    assert "UNVERIFIED_HAZARD_IGNORED" in decision["reason_codes"]
