# K1: parking evidence identity (DRAFT for Codex review)

**Not agreed, not implemented.** A2 (policy) and the F17 part of C1 (columns, endpoint, UI) wait for it.
Written from reading the code; nothing was run. Codex reviewed `2e0c255` (2 January); its points are
included below as **recommendations**. Decisions still open are listed at the end.

## Rule
Capacity is computed from **one occupancy job and the assessment that job names**, not from the latest
assessment and the latest job picked separately (`hazards_capacity.py`, F17). Any mismatch or missing
value makes capacity unavailable.

## Job selection
The newest `COMPLETE` job of the camera, ordered by `completed_at` (or `created_at` when that is empty),
then `created_at`, then `id`, all descending, so equal times always pick the same job. If the selected
job fails a check, the answer is unavailable. An older job is never substituted for a failed one. A
selected job without `completed_at` fails with `K1_MISSING_IDENTITY`.

## No job, or unavailable evidence
The endpoint still returns a full snapshot, because both web callers request one before any job exists
(Codex's finding):

- every bay is present, unknown, with its own reason codes (`K1_NO_JOB` when there is no job);
- the camera stability gate is reported in its own field, separate from the evidence label;
- no current usable, vacant or occupied counts are reported without matching job evidence.

## Identity checks

| Must be equal | Between | Reason code |
| --- | --- | --- |
| Camera | request, job, assessment | `K1_CAMERA_MISMATCH` |
| Job state | job is `COMPLETE` and `gate_decision` is `ALLOWED` | `K1_JOB_NOT_ELIGIBLE` |
| Assessment | the row named by `job.stability_assessment_id`, `COMPLETE`, `STABLE`, gate `ALLOWED` | `K1_ASSESSMENT_NOT_ELIGIBLE` |
| Assessment age | `created_at` no older than `max_assessment_age_seconds` (86,400) | `K1_ASSESSMENT_EXPIRED` |
| Input video | `job.input_video_sha256`, `assessment.video_sha256` | `K1_VIDEO_MISMATCH` |
| Reference image | camera now, job, assessment | `K1_REFERENCE_MISMATCH` |
| Layout ID and hash | verified layout now, job, assessment | `K1_LAYOUT_MISMATCH` |
| Stability configuration | `assessment.config_sha256`, configuration in force | `K1_STABILITY_CONFIG_MISMATCH` |

A missing value on either side gets `K1_MISSING_IDENTITY` with the field name. It never counts as equal.
All checks run; every failing code is returned. No job gives only `K1_NO_JOB`.

## Timestamps
- A `captured_at`, assessment `created_at` or job `completed_at` later than the server time makes the
  evidence unavailable (`K1_FUTURE_TIMESTAMP`, with the field name). Proposed tolerance: 10 seconds, the clock drift the existing gate
  allows (`src/parking/contracts.py`).
- A `captured_at` without a timezone is rejected (`K1_MISSING_IDENTITY`). Database times read back
  without a timezone are treated as UTC, as the endpoint does now.
- An expired assessment makes the evidence unavailable, even for a historical estimate.

## Time and label

| Field | Meaning |
| --- | --- |
| `captured_at` | When the clip was recorded, with timezone. May be empty. **New column (C1)** |
| `captured_at_source` | `operator_stated`, `file_metadata` or `unknown`. **New column (C1)** |
| `processed_at` | `job.completed_at`. Never used as the evidence age |

| Label | When |
| --- | --- |
| `current` | Identity passes, capture time comes from a source the owner has trusted, and is at most `max_occupancy_age_seconds` (300) old. **No source is trusted yet** |
| `historical_estimate` | Identity passes, but the capture time is empty, `unknown`, from `file_metadata`, from an untrusted source, or older |
| `unavailable` | Any identity check fails, or the capture time is in the future or has no timezone |

A historical estimate is never shown as current availability, and its counts are named as historical. Age is measured from `captured_at` only.
The existing assessment age limit (86,400 s) stays as a separate check.

## Response fields (C1)
`label`, `reason_codes`, `evidence`: {`camera_id`, `job_id`, `assessment_id`, `layout_revision_id`,
`layout_sha256`, `reference_image_sha256`, `input_video_sha256`, `stability_config_sha256`},
`captured_at`, `captured_at_source`, `processed_at`, `age_seconds` (empty without a trusted time).

## Ownership
- **Claude Code (A2):** a pure function in `src/parking/` that takes these values and returns label,
  codes and age; and the binding in the job managers so a clip cannot borrow another clip's assessment.
- **Codex (C1):** the two columns and their migration, the endpoint, the schema, the stale UI labels, and
  the capacity workflow test whose happy-path data lacks the job-to-assessment link today.

## Codex review: recommendations

| Point | Recommendation |
| --- | --- |
| Binding | Agreed: a job is bound to its exact assessment and clip |
| Pavement and hazard rules | Stay separate, outside K1 |
| Callers without jobs | Both web callers request snapshots: keep a structured unavailable snapshot |
| `file_metadata` and `unknown` times | Historical only |
| `operator_stated` times | May count as current only after the owner explicitly decides to trust them |

## Outstanding decisions

| # | Decision | Who | Until decided |
| --- | --- | --- | --- |
| 1 | Trust `operator_stated` capture times for `current`? | Aniket | Nothing is `current` |
| 2 | Should an expired assessment block historical estimates too? As drafted, an estimate disappears after 24 hours | Codex, Claude Code | It blocks |
| 3 | Future-time tolerance of 10 seconds, as the existing gate | Codex, Claude Code | 10 seconds |
| 4 | Job order and tie-break as written above; deleting the newest job lets the next one be selected | Codex | As written |
| 5 | Codex agreement to this contract as a whole | Codex | A2 and C1's F17 part wait |
