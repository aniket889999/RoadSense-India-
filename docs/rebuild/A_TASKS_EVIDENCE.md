# Claude Code tasks: evidence so far (31 December 2026)

Nothing here is merged. No calibration, shift or held-out data was used.

| Task | Where | Verified | Not verified |
| --- | --- | --- | --- |
| A1 CI repair | `claude/a1-ci-fixes`, pushed to `4e6fc16` (PR 14) | CI: 4 failed, 565 passed, 4 skipped; frontend passed | The 4 need R1 and R2 (Codex) |
| A1 migration tests | `claude/c2-migration-tests` `bc3d235`, on PR 15 head `93b838a`, local | Sandboxed copy: old tests changed a stand-in database, new ones did not; 15 passed, 1 deselected | CI |
| A8a protocol | `claude/a8a-evaluation-protocol` `5949e83`, local | 217 ANPR tests | Codex review; D6; contract K2 |
| A3 environments | `claude/a3-a5-ocr-feasibility`, local | ANPR tests in the research environment; OCR imports | Reinstall from lock; Linux lock |
| A4 dataset builder | `claude/a4-dataset-builder` `d44b3b3`; collision fix `a82e7c1` on the A3/A5 branch | Collision reproduced, then fixed with a test | Real data; Witvix overlap check (needs approval) |
| A5 feasibility | `claude/a3-a5-ocr-feasibility`, local | Export parity 32/32. Adapter against plain ONNX Runtime, same environment: 32/32. Across environments (OpenCV 5.0 and 5.1): 31/32 | Accuracy (not measured) |
| A6 readiness | Notebook, runner, report scripts `e390a36`; minimal bundle `2031d0f` | **CPU rehearsal only:** stop, resume, schedule check, two sessions, export parity 32/32. Bundle contents and imports tested offline | **GPU:** Linux install, Paddle on a T4, Kaggle paths, speed, saved output. Owner reports a probe run; no output received |

## Open pull requests (read 31 December)

| PR | Head → base | Checks |
| --- | --- | --- |
| 14 (A1) | `4e6fc16` → `main` | Python fails (4 tests, R1 and R2); frontend passes |
| 15 (C2, Codex) | `93b838a` → `main` | Python fails (same set as `main` when read); frontend passes |
| 16 (migration tests) | `bc3d235` → PR 15's branch | No checks run for this base |

None is merged.

**First A6 bundle** (built from `e390a36`, the one to hand at upload time): searched, no private paths,
names or secrets; it also carries unrelated scripts, pothole configs and macOS locks. Its run code is the
same as in the minimal bundle.

**Reader comparison script** (`scripts/compare_readers.py`): tested with fake readers and run once on 100
synthetic plates. No real crops.

**Two-line split (R4, opt-in, off by default).** `src/anpr/two_line.py` finds the gap between rows and the
reader recognises each row directly; with no clear gap, or an empty row, the whole-crop read stays, and it
is kept beside the split read. Same 100 synthetic plates (seed 404), pinned model, raw exact: two-line
20/52 to 47/52, CER 18.9% to 1.2%; single-line unchanged at 16/48. Mean time per crop 412 to 426 ms,
reads per crop 1.0 to 2.04. The method was chosen on seed 777. **Synthetic only: nothing is shown for real
photos.** Skewed, stacked or framed real plates are untested, and the app has no switch for it yet.

**Two-line split on real development plates** (Witvix train and validation, ground-truth boxes, method
unchanged since commit `32e4987`; test rows dropped unread; `publisher_mixed` labels, mainly trucks).
Raw exact, current to split: validation two-line 24/63 to 34/63 (gained 13, lost 3, p=0.021), train
two-line 116/284 to 149/284 (gained 52, lost 19, p=0.0001). Cleaned: 33 to 39 (p=0.15) and 155 to 180.
Single-line: validation raw 14 to 14, cleaned 20 to 19; train 36 to 38. This is agreement with those
labels on crops, not full-pipeline or passenger-car accuracy, and the split stays off by default.

**Correction to the two-line result: much of the gain is the "IND" strip.** On validation two-line plates
(63), the whole-crop read contains "IND" on 12. Removing it from that read gives 31 exact (24 before); the
split gives 34. So about 7 of the 10 net extra reads need no splitting, and 4 of the 13 gains are exactly
the "IND" removal. Test a cleanup candidate for "IND" on train before keeping the split.

**"IND" cleanup test (train, then validation).** The app's cleanup already removes a leading "IND", so the
raw-text comparison above overstates what cleanup would add. Cleaned exact reads, whole crop then split:

| Plates | Current cleanup | Also removing a mid-text "IND" when the result is plate-shaped |
| --- | --- | --- |
| Train two-line (284) | 155, 180 | 166, 183 |
| Train all (408) | 214, 241 | 226, 244 |
| Validation two-line (63) | 33, 39 | 33, 39 |
| Validation all (94) | 53, 58 | 53, 58 |

The wider rule lost no read in either set and no reference contains "IND"; it is now in the cleanup. With it on
both sides the split still gains on train (38 gained, 20 lost, exact McNemar p=0.025) but not clearly on
validation (9 and 4, p=0.27). Validation prompted this rule, so it is not an independent check.

**Split under synthetic tilt and blur** (30 undegraded two-line plates per case, cleaned exact, whole-crop
then split): clean 0/26, tilt 3° 0/30, 6° 0/28, 10° 0/29, blur sigma 3 28/30, sigma 6 15/30. The zeros are
again "IND", read on all sharp plates and lost when blurred. The gap was found on every one, reads stayed
review-only, and none was empty. Synthetic only; real perspective skew is untested.

ANPR tests on the A3/A5 branch: 238 passed in the application `.venv`.

**Do not push `2d08410`** (`claude/a1-ci-fixes`, local) or its copies on `claude/a1-green-ci`: it is the first
version of the migration test fix and conflicts with `bc3d235`, which replaces it.

Details: `docs/anpr/ocr_feasibility.md`, `docs/anpr/a6_training_plan.md`, `docs/anpr/dataset_builder.md`,
and `docs/rebuild/A1_CI_FINDINGS.md` on `claude/a1-green-ci`.
