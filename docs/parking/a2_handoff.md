# A2 handoff to Codex (C1)

Contract: K1 (`docs/parking/k1_evidence_contract.md` at `bd98c97`). Based on `bc3d235`; an integration
candidate until C2 is merged.

## Interface

```python
from src.parking.evidence_policy import (AssessmentEvidence, CameraState, JobEvidence,
                                         evaluate_evidence, select_job)

job = select_job(JobEvidence(...) for row in camera_job_rows)          # None when no COMPLETE job
assessment = ...  # AssessmentEvidence for the row named by job.stability_assessment_id, or None
decision = evaluate_evidence(state, job, assessment, datetime.now(timezone.utc),
                             max_assessment_age_seconds=config.thresholds.max_assessment_age_seconds)
decision.label           # "current" | "historical_estimate" | "unavailable"
decision.reason_codes    # tuple of K1_* strings; empty unless unavailable
decision.missing_fields  # e.g. ("job.input_video_sha256",)
decision.future_fields
decision.age_seconds     # None without a trusted capture time
```

`CameraState(camera_id, reference_image_sha256, layout_revision_id, layout_sha256, stability_config_sha256)`.
Column names that differ: `aggregate_decision` → `decision`, `layout_canonical_sha256` → `layout_sha256`.
`JobEvidence.captured_at` and `captured_at_source` default to `None`, so this works before your migration.

## For C1
- The capacity endpoint still picks the latest assessment and job separately. Replace that with the calls above.
- `test_occupancy_job_lifecycle_when_gate_allowed` uploads one clip for stability and a different one for
  occupancy. K1 rejects that: set `occ_vid = stat_vid`.
- The UI must tell the operator to upload the **same clip** for the stability check and the occupancy job.
- `TRUSTED_CAPTURE_SOURCES` is empty, so nothing is labelled `current` until the owner decides.

## Job manager
Admission needs the camera's newest COMPLETE assessment to be for exactly the uploaded bytes; a newer one
for another clip blocks. Checked before the detector is built and again before publishing, with a re-hash.
Blocked jobs keep the existing `BLOCKED_BY_STABILITY_GATE` status; `gate_reasons` carry the K1 codes.
No new API values.
