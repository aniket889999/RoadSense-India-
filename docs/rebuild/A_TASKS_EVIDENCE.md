# Claude Code tasks: evidence so far (31 December 2026)

Nothing here is merged. No calibration, shift or held-out data was used.

| Task | Where | Verified | Not verified |
| --- | --- | --- | --- |
| A1 CI repair | `claude/a1-ci-fixes`, pushed to `4e6fc16` (PR 14) | CI: 4 failed, 565 passed, 4 skipped; frontend passed | The 4 need R1 and R2 (Codex) |
| A1 migration tests | `claude/c2-migration-tests` `bc3d235`, on PR 15 head `93b838a`, local | Sandboxed copy: old tests changed a stand-in database, new ones did not; 15 passed, 1 deselected | CI |
| A8a protocol | `claude/a8a-evaluation-protocol` `5949e83`, local | 217 ANPR tests | Codex review; D6; contract K2 |
| A3 environments | `claude/a3-a5-ocr-feasibility`, local | ANPR tests in the research environment; OCR imports | Reinstall from lock; Linux lock |
| A4 dataset builder | `claude/a4-dataset-builder` `d44b3b3`; collision fix `a82e7c1` on the A3/A5 branch | Collision reproduced, then fixed with a test | Real data; Witvix overlap check (needs approval) |
| A5 feasibility | `claude/a3-a5-ocr-feasibility`, local | Export parity 32/32; adapter 32/32 in one environment | Accuracy (not measured) |
| A6 readiness | Notebook, runner and report scripts, `e390a36` | On CPU: stop, resume and schedule check; two-session notebook rehearsal; export parity 32/32 | Linux install, GPU, Kaggle paths, training speed |

ANPR tests on the A3/A5 branch: 232 passed in the application `.venv`.

**Do not push `2d08410`** (`claude/a1-ci-fixes`, local) or its copies on `claude/a1-green-ci`: it is the first
version of the migration test fix and conflicts with `bc3d235`, which replaces it.

Details: `docs/anpr/ocr_feasibility.md`, `docs/anpr/a6_training_plan.md`, `docs/anpr/dataset_builder.md`,
and `docs/rebuild/A1_CI_FINDINGS.md` on `claude/a1-green-ci`.
