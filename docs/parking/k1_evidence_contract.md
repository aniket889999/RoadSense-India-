# K1: parking evidence identity (DRAFT for Codex review)

**Not agreed, not implemented.** A2 (policy) and the F17 part of C1 (columns, endpoint, UI) wait for it.
Written from reading the code; nothing was run.

## Rule
Capacity is computed from **one occupancy job and the assessment that job names**, not from the latest
assessment and the latest job picked separately (`hazards_capacity.py`, F17). Any mismatch or missing
value makes capacity unavailable.

## Job selection
The newest `COMPLETE` job of the camera. If it fails a check, the answer is unavailable. An older job is
never substituted silently.

## Identity checks

| Must be equal | Between | Reason code |
| --- | --- | --- |
| Camera | request, job, assessment | `K1_CAMERA_MISMATCH` |
| Job state | job is `COMPLETE` and `gate_decision` is `ALLOWED` | `K1_JOB_NOT_ELIGIBLE` |
| Assessment | `job.stability_assessment_id` exists, `COMPLETE`, `STABLE`, gate `ALLOWED` | `K1_ASSESSMENT_NOT_ELIGIBLE` |
| Input video | `job.input_video_sha256`, `assessment.video_sha256` | `K1_VIDEO_MISMATCH` |
| Reference image | camera now, job, assessment | `K1_REFERENCE_MISMATCH` |
| Layout ID and hash | verified layout now, job, assessment | `K1_LAYOUT_MISMATCH` |
| Stability configuration | `assessment.config_sha256`, configuration in force | `K1_STABILITY_CONFIG_MISMATCH` |

A missing value on either side gets `K1_MISSING_IDENTITY` with the field name. It never counts as equal.
All checks run; every failing code is returned.

## Time and label

| Field | Meaning |
| --- | --- |
| `captured_at` | When the clip was recorded, with timezone. May be empty. **New column (C1)** |
| `captured_at_source` | `operator_stated`, `file_metadata` or `unknown`. **New column (C1)** |
| `processed_at` | `job.completed_at`. Never used as the evidence age |

| Label | When |
| --- | --- |
| `current` | Identity passes, capture time is trusted, not in the future, and at most `max_occupancy_age_seconds` (300) old |
| `historical_estimate` | Identity passes, but the capture time is empty, unknown, untrusted or older |
| `unavailable` | Any identity check fails, or the capture time is in the future or has no timezone |

A historical estimate is never shown as current availability. Age is measured from `captured_at` only.
The existing assessment age limit (86,400 s) stays as a separate check.

## Response fields (C1)
`label`, `reason_codes`, `evidence`: {`camera_id`, `job_id`, `assessment_id`, `layout_revision_id`,
`layout_sha256`, `reference_image_sha256`, `input_video_sha256`, `stability_config_sha256`},
`captured_at`, `captured_at_source`, `processed_at`, `age_seconds` (empty without a trusted time).

## Ownership
- **Claude Code (A2):** a pure function in `src/parking/` that takes these values and returns label,
  codes and age; and the binding in the job managers so a clip cannot borrow another clip's assessment.
- **Codex (C1):** the two columns and their migration, the endpoint, the schema and the wording.

## Questions for Codex
1. Is either capture-time source trusted enough for `current`? Proposal: only `operator_stated`, because
   file metadata is easily lost or wrong. To be confirmed by the owner.
2. Does any existing caller rely on the newest assessment being used when there is no job?
3. Pavement inspection freshness and hazards keep their current rules and are outside K1. Agreed?
