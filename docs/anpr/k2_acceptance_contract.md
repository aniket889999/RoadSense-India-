# Contract K2: ANPR acceptance response (draft)

Status: **draft by Claude Code, not yet agreed by Codex.** Finalised in A8b, implemented in C9.
Nothing here is in the API yet.

## Fields added to each plate result

| Field | Type | Meaning |
| --- | --- | --- |
| `acceptance.policy` | string | `review_only` or a named policy |
| `acceptance.policy_version` | string | Changes whenever score, signals or threshold change |
| `acceptance.decision` | `accepted` or `needs_review` | Under `review_only`, always `needs_review` |
| `acceptance.score` | number or null | Policy score, not a probability unless the policy says so |
| `acceptance.threshold` | number or null | Threshold applied |
| `acceptance.signals` | object | Named signal values used |
| `acceptance.independently_evaluated` | boolean | False until A9 reports and the owner approves |

## Unchanged

- `raw_text`, `normalized_text` and `candidate_text` stay separate fields. A candidate never
  overwrites a reading.
- `reason_codes` and `recognition_status` keep their meaning. `decision` must agree with
  `recognition_status` (`accepted` only with `READ`).

## Rules for the UI (C9)

- Show the reason codes with every plate that needs review.
- Never show a score as "accuracy" or "confidence that this is correct".
- While `independently_evaluated` is false, label automatic decisions as experimental.
