# Work split: Claude Code, Codex and the owner

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Revised 30 December 2026. This is the engineering agreement. The split was accepted in principle by the owner and
Codex on 30 December 2026.

## 1. Ownership

**A file has one owner.** Specific paths win over wildcards.

### Codex: software engineering lead

- `services/api/app/**`, except the two parking job managers listed under Claude Code
- `services/api/alembic/**` and `services/api/alembic.ini` (not named in the review; needed for C3 and C1)
- `services/api/tests/**`
- `apps/web/**`, including its dependencies
- `src/tracking/bytetrack_adapter.py` and `src/media/**` (used only by road processing)
- `Dockerfile`, `.dockerignore`, `infra/**`, `docs/api/**`
- These root tests, because they test Codex's files: `test_web_api_paths.py`, `test_openapi_contract.py`,
  `test_bytetrack_adapter.py`, `test_frame_pipeline.py`, `test_encoder.py`, `test_media_inspector.py`,
  `test_ci_container_config.py`, `test_parking_db_lifecycle_and_constraints.py`,
  `test_reference_image_security.py`
- **Temporary, C2 only:** root `conftest.py` and `pytest.ini`. They return to Claude Code when C2 is
  merged and the handoff note says so

### Claude Code: ML research and data lead

- `src/anpr/**`, `src/ml/**`, `src/parking/**`, and the other older `src/` modules
- `services/api/app/services/parking_occupancy_job_manager.py` and `stability_job_manager.py`
- `scripts/**`, `configs/**`, `data/reference/**`, `models/README.md`
- `tests/**`, except the files listed under Codex
- All Python requirements and lock files, including `services/api/requirements.txt`
- `.github/**`, `README.md`, `AGENTS.md`, `.gitignore`, `.env.example`, `app.py`
- `docs/**`, except `docs/api/**`

### Project owner: Aniket

Data collection and permission, labelling arrangements, hardware and compute, demonstration footage,
irreversible operations, approval of calibration and held-out runs, merges, viva and contribution
disclosure.

### Overlaps settled here

| Overlap | Rule |
| --- | --- |
| `configs/tracking/bytetrack_default.yaml` is used by both road and parking | Claude Code owns it. If road needs other values, Codex requests a separate road file |
| `scripts/export_openapi.py` writes `docs/api/openapi.json` | Codex runs it and commits the JSON. Claude Code owns the script |
| CI needs a browser job for C6 | Codex requests it; Claude Code edits `.github/**` |
| Codex needs a Python package | Dependency request to Claude Code |
| `src/ml/model_provenance.py` and `local_model_runtime.py` are used by the model loader | Claude Code owns them. C0 must not need to change them |
| F17 spans policy, API and UI | A2 writes the policy; C1 applies it in the endpoint and writes the migration and wording |

**Dependency request.** To change another owner's file, write: file, change needed, reason, blocking
task, date needed. The owner of the file makes the change.

## 2. Contracts agreed before coding

**K1. Parking evidence identity** (A2 drafts, Codex agrees, before A2 and the F17 part of C1)

- Must match: camera, reference image hash, verified layout ID and hash, stability assessment ID,
  stability configuration hash, input video hash, occupancy job ID.
- Times: `captured_at` (may be empty), `captured_at_source` (operator stated, file metadata, unknown),
  `processed_at`. Age is measured from `captured_at` only.
- Label: current, historical estimate or unavailable. Without a trusted capture time it is never current.
- Each mismatch has its own reason code. Any mismatch makes capacity unavailable.

**K2. ANPR acceptance response** (A8a drafts, A8b finalises, before C9)

- Policy name and version, decision, score, threshold, signal values, reason codes, and whether the
  policy has been independently evaluated.
- Raw text, normalised text and reviewed candidate stay separate.
- Default is review-only for every engine.

**Stability evidence in K1:** the assessment is made on the exact video being processed. Reuse is allowed only
when source video, camera, reference image, verified layout and stability configuration all match. A missing
value counts as a mismatch.

A contract change after agreement needs both agents' acknowledgement in the pull request.

## 3. Order

```text
H0  Commit AGENTS.md and the eight planning documents only, after approval
H1  Commit the reviewed parking correction separately
C2  Test isolation                     A1 investigation and A8a may run alongside
A1  CI repair merged after C2          C0 needs C2 only and does not wait for A1
C0  Model-loader deadlock, then one permitted clip immediately if available
C1 + A2   Parking corrections, after contract K1. A2 merges before C1's F17 part
C3 -> C4 -> C5   Road reliability. Does not wait for parking
C6 -> C7 -> C8   Dashboard and reports
A3 -> A4 -> A5 -> A6 -> A8b   ANPR research, alongside the road work
C9  Policy integration, switched off by default
A9  Independent evaluation, after H6
C10 + A10   Packaging and final evidence
A7  Optional, only after a working road pipeline
```

C7 may start with C6 because both follow C5. A9 does not wait for C9.

### The C2 bootstrap problem

C2 must be tested before it merges, but API tests are banned on the owner's machine until it merges.

1. Verify C2 in GitHub Actions on a pull request to `main`, or in a disposable clone or container that
   has no copy of the real `outputs/` folder. The workflow already runs on pull requests to `main`.
2. CI is currently reported red, so compare with a run of the base commit: the isolation tests pass and
   there are no new failures.
3. In the disposable copy, place a stand-in database at the default path. After the full suite, its hash
   is unchanged and no `-wal` or `-shm` file has appeared.
4. The owner merges. Only then is the ban lifted, by updating `AGENTS.md` (Claude Code).

### Database migrations (C1 and C3)

Codex owns every migration. The chain is linear today, with one head: `e6f7a8b9c0d1`.

1. C1 adds nullable capture-time columns. C3 adds processing attempts. They change different tables, so
   neither task waits for the other.
2. Whichever is ready first merges first. The second rebases its revision onto it before merging. There is
   never more than one head.
3. A2 requests columns from Codex and adds none itself.
4. The API creates missing tables at startup (`main.py:103–104`), but that does not add columns to existing
   tables. A database made that way may also have no recorded revision. Check this on a copy first.
5. The owner approves a backup before any migration touches `outputs/roadsense.db`.
6. Existing sessions become attempt 1, so earlier review decisions stay attached.

### Rerun rule (C3)

Today `RoadEvent` and `ReviewAction` are deleted with their parent (`entities.py:78, 111, 139, 146`), so
removing old events in a rerun would also erase review history. Until attempts exist, a rerun of a session
with any review decision is refused. Afterwards every rerun is a new attempt, the last successful one stays
current until the new one succeeds, and reviewed attempts are kept.

## 4. Task overview

Effort is a planning estimate that includes review: S is up to 1 day, M is 2–3 days, L is 4–6 days.

### Owner

| ID | Task | Week | Depends on |
| --- | --- | --- | --- |
| H0 | After approving this revision, commit only `AGENTS.md` and the eight planning documents | 1 | Owner approval |
| H1 | Review the parking correction, then commit it separately and unchanged | 1 | H0 |
| H2 | Free disk space (about 13 GB was free on 28 December; aim for 40 GB) and choose a cloud GPU | 1 | — |
| H3 | Arrange a second labeller; approve the consent note | 1 | A8a text |
| H4 | Gather evaluation images at a manageable pace, by the route chosen in decision D2 | 2–8 | A8a, H3 |
| H5 | Two different people label independently; a third look settles disagreements | 2–8 | A8a, H3 |
| H6 | Approve the one-time calibration, condition and held-out runs | 9 | A8b, H5 |
| H7 | Approve a backup, then a clean-up of test rows in `outputs/roadsense.db` | 2 | C2 |
| H8 | Provide one permitted dashcam clip as early as possible | 1 | — |

### Codex

| ID | Task | Priority | Week | Depends on | Effort |
| --- | --- | --- | --- | --- | --- |
| C0 | Model-loader deadlock (F12) | P0 | 1 | C2 | S |
| C1 | Parking client and API contract (F1, UI part of F17) | P0 | 2–3 | H1, C2; contract K1 and A2 merged for the F17 part | M |
| C2 | Test database and storage isolation (F2) | P0 | 1 | H0, H1 | M |
| C3 | Session lifecycle, review history, recovery and deletion (F4, F9, F15) | P0 | 2–3 | C0, C2 | L |
| C4 | Evidence identity and tracking (F3, F13, F14) | P0 | 4 | C3 | L |
| C5 | Streaming pipeline and output validation (F5, F16) | P1 | 4–5 | C4 | L |
| C6 | Dashboard state and first browser tests (F6) | P1 | 5–6 | C3, C5 | M |
| C7 | Reviewed report and artifacts (F7, F16) | P1 | 5–6 | C4, C5 | M |
| C8 | Simpler, truthful interface (F10, F11) | P1 | 6 | C6, C7 | M |
| C9 | ANPR policy integration | P1 | 8 | A8b, contract K2 | M |
| C10 | Deployment and reproducible start | P1 | 11–12 | C8, C9 | L |

### Claude Code

| ID | Task | Priority | Week | Depends on | Effort |
| --- | --- | --- | --- | --- | --- |
| A1 | CI repair (Q5) | P0 | 1–2 | H0 and H1 to start; C2 to merge | M |
| A2 | Parking provenance policy (F8, F17) | P0 (parking) | 2–3 | C2; writes contract K1 first | M |
| A3 | Research environment | P1 | 2–3 | A1 | M |
| A4 | Synthetic plates and dataset builder | P1 | 3–4 | A8a, A3 | L |
| A5 | OCR fine-tuning feasibility | P1 | 4 | A3, A4 | M |
| A6 | OCR training, comparison and failure analysis | P1 | 5–7 | A5 | L |
| A7 | Pothole detector improvement (optional) | P2 | 7–8 | C7, C4 stage counts | L |
| A8a | Evaluation protocol, collection kit and one acceptance contract (F18, F19) | P0 (research) | 1 | H0, H1 | M |
| A8b | Reliability score and freeze | P1 | 7–8 | A6, A8a, development data | L |
| A9 | Independent evaluation | P0 (research) | 9–10 | A8b, H4, H5, H6 | M |
| A10 | Research documents and viva evidence | P1 | 11–14 | A9, C10 | L |

A8 is split. **A8a**, the protocol, comes before collection and includes the collection sheet, IDs, consent
and labelling text, so collection does not wait for A4. **A8b**, the reliability model, comes after A6.

## 5. Task cards

Short paths such as `routers/`, `main.py` and `video_processor.py` are under `services/api/app/`.

### Codex cards

#### C0. Model-loader deadlock (F12)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P0, S |
| Depends on | C2 |
| Files | `services/api/app/services/model_loader.py`, new `services/api/tests/test_model_loader.py` |
| Scope | Remove the nested lock acquisition. Keep one-time loading and hash verification |
| Not included | No retraining, no weight change, no change to provenance rules, no move off the event loop (that is C5) |
| Accepted when | First load, cached load and concurrent loads all return; a verification failure still raises; the health check answers after a load |
| Regression tests | Load in a worker thread or subprocess with a hard timeout, using a fake verifier and fake model: first, cached, 8 concurrent callers, failing verifier |
| Evidence | Test output from isolated verification; one permitted clip that passes `validating`, run immediately after C0 when H8 has supplied it |
| Commit boundaries | 1) failing bounded test 2) fix |
| Handoff | Tell Claude Code and the owner that road processing can be retried |

#### C1. Parking client and API contract (F1, UI part of F17)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P0, M |
| Depends on | H1, C2; contract K1 and A2 merged for the F17 part |
| Files | `apps/web/src/lib/parkingApi.ts`, `types.ts`, `ParkingSetupGuide.tsx`, `ParkingOccupancyPanel.tsx`, `ParkingLayoutView.tsx`, `tests/test_web_api_paths.py`, `routers/parking/hazards_capacity.py`, parking schemas and columns, one revision in `services/api/alembic/**`, `docs/api/openapi.json` |
| Scope | Build on the correction committed in H1, rebuild the web app, expose the K1 fields, replace "Usable now" |
| Not included | No new parking features; gate policy itself belongs to A2 |
| Accepted when | Details, cancel, video, manifest and timeline work in a browser; capacity uses A2's policy and is unavailable on any K1 mismatch; capacity shows its evidence identity; capture time and processing time are separate; historical footage is never shown as current availability |
| Regression tests | `test_web_api_paths.py`; capacity endpoint tests for matching and mismatched job, layout and assessment; unknown capture time; migration upgrade on an old and an empty database |
| Evidence | Browser check notes; endpoint test output |
| Commit boundaries | The correction itself is committed in H1. Then 1) rebuild fixes, if any 2) `captured_at` migration 3) capacity contract 4) UI wording |
| Handoff | Regenerated OpenAPI file; field list for Claude Code |

#### C2. Test database and storage isolation (F2)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P0, M |
| Depends on | H0, H1 |
| Files | `services/api/tests/**`; root `conftest.py` and `pytest.ini` (temporary ownership) |
| Scope | Point every test at a temporary database, media root and session folder before the app is imported. Abort the run if a path resolves inside the repository's `outputs/` |
| Not included | No clean-up of the real database (H7); no CI dependency work (A1); no change to application behaviour |
| Accepted when | No test can open the real database, and none writes to `outputs/sessions` or `outputs/media`; the guard itself is tested |
| Regression tests | Guard test; import-order test; sentinel test in a disposable clone (database hash unchanged and no `-wal` or `-shm` file appears) |
| Evidence | CI or disposable-clone output compared with the base commit |
| Commit boundaries | 1) guard and failing test 2) path isolation 3) convert direct-factory tests |
| Handoff | Return `conftest.py` and `pytest.ini` to Claude Code in writing; owner lifts the API-test ban |

#### C3. Session lifecycle, review history, recovery and deletion (F4, F9, F15)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P0, L |
| Depends on | C0, C2 |
| Files | `routers/sessions.py`, `main.py`, lifecycle parts of `video_processor.py`, `models/**`, `schemas/session.py`, `services/api/alembic/**` |
| Scope | Atomic reservation, durable cancel, versioned processing attempts, startup recovery for sessions, full parking state list, separate source and artifact deletion. Each rerun creates a new attempt. The last successful attempt stays current until the new one succeeds. Attempts that hold review decisions are kept |
| Not included | No frame, tracking or encoder change |
| Accepted when | Two simultaneous process requests start one job; a queued cancel holds; a restart leaves nothing active; **a rerun never deletes a review decision**; a failed or cancelled rerun leaves the previous evidence usable; deleting artifacts keeps the source; deletion during processing is refused; deleting a reviewed session needs its own explicit confirmation |
| Regression tests | Double submit, queued cancel, cancel during encoding, restart, each deletion option, deletion while active; rerun of a reviewed session that succeeds, fails and is cancelled, with review rows compared before and after; migration upgrade with existing sessions |
| Evidence | CI output; API trace of a rerun |
| Commit boundaries | 1) reservation and cancel 2) refuse reruns of reviewed sessions (safe interim rule) 3) attempts migration and switch-over 4) recovery 5) deletion |
| Handoff | List of session states and the attempt rules for C4, C6 and C7 |

#### C4. Evidence identity and tracking (F3, F13, F14)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P0, L |
| Depends on | C3 |
| Files | `video_processor.py`, `event_fusion.py`, `src/tracking/bytetrack_adapter.py`, `src/media/frame_pipeline.py`, `tests/test_bytetrack_adapter.py`, `tests/test_frame_pipeline.py`, `services/api/tests/test_event_fusion.py` |
| Scope | Carry representative frame, time, box and detection ID from tracker to event; crop from that frame; unique file names; index-based track matching; visible tracker failures; unmatched detections grouped by time and position into deduplicated low-support candidates; counts at each stage |
| Not included | No threshold tuning, no new model, no edit to the shared `bytetrack_default.yaml` |
| Accepted when | Crop frame equals representative frame; equal confidences never swap tracks; an unrelated stable track cannot remove other candidates; low-support candidates are marked, need review and are never counted as confirmed hazards; a tracker failure is reported as a failure, not as unmatched detections |
| Regression tests | Equal confidences, tracker exception, temporary loss, mixed tracked and untracked, repeated unmatched detections of one spot, two events starting on one frame, reset after a time gap, confirmed-hazard count with only low-support candidates |
| Evidence | Stage counts for one permitted clip; crop compared with the source frame |
| Commit boundaries | 1) representative identity 2) association 3) unmatched rule and counters |
| Handoff | Stage counts go to Claude Code: they answer Q1 before A7 |

#### C5. Streaming pipeline and output validation (F5, F16)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, L |
| Depends on | C4 |
| Files | `video_processor.py`, `src/media/**`, upload part of `sessions.py`, `tests/test_encoder.py`, `tests/test_media_inspector.py` |
| Scope | Encode frames as they arrive, save crops as they are seen, run blocking work off the event loop, stream uploads to disk, validate the MP4 before publishing |
| Not included | No distributed queue, no new service |
| Accepted when | API answers during a job; memory does not grow with clip length; zero decoded frames, an early decode stop or an invalid MP4 never becomes a normal `complete` |
| Regression tests | Zero frames, truncated file, encoder failure, zero detections, cancel during encoding, health check during a job |
| Evidence | Memory and latency log for a short and a long clip |
| Commit boundaries | 1) off-loop execution 2) streaming encode 3) outcome rules 4) upload streaming |
| Handoff | Outcome table for C6 and C7 |

#### C6. Dashboard state and first browser tests (F6)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, M |
| Depends on | C3, C5 |
| Files | `apps/web/**` |
| Scope | Refresh on every final state, show the stored error, poll when the socket drops, play the annotated video, add Playwright for upload to final state |
| Not included | No visual redesign |
| Accepted when | Complete, failed and cancelled each end the banner and show a reason; a reload shows the same state |
| Regression tests | Playwright: success, failure, cancel, socket loss |
| Evidence | Playwright report |
| Commit boundaries | 1) state handling 2) replay 3) browser tests |
| Handoff | Ask Claude Code for the browser job in `.github/**` |

#### C7. Reviewed report and artifacts (F7, F16)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, M |
| Depends on | C4, C5 |
| Files | `routers/road_events.py`, report code in `services/api/app/services/**`, `routers/sessions.py` |
| Scope | Export events with crops and current review decisions; validate artifacts; remove SPLIT and MERGE until they are real |
| Not included | No real split or merge |
| Accepted when | The ZIP opens and its decisions match the screen after a change; unsupported actions are rejected |
| Regression tests | ZIP content test before and after a review change; unsupported action test |
| Evidence | Sample report from a permitted clip |
| Commit boundaries | 1) export 2) action removal |
| Handoff | Sample report to Claude Code for A10 |

#### C8. Simpler, truthful interface (F10, F11)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, M |
| Depends on | C6, C7 |
| Files | `apps/web/**`, `routers/health.py`, `services/live_manager.py` |
| Scope | Remove the simulated registration record and the live-camera tab, which are both still in the current code. Show measured health values or none, mark parking as a preview, state that the app is for localhost only |
| Not included | No login system. Authentication must be decided before any shared, LAN or public use |
| Accepted when | No fixed text is shown as a status; the simulated record and live tab are gone; frontend and backend both listen on localhost only by default; nothing invents owner, GPS, occupancy, severity, accuracy or registry data |
| Regression tests | Health values change with real state; browser test for navigation; default host check for frontend and backend |
| Evidence | Owner UI review |
| Commit boundaries | 1) health 2) removals 3) labels |
| Handoff | Screenshots for A10 |

#### C9. ANPR policy integration

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, M |
| Depends on | A8b, contract K2 |
| Files | `apps/web/src/components/anpr/**`, `routers/anpr.py`, API schemas |
| Scope | Show score, reasons and policy version; optional consent-based "save correction" |
| Not included | Automatic acceptance stays off. It may be enabled only after A9 reports independent evidence and the owner approves. No model or threshold change |
| Accepted when | Default behaviour is still review-only; nothing is stored unless the user chooses it |
| Regression tests | Default-off test; reasons shown; no-storage test |
| Evidence | CI output; screen recording |
| Commit boundaries | 1) response fields 2) UI 3) optional correction |
| Handoff | Confirms the frozen files were not changed |

#### C10. Deployment and reproducible start

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Codex, P1, L |
| Depends on | C8, C9 |
| Files | `Dockerfile`, `.dockerignore`, `infra/**`, `apps/web/**`, `tests/test_ci_container_config.py` |
| Scope | Clean-clone instructions, one start command, container build, wider browser coverage, paths that do not depend on the working folder |
| Not included | No shared, LAN or public deployment, no production claim |
| Accepted when | A person who did not build it starts it from a clean clone using the written steps |
| Regression tests | Container configuration test; Playwright on both main workflows |
| Evidence | Clean-clone log; demo recording |
| Commit boundaries | 1) paths and start command 2) container 3) browser coverage |
| Handoff | Run instructions for the README (Claude Code) |

### Claude Code cards

#### A1. CI repair (Q5)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P0, M |
| Depends on | H0 and H1 to start; C2 to merge |
| Files | `.github/**`, Python requirements, `tests/**` it owns |
| Scope | Read the failing log, fix dependencies, make asset-dependent tests skip with a reason, explain the tracker `frame_rate` failure |
| Not included | No weakened assertions; no API test on the owner's machine; no edit to C2's temporary files |
| Accepted when | CI passes on a pull request, and every skip states the missing asset |
| Regression tests | The existing suite; a guard that fails if the skip count rises unexpectedly |
| Evidence | CI run link; table of failure, cause and fix |
| Commit boundaries | 1) dependencies 2) skips 3) tracker cause |
| Handoff | Requests to Codex for any fix in Codex-owned tests |

#### A2. Parking provenance policy (F8, F17)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P0 (parking), M |
| Depends on | C2; writes contract K1 first |
| Files | `src/parking/**`, `parking_occupancy_job_manager.py`, `stability_job_manager.py`, `configs/stability/**`, `configs/parking/**`, parking tests it owns |
| Scope | Assess camera stability on the exact video being processed. An earlier assessment may be reused only if source video, camera, reference image, verified layout and stability configuration all match. Define how old evidence is labelled. Keep fail-closed behaviour and human-verified geometry |
| Not included | No API route, schema, migration or UI edit (C1); no new parking feature |
| Accepted when | A different clip is never authorised by another clip's assessment; any mismatch or missing identity blocks; the policy function returns unavailable on any mismatch and never labels footage without a trusted capture time as current |
| Regression tests | Same clip reused, different clip, unstable clip, changed layout, changed reference, changed configuration, missing hash, unknown capture time |
| Evidence | Test output; policy table |
| Commit boundaries | 1) K1 contract 2) runtime binding 3) policy function |
| Handoff | K1 and any new column request to Codex |

#### A3. Research environment

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, M |
| Depends on | A1 |
| Files | New environment files, `configs/training/**`, `scripts/**` |
| Scope | Separate locked environment, run folder layout, config and hash record for each run |
| Not included | The existing `.venv` is never changed; MLflow and DVC are optional |
| Accepted when | A second machine or cloud session can recreate the environment from the lock file |
| Regression tests | Import smoke test in the new environment |
| Evidence | Lock file; environment notes |
| Commit boundaries | 1) lock file 2) run record format |
| Handoff | How to run it, for the owner |

#### A4. Synthetic plates and dataset builder

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, L |
| Depends on | A8a, A3 |
| Files | `src/anpr/**`, `scripts/**`, `configs/**`, `tests/**` it owns |
| Scope | Import data in the A8a manifest format, remove duplicates, split by vehicle and session, check for leakage, seeded synthetic generator |
| Not included | No real plate string in Git; synthetic results are never reported as real accuracy |
| Accepted when | The same seed gives the same hashes; the builder refuses a plate or a near-identical image that appears in two sets, including against Witvix |
| Regression tests | Seed test; leakage test; negative and unreadable rows accepted |
| Evidence | Dataset card; manifest hashes |
| Commit boundaries | 1) import and duplicate check 2) splits and leakage check 3) generator |
| Handoff | Dataset card and hashes to the owner |

#### A5. OCR fine-tuning feasibility

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, M |
| Depends on | A3, A4 |
| Files | `scripts/**`, `src/anpr/**`, `configs/training/**` |
| Scope | A tiny fine-tune, ONNX export, load in the current adapter, timing |
| Not included | No accuracy claim from the tiny run |
| Accepted when | The exported model loads in the adapter and matches the training framework's output on sample crops |
| Regression tests | Export parity test; adapter load test |
| Evidence | Feasibility note with a go or no-go |
| Commit boundaries | 1) tiny run 2) export and parity |
| Handoff | Go or no-go to the owner before A6 |

#### A6. OCR training, comparison and failure analysis

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, L |
| Depends on | A5 |
| Files | `src/anpr/**`, `scripts/**`, `configs/training/**`, `docs/anpr/**` |
| Scope | Runs R0 to R7 in the ML plan, paired comparison, failure table |
| Not included | No use of calibration, shift or held-out data |
| Accepted when | The O1 table exists with raw and cleaned results for the same plates |
| Regression tests | Evaluator tests; reproducible rerun of the chosen model |
| Evidence | Run records, weight hashes, comparison table |
| Commit boundaries | One per run group |
| Handoff | Chosen model and hash for A8b |

#### A7. Pothole detector improvement (optional)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P2, L |
| Depends on | C7, C4 stage counts |
| Files | `src/ml/**`, `scripts/**`, `configs/training/**` |
| Scope | One detector comparison on validation data if time allows |
| Not included | Starts only if the ANPR path is on schedule; no new test-set claim |
| Accepted when | A choice made on validation and reported against the baseline |
| Regression tests | Provenance test for the new checkpoint |
| Evidence | Model card; comparison table |
| Commit boundaries | 1) config 2) result |
| Handoff | New pinned hash request to Codex if adopted |

#### A8a. Evaluation protocol, collection kit and one acceptance contract (F18, F19)

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P0 (research), M |
| Depends on | H0, H1 |
| Files | `src/anpr/**`, `scripts/car_eval.py`, `docs/anpr/**`, ANPR tests it owns |
| Scope | Written protocol; minimum collection and labelling sheet; random vehicle and session IDs; consent requirements; labelling instructions; one scoring unit in both evaluators; one acceptance rule for every OCR engine |
| Not included | No score fitting, no threshold choice, no dataset builder (A4) |
| Accepted when | Collection can start from this task alone; both evaluators give the same counts on the same fixture; under `review_only` no engine can accept; calibration size, stopping rule and clustering rule are written down |
| Regression tests | Fixtures for duplicates, two plates, several readings from one image, negatives, unreadable, unavailable; same-labeller row refused; EasyOCR review-only test |
| Evidence | Protocol document; test output |
| Commit boundaries | 1) protocol, sheet, consent and labelling text 2) evaluators 3) acceptance rule |
| Handoff | Collection kit to the owner in week 1; K2 draft to Codex |

#### A8b. Reliability score and freeze

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, L |
| Depends on | A6, A8a, development data |
| Files | `src/anpr/**`, `configs/**`, `docs/anpr/**` |
| Scope | Compare acceptance methods, pick one score and one threshold on development data, freeze everything with hashes |
| Not included | No calibration or shift data |
| Accepted when | Freeze record signed off by the owner: weights, code commit, preprocessing, score, threshold, protocol |
| Regression tests | Frozen-hash check; policy unit tests |
| Evidence | Ablation table; freeze record |
| Commit boundaries | 1) methods 2) ablation 3) freeze |
| Handoff | Final K2 to Codex; request H6 |

#### A9. Independent evaluation

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P0 (research), M |
| Depends on | A8b, H4, H5, H6 |
| Files | `scripts/**`, `docs/anpr/**` |
| Scope | One calibration run, one run on the challenging set, one held-out Witvix run, each only after approval |
| Not included | No change to any frozen item; no second run |
| Accepted when | Every planned number is reported, whether or not the target is met |
| Regression tests | Hash check before the run; bound calculation checked against known values |
| Evidence | Result files with counts, bound and hashes |
| Commit boundaries | 1) results as produced 2) analysis |
| Handoff | Results to the owner: decides whether the policy may be enabled |

#### A10. Research documents and viva evidence

| Field | Detail |
| --- | --- |
| Owner, priority, effort | Claude Code, P1, L |
| Depends on | A9, C10 |
| Files | `docs/**` except `docs/api/**`, `README.md` |
| Scope | Model cards, final report, contribution statement, demo script, corrected outdated documents |
| Not included | No number without a source file |
| Accepted when | Every number traces to a file and commit; the six supervisor requirements are each answered |
| Regression tests | Link and number check |
| Evidence | Report, cards, slides content |
| Commit boundaries | One per document |
| Handoff | Final draft to the owner |

## 6. Worktree provisioning (for later; not executed)

A new worktree contains **only committed files**. It will not contain the planning documents (until H0),
the parking correction (until H1), weights, datasets, `.venv`, `outputs/`, `.next`, `node_modules` or
Playwright browsers.

1. The owner completes H0 and H1, then fetches. Every task branch must descend from both the approved H0 and
   H1 commits. The local `main` and the local copy of `origin/main` are both stale, so do not branch from them
   without checking.
2. Create the worktree in a folder outside this repository, on `codex/<id>-<name>` or
   `claude/<id>-<name>`.
3. Create a new Python environment inside the worktree. Never reuse or link the existing `.venv`.
4. Run `npm ci` in `apps/web` only for a web task. Install Playwright browsers only for C6 and C10.
5. Copy only the weights the task needs, and check their hashes. Do not link them. Never copy
   calibration, shift or held-out data.
6. Set `DATABASE_URL`, `MEDIA_ROOT` and `ROADSENSE_SESSION_STORAGE` to folders inside the worktree
   before importing or starting the API. The default database path is relative to the working folder.
7. Check free disk space first. Keep one full environment per agent.
8. Stashes are shared by all worktrees. Do not create, apply or drop any.
9. The owner removes finished worktrees, without force.

## 7. H0 and H1: exact files

**H0 (`88e5b7f`) and H1 (`84a7c46`) are committed locally.** The index already holds two unrelated staged
entries. A plain `git commit`, `git add .`, `git add -A` or `git commit -a` would include the wrong files.

**H0, nine files:** `AGENTS.md` and, in `docs/rebuild/`, `00_REBUILD_PLAN.md`, `01_WORK_SPLIT.md`,
`02_ML_PLAN.md`, `03_PROJECT_REPORT.md`, `04_BASELINE_FINDINGS.md`, `05_EXECUTION_TRACKER.md`,
`06_AGENT_HANDOFF.md`, `FULL_REPORT.md`.

**H1, six files, in a separate commit after review:** `apps/web/src/lib/parkingApi.ts`,
`apps/web/src/lib/types.ts`, `apps/web/src/components/ParkingLayoutView.tsx`,
`apps/web/src/components/ParkingOccupancyPanel.tsx`, `apps/web/src/components/ParkingSetupGuide.tsx`,
`tests/test_web_api_paths.py`.

**In neither:** the staged `.agents/skills/developing-with-streamlit` and
`.claude/skills/developing-with-streamlit`, the untracked
`configs/training/pothole_yolov8s_rdd2022_india_v2.yaml`, and the three stashes.

Name every path in the commit command, so that the two staged entries stay staged and are not committed:

```text
git add -- <the untracked files from the list>
git commit -m "<message>" -- <every file from the list>
git show --stat HEAD      (check: nine files for H0, six for H1)
git status --short        (check: the two staged entries are still there)
```

## 8. Working rules

1. One task, one branch, one pull request. The other agent reviews; the owner merges.
2. Never `git reset --hard`, `git clean`, or drop a stash. Three stashes exist; leave them.
3. **No API test on the owner's machine until C2 is merged.**
4. Never open or run inference on calibration, shift or held-out data before H6.
5. Never install into the existing `.venv`.
6. An API change includes the regenerated `docs/api/openapi.json`.
7. Stage and commit by named path only. Never use blanket staging.
8. Update [05_EXECUTION_TRACKER.md](05_EXECUTION_TRACKER.md) and use the template in
   [06_AGENT_HANDOFF.md](06_AGENT_HANDOFF.md). Claude Code owns both files; Codex puts its update in the
   handoff note.
9. Stop and ask the owner when a task needs an irreversible step or another owner's file.
