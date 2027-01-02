"""K1: may this occupancy evidence be used, and may it be called current?

Pure functions over values the caller has already read. Contract: docs/parking/k1_evidence_contract.md.
Capacity comes from one job and the assessment that job names. Anything missing or different makes it
unavailable; an older job is never substituted.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Optional

CURRENT = "current"
HISTORICAL = "historical_estimate"
UNAVAILABLE = "unavailable"

MAX_ASSESSMENT_AGE_SECONDS = 86400.0
MAX_OCCUPANCY_AGE_SECONDS = 300.0
FUTURE_TOLERANCE_SECONDS = 10.0
# Empty until the owner decides which capture-time sources to trust, so nothing is "current".
TRUSTED_CAPTURE_SOURCES: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CameraState:
    """What is in force now."""
    camera_id: str
    reference_image_sha256: Optional[str]
    layout_revision_id: Optional[str]      # the VERIFIED layout
    layout_sha256: Optional[str]
    stability_config_sha256: Optional[str]


@dataclass(frozen=True)
class AssessmentEvidence:
    assessment_id: str
    camera_id: str
    status: Optional[str]
    decision: Optional[str]
    operational_gate: Optional[str]
    created_at: Optional[datetime]
    video_sha256: Optional[str]
    reference_image_sha256: Optional[str]
    layout_revision_id: Optional[str]
    layout_sha256: Optional[str]
    config_sha256: Optional[str]


@dataclass(frozen=True)
class JobEvidence:
    job_id: str
    camera_id: str
    status: Optional[str]
    gate_decision: Optional[str]
    created_at: Optional[datetime]
    completed_at: Optional[datetime]
    input_video_sha256: Optional[str]
    reference_image_sha256: Optional[str]
    layout_revision_id: Optional[str]
    layout_sha256: Optional[str]
    stability_assessment_id: Optional[str]
    captured_at: Optional[datetime] = None          # columns arrive with C1
    captured_at_source: Optional[str] = None


@dataclass(frozen=True)
class EvidenceDecision:
    label: str
    reason_codes: tuple[str, ...]
    missing_fields: tuple[str, ...] = ()
    future_fields: tuple[str, ...] = ()
    age_seconds: Optional[float] = None    # only with a trusted capture time


class _Findings:
    def __init__(self) -> None:
        self.codes: list[str] = []
        self.missing: list[str] = []
        self.future: list[str] = []

    def add(self, code: str) -> None:
        if code not in self.codes:
            self.codes.append(code)

    def lacking(self, field: str) -> None:
        self.add("K1_MISSING_IDENTITY")
        self.missing.append(field)

    def same(self, code: str, values: dict) -> None:
        """Every named value must be present and equal; a missing one never counts as equal."""
        for field, value in values.items():
            if not value:
                self.lacking(field)
        if len({value for value in values.values() if value}) > 1:
            self.add(code)

    def age(self, field: str, value: Optional[datetime], now: datetime) -> Optional[float]:
        if value is None:
            self.lacking(field)
            return None
        seconds = (_utc(now) - _utc(value)).total_seconds()
        if seconds < -FUTURE_TOLERANCE_SECONDS:
            self.add("K1_FUTURE_TIMESTAMP")
            self.future.append(field)
        return seconds


def _utc(value: datetime) -> datetime:
    """Database times come back without a zone and are UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _check_assessment(found: _Findings, state: CameraState, assessment: AssessmentEvidence,
                      now: datetime, max_age: float) -> None:
    if assessment.camera_id != state.camera_id:
        found.add("K1_CAMERA_MISMATCH")
    if (assessment.status, assessment.decision, assessment.operational_gate) != ("COMPLETE", "STABLE", "ALLOWED"):
        found.add("K1_ASSESSMENT_NOT_ELIGIBLE")
    age = found.age("assessment.created_at", assessment.created_at, now)
    if age is not None and age > max_age:
        found.add("K1_ASSESSMENT_EXPIRED")
    found.same("K1_STABILITY_CONFIG_MISMATCH", {
        "assessment.config_sha256": assessment.config_sha256,
        "current.stability_config_sha256": state.stability_config_sha256})


def _result(found: _Findings) -> EvidenceDecision:
    return EvidenceDecision(UNAVAILABLE, tuple(found.codes), tuple(found.missing), tuple(found.future))


def check_clip(state: CameraState, assessment: Optional[AssessmentEvidence], clip_sha256: Optional[str],
               now: datetime, max_assessment_age_seconds: float = MAX_ASSESSMENT_AGE_SECONDS) -> EvidenceDecision:
    """Admission: may this assessment authorize processing exactly these bytes? Allowed when no codes."""
    found = _Findings()
    if assessment is None:
        found.add("K1_ASSESSMENT_NOT_ELIGIBLE")
        return _result(found)
    _check_assessment(found, state, assessment, now, max_assessment_age_seconds)
    found.same("K1_VIDEO_MISMATCH", {"clip.sha256": clip_sha256, "assessment.video_sha256": assessment.video_sha256})
    found.same("K1_REFERENCE_MISMATCH", {
        "current.reference_image_sha256": state.reference_image_sha256,
        "assessment.reference_image_sha256": assessment.reference_image_sha256})
    found.same("K1_LAYOUT_MISMATCH", {"current.layout_revision_id": state.layout_revision_id,
                                      "assessment.layout_revision_id": assessment.layout_revision_id})
    found.same("K1_LAYOUT_MISMATCH", {"current.layout_sha256": state.layout_sha256,
                                      "assessment.layout_sha256": assessment.layout_sha256})
    return _result(found)


def select_job(jobs: Iterable[JobEvidence]) -> Optional[JobEvidence]:
    """The newest COMPLETE job, with a fixed tie-break. Do not fall back to another if it fails."""
    oldest = datetime.min.replace(tzinfo=timezone.utc)

    def order(job: JobEvidence):
        created = _utc(job.created_at) if job.created_at else oldest
        return (_utc(job.completed_at) if job.completed_at else created, created, job.job_id)

    return max((job for job in jobs if job.status == "COMPLETE"), key=order, default=None)


def evaluate_evidence(state: CameraState, job: Optional[JobEvidence], assessment: Optional[AssessmentEvidence],
                      now: datetime,
                      max_assessment_age_seconds: float = MAX_ASSESSMENT_AGE_SECONDS) -> EvidenceDecision:
    """Read: label the selected job. `assessment` is the row named by job.stability_assessment_id."""
    if job is None:
        return EvidenceDecision(UNAVAILABLE, ("K1_NO_JOB",))
    found = _Findings()
    if job.camera_id != state.camera_id:
        found.add("K1_CAMERA_MISMATCH")
    if job.status != "COMPLETE" or job.gate_decision != "ALLOWED":
        found.add("K1_JOB_NOT_ELIGIBLE")
    found.age("job.completed_at", job.completed_at, now)
    if not job.stability_assessment_id:
        found.lacking("job.stability_assessment_id")
    if assessment is None or assessment.assessment_id != job.stability_assessment_id:
        found.add("K1_ASSESSMENT_NOT_ELIGIBLE")
        assessment = None
    else:
        _check_assessment(found, state, assessment, now, max_assessment_age_seconds)

    def named(field: str, attribute: str) -> dict:
        values = {f"job.{field}": getattr(job, attribute)}
        if assessment is not None:
            values[f"assessment.{field}"] = getattr(assessment, attribute)
        return values

    if assessment is not None:
        found.same("K1_VIDEO_MISMATCH", {"job.input_video_sha256": job.input_video_sha256,
                                         "assessment.video_sha256": assessment.video_sha256})
    elif not job.input_video_sha256:
        found.lacking("job.input_video_sha256")
    found.same("K1_REFERENCE_MISMATCH", {"current.reference_image_sha256": state.reference_image_sha256,
                                         **named("reference_image_sha256", "reference_image_sha256")})
    found.same("K1_LAYOUT_MISMATCH", {"current.layout_revision_id": state.layout_revision_id,
                                      **named("layout_revision_id", "layout_revision_id")})
    found.same("K1_LAYOUT_MISMATCH", {"current.layout_sha256": state.layout_sha256,
                                      **named("layout_sha256", "layout_sha256")})

    age = None
    if job.captured_at is not None:
        if job.captured_at.tzinfo is None:
            found.lacking("job.captured_at")
        else:
            age = found.age("job.captured_at", job.captured_at, now)
    if found.codes:
        return _result(found)
    if age is None or job.captured_at_source not in TRUSTED_CAPTURE_SOURCES:
        return EvidenceDecision(HISTORICAL, ())
    label = CURRENT if age <= MAX_OCCUPANCY_AGE_SECONDS else HISTORICAL
    return EvidenceDecision(label, (), age_seconds=max(age, 0.0))


def assessment_evidence(row) -> AssessmentEvidence:
    """A stored stability assessment row as policy input."""
    return AssessmentEvidence(
        row.id, row.camera_id, row.status, row.aggregate_decision, row.operational_gate, row.created_at,
        row.video_sha256, row.reference_image_sha256, row.layout_revision_id, row.layout_canonical_sha256,
        row.config_sha256,
    )


def job_evidence(row) -> JobEvidence:
    """A stored occupancy job row as policy input. Capture time columns do not exist yet (C1)."""
    return JobEvidence(
        row.id, row.camera_id, row.status, row.gate_decision, row.created_at, row.completed_at,
        row.input_video_sha256, row.reference_image_sha256, row.layout_revision_id, row.layout_canonical_sha256,
        row.stability_assessment_id,
    )
