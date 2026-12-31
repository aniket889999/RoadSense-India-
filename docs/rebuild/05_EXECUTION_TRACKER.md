# Execution tracker

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Created 30 December 2026. **Agent tasks are NOT STARTED unless marked otherwise.** H0 and H1 are committed locally. Branches not named in a row may not exist yet.

Status values: NOT STARTED, IN PROGRESS, IN REVIEW, COMMITTED LOCAL (committed, not pushed or merged),
MERGED, BLOCKED, DROPPED. A task is COMMITTED LOCAL or MERGED only with
a commit SHA and evidence. Task details are in [01_WORK_SPLIT.md](01_WORK_SPLIT.md).

## Owner tasks

| ID | Task | Depends on | Status | Evidence | Remaining blockers |
| --- | --- | --- | --- | --- | --- |
| H0 | After approving this revision, commit only `AGENTS.md` and the eight planning documents | Owner approval | COMMITTED LOCAL | `88e5b7f` on `docs/rebuild-plan` | — |
| H1 | Review the parking correction, then commit it separately and unchanged | H0 | COMMITTED LOCAL | `84a7c46`; reviewed by reading, no browser or test run | — |
| H2 | Free disk space (about 13 GB was free on 28 December; aim for 40 GB) and choose a cloud GPU | — | NOT STARTED | — | — |
| H3 | Arrange a second labeller; approve the consent note | A8a text | NOT STARTED | — | Waiting for A8a text |
| H4 | Gather evaluation images at a manageable pace, by the route chosen in decision D2 | A8a, H3 | NOT STARTED | — | Waiting for A8a, H3 |
| H5 | Two different people label independently; a third look settles disagreements | A8a, H3 | NOT STARTED | — | Waiting for A8a, H3 |
| H6 | Approve the one-time calibration, condition and held-out runs | A8b, H5 | NOT STARTED | — | Waiting for A8b, H5 |
| H7 | Approve a backup, then a clean-up of test rows in `outputs/roadsense.db` | C2 | NOT STARTED | — | Waiting for C2 |
| H8 | Provide one permitted dashcam clip as early as possible | — | NOT STARTED | — | — |

## Agent tasks, in planned order

| ID | Owner | Priority | Depends on | Status | Planned branch | Commit SHA | Verification | Evidence | Remaining blockers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2 | Codex | P0 | H0, H1 | IN REVIEW | `codex/c2-test-isolation-review` | `93b838a` | PR 15 unmerged; Python check fails (16 failed on 31 Dec, no new names), frontend passes | PR 15; PR 16 stacked on it | R1, R2 (Codex); owner merge; handoff and fixture return not written |
| A1 | Claude Code | P0 | H0 and H1 to start; C2 to merge | IN REVIEW | `claude/a1-ci-fixes`; `claude/c2-migration-tests` | `4e6fc16`; `bc3d235` | PR 14: 4 failed, 565 passed, 4 skipped. PR 16: no CI for its base; sandboxed local run only | PR 14, PR 16; `A_TASKS_EVIDENCE.md` | C2 merges first; the 4 failures need R1 and R2 |
| A8a | Claude Code | P0 (research) | H0, H1 | COMMITTED LOCAL | `claude/a8a-evaluation-protocol` | `b903823` | 217 ANPR tests passed locally; full CI not run | `docs/anpr/evaluation_protocol.md`, `collection_kit.md` | Codex review; owner to confirm D6; K2 not yet agreed |
| C0 | Codex | P0 | C2 | NOT STARTED | `codex/c0-model-loader-deadlock` | — | Not verified | — | Waiting for dependencies |
| A2 | Claude Code | P0 (parking) | C2; writes contract K1 first | NOT STARTED | `claude/a2-parking-provenance` | — | Not verified | `docs/parking/k1_evidence_contract.md` (draft) | C2 merge; Codex to agree K1 |
| C1 | Codex | P0 | H1, C2; contract K1 and A2 merged for the F17 part | NOT STARTED | `codex/c1-parking-contract` | — | Not verified | — | Waiting for dependencies |
| A3 | Claude Code | P1 | A1 | COMMITTED LOCAL | `claude/a3-a5-ocr-feasibility` | `6a0d053` | 226 ANPR tests passed in the new research environment; reinstall from lock not tested | `environments/`, `docs/anpr/ocr_feasibility.md` | Reinstall from lock untested; Linux requirements have no hashes and are not installed; A1 not merged |
| C3 | Codex | P0 | C0, C2 | NOT STARTED | `codex/c3-session-lifecycle` | — | Not verified | — | Waiting for dependencies |
| C4 | Codex | P0 | C3 | NOT STARTED | `codex/c4-evidence-tracking` | — | Not verified | — | Waiting for dependencies |
| C5 | Codex | P1 | C4 | NOT STARTED | `codex/c5-streaming-pipeline` | — | Not verified | — | Waiting for dependencies |
| C6 | Codex | P1 | C3, C5 | NOT STARTED | `codex/c6-dashboard-state` | — | Not verified | — | Waiting for dependencies |
| C7 | Codex | P1 | C4, C5 | NOT STARTED | `codex/c7-reviewed-report` | — | Not verified | — | Waiting for dependencies |
| C8 | Codex | P1 | C6, C7 | NOT STARTED | `codex/c8-truthful-ui` | — | Not verified | — | Waiting for dependencies |
| A4 | Claude Code | P1 | A8a, A3 | COMMITTED LOCAL | `claude/a4-dataset-builder` | `be189da` | ANPR tests passed locally; crop name collision fixed in `a82e7c1`; no real data used | `docs/anpr/dataset_builder.md` | Built before A3, on unmerged A8a; dataset card and hashes need real data; Witvix check needs owner approval |
| A5 | Claude Code | P1 | A3, A4 | COMMITTED LOCAL | `claude/a3-a5-ocr-feasibility` | `6a0d053` | Export parity 32/32. Adapter 32/32 within one environment; 31/32 across OpenCV 5.0 and 5.1. No accuracy result | `docs/anpr/ocr_feasibility.md` (go) | Owner go-ahead for A6; cloud GPU; A3 and A4 unmerged |
| A6 | Claude Code | P1 | A5 | IN PROGRESS | `claude/a3-a5-ocr-feasibility` | `2031d0f` | CPU only: stop, resume, two-session rehearsal (at `e390a36`). GPU and Linux install unverified | `docs/anpr/a6_kaggle_launch.md` | Owner reports a Kaggle probe was run; no output received yet |
| A7 | Claude Code | P2 | C7, C4 stage counts | NOT STARTED | `claude/a7-pothole-model` | — | Not verified | — | Waiting for dependencies |
| A8b | Claude Code | P1 | A6, A8a, development data | NOT STARTED | `claude/a8b-reliability-freeze` | — | Not verified | — | Waiting for dependencies |
| C9 | Codex | P1 | A8b, contract K2 | NOT STARTED | `codex/c9-anpr-policy-ui` | — | Not verified | — | Waiting for dependencies |
| A9 | Claude Code | P0 (research) | A8b, H4, H5, H6 | NOT STARTED | `claude/a9-independent-evaluation` | — | Not verified | — | Waiting for dependencies |
| C10 | Codex | P1 | C8, C9 | NOT STARTED | `codex/c10-reproducible-start` | — | Not verified | — | Waiting for dependencies |
| A10 | Claude Code | P1 | A9, C10 | NOT STARTED | `claude/a10-final-documents` | — | Not verified | — | Waiting for dependencies |

## Contracts

| ID | Contract | Drafted by | Agreed by | Status |
| --- | --- | --- | --- | --- |
| K1 | Parking evidence identity | Claude Code | Codex | NOT STARTED |
| K2 | ANPR acceptance response | Claude Code | Codex | IN PROGRESS (draft in `docs/anpr/`) |

## Temporary ownership

| Files | Permanent owner | Temporary owner | Until | Status |
| --- | --- | --- | --- | --- |
| Root `conftest.py`, `pytest.ini` | Claude Code | Codex | C2 merged and documented | NOT STARTED |

## Protected data access

| Data | Permitted after | Runs allowed | Used |
| --- | --- | --- | --- |
| Calibration set | H6 | 1 | No |
| Challenging-condition set | H6 | 1 | No |
| Witvix held-out split | H6 | 1 | No |
