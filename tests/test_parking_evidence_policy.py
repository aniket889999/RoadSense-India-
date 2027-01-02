"""K1 evidence identity: every mismatch or gap makes the evidence unavailable."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from src.parking import evidence_policy as k1

NOW = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
A, B = "a" * 64, "b" * 64
STATE = k1.CameraState("cam", "ref", "layout", "layout-sha", "cfg")
ASSESSMENT = k1.AssessmentEvidence("as1", "cam", "COMPLETE", "STABLE", "ALLOWED", NOW - timedelta(hours=1),
                                   A, "ref", "layout", "layout-sha", "cfg")
JOB = k1.JobEvidence("job1", "cam", "COMPLETE", "ALLOWED", NOW - timedelta(minutes=10),
                     NOW - timedelta(minutes=5), A, "ref", "layout", "layout-sha", "as1")


def read(job=JOB, assessment=ASSESSMENT, state=STATE):
    return k1.evaluate_evidence(state, job, assessment, NOW)


def test_matching_clip_is_historical_until_a_source_is_trusted(monkeypatch):
    assert k1.check_clip(STATE, ASSESSMENT, A, NOW).reason_codes == ()
    assert read() == k1.EvidenceDecision(k1.HISTORICAL, ())
    fresh = replace(JOB, captured_at=NOW - timedelta(seconds=60), captured_at_source="operator_stated")
    assert read(fresh).label == k1.HISTORICAL and read(fresh).age_seconds is None
    monkeypatch.setattr(k1, "TRUSTED_CAPTURE_SOURCES", frozenset({"operator_stated"}))
    assert (read(fresh).label, read(fresh).age_seconds) == (k1.CURRENT, 60.0)
    old = replace(fresh, captured_at=NOW - timedelta(seconds=301))
    assert read(old).label == k1.HISTORICAL


def test_another_clip_never_authorizes():
    assert k1.check_clip(STATE, ASSESSMENT, B, NOW).reason_codes == ("K1_VIDEO_MISMATCH",)
    assert read(replace(JOB, input_video_sha256=B)).reason_codes == ("K1_VIDEO_MISMATCH",)
    assert read(assessment=replace(ASSESSMENT, assessment_id="as2")).reason_codes == ("K1_ASSESSMENT_NOT_ELIGIBLE",)
    assert k1.check_clip(STATE, None, A, NOW).reason_codes == ("K1_ASSESSMENT_NOT_ELIGIBLE",)


@pytest.mark.parametrize("change, code", [
    ({"camera_id": "other"}, "K1_CAMERA_MISMATCH"),
    ({"decision": "UNSTABLE"}, "K1_ASSESSMENT_NOT_ELIGIBLE"),
    ({"operational_gate": "BLOCKED"}, "K1_ASSESSMENT_NOT_ELIGIBLE"),
    ({"created_at": NOW - timedelta(seconds=86401)}, "K1_ASSESSMENT_EXPIRED"),
    ({"created_at": NOW + timedelta(seconds=11)}, "K1_FUTURE_TIMESTAMP"),
    ({"reference_image_sha256": "new"}, "K1_REFERENCE_MISMATCH"),
    ({"layout_revision_id": "new"}, "K1_LAYOUT_MISMATCH"),
    ({"layout_sha256": "new"}, "K1_LAYOUT_MISMATCH"),
    ({"config_sha256": "new"}, "K1_STABILITY_CONFIG_MISMATCH"),
    ({"video_sha256": None}, "K1_MISSING_IDENTITY"),
])
def test_each_assessment_problem_blocks_admission_and_reading(change, code):
    changed = replace(ASSESSMENT, **change)
    for decision in (k1.check_clip(STATE, changed, A, NOW), read(assessment=changed)):
        assert decision.label == k1.UNAVAILABLE and code in decision.reason_codes


def test_missing_and_future_values_are_named_and_never_equal():
    both_missing = read(replace(JOB, input_video_sha256=None), replace(ASSESSMENT, video_sha256=None))
    assert set(both_missing.missing_fields) == {"job.input_video_sha256", "assessment.video_sha256"}
    assert read(replace(JOB, completed_at=None)).missing_fields == ("job.completed_at",)
    naive = read(replace(JOB, captured_at=datetime(2027, 1, 2, 11, 0)))
    assert naive.missing_fields == ("job.captured_at",)
    ahead = read(replace(JOB, captured_at=NOW + timedelta(seconds=11), captured_at_source="file_metadata"))
    assert (ahead.label, ahead.future_fields) == (k1.UNAVAILABLE, ("job.captured_at",))
    assert read(replace(JOB, captured_at=NOW + timedelta(seconds=9))).label == k1.HISTORICAL
    assert read(state=replace(STATE, layout_revision_id=None, layout_sha256=None)).label == k1.UNAVAILABLE


def test_no_job_and_job_selection():
    assert read(None, None) == k1.EvidenceDecision(k1.UNAVAILABLE, ("K1_NO_JOB",))
    assert read(replace(JOB, gate_decision="BLOCKED")).reason_codes == ("K1_JOB_NOT_ELIGIBLE",)
    newer = replace(JOB, job_id="job2", completed_at=NOW - timedelta(minutes=1), input_video_sha256=B)
    tie = replace(JOB, job_id="job9")
    failed = replace(newer, job_id="job3", status="FAILED", completed_at=NOW)
    assert k1.select_job([JOB, newer, failed]) is newer      # newest, even though it will not match
    assert k1.select_job([tie, JOB]) is tie and k1.select_job([JOB, tie]) is tie
    assert k1.select_job([failed]) is None
