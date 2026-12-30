# Baseline findings F1–F19

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Revised 30 December 2026 against commit `7dfc0e8` on `docs/rebuild-plan`. The later commit
`88e5b7f` adds documents only. `84a7c46` then commits the F1 parking correction, so line numbers
for F1 refer to `7dfc0e8`. Every finding below was checked again by reading the source. **No test, server,
model or browser was run**, so runtime behaviour is unverified throughout.

Paths starting with `routers/`, `services/`, `main.py` are under `services/api/app/`.

## 1. Summary

| ID | Finding | Severity | Owner | Task | Codex's claim |
| --- | --- | --- | --- | --- | --- |
| F1 | Parking client calls wrong routes and reads wrong fields | P0 | Codex | C1 | Accepted |
| F2 | Tests write to the real database and storage | P0 | Codex | C2 | Accepted, widened |
| F3 | Source frame number used as a sampled-frame index | P0 | Codex | C4 | Accepted |
| F4 | Session rerun, cancel and restart are unsafe | P0 | Codex | C3 | Accepted, widened |
| F5 | Frames held in memory; blocking work on the event loop | P1 | Codex | C5 | Accepted |
| F6 | Dashboard does not end or explain failed and cancelled jobs | P1 | Codex | C6 | Accepted with its qualification |
| F7 | SPLIT and MERGE only change a status | P1 | Codex | C7 | Accepted |
| F8 | Stability decision not tied to the processed video | P0 (parking) | Claude Code | A2 | Accepted |
| F9 | Restart recovery list is incomplete | P2 | Codex | C3 | Accepted; lower severity |
| F10 | Health screen shows fixed text | P1 | Codex | C8 | Accepted |
| F11 | No authentication outside the optional ANPR key | P1 | Codex | C8 | Accepted; exposure unverified |
| F12 | Model loader deadlocks on its own lock | **P0** | Codex | C0 | Accepted; wider effect, cause still unproven |
| F13 | Evidence crop is not the representative frame | P0 | Codex | C4 | Accepted, widened |
| F14 | Tracker failures hidden; candidates can be lost | P0 | Codex | C4 | Accepted, widened |
| F15 | Either deletion option removes the whole session folder | P0 | Codex | C3 | Accepted |
| F16 | Empty processing reported as complete | P0 | Codex | C5, C7 | Accepted, widened |
| F17 | Capacity joins evidence that may not match | P0 (parking) | Both, separate files | A2, C1 | Accepted, with one limit noted |
| F18 | `review_only` does not stop EasyOCR accepting | P1 | Claude Code | A8a | Accepted |
| F19 | The two evaluators count different things | Research blocker | Claude Code | A8a | Accepted, widened |

## 2. Findings in detail

### F1. Parking client routes and fields
- **Evidence:** committed `apps/web/src/lib/parkingApi.ts:372–400` calls `/api/v1/occupancy/jobs/...`;
  `routers/parking/occupancy_jobs.py:254–401` serves `/api/v1/parking/jobs/...`. The working-tree
  change corrects the five paths and maps `current_state` to `final_state`.
- **Not verified:** a rebuilt app in a browser.
- **Closed when:** details, cancel, video, manifest and timeline work in a browser.

### F2. Tests use real data
- **Evidence:** `test_parking_evidence_workflow.py:33–45` and `test_parking_retention_hardening.py:236–247`
  commit through the application's `async_session_factory`.
- **Also found:** the shared `client` fixture replaces the database only. An upload test in
  `test_sessions_api.py:21` writes through `settings.session_dir`, which is the real
  `outputs/sessions`. `video_processor` keeps its own reference to the real factory, so a future
  processing test would also reach the real database.
- **Closed when:** no test can open the real database or write to real storage. Equal row counts
  are not enough, because existing rows could have been changed.

### F3. Wrong frame index
- **Evidence:** `video_processor.py:315–316` indexes the sampled list with a source frame number
  produced by `src/media/frame_pipeline.py:88`.
- **Example:** at 30 fps sampled at 5 fps, source frame 60 picks list item 60, which is source frame
  360, ten seconds later. Source frames from 150 onward get no crop when 150 frames are sampled.
- **Closed when:** fixed together with F13.

### F4. Session lifecycle
- **Evidence:** `routers/sessions.py:156–164` checks the state but does not reserve the job;
  `video_processor.py:81` discards a cancel request at start; reruns add artifacts that
  `routers/sessions.py:257–262` then reads with `scalar_one_or_none`.
- **Also found:** `queued` is not in the active list and is not set when a job starts, so two quick
  requests can both be accepted. Cancellation is only checked in the detection loop, not while
  grouping or encoding. A session interrupted by a restart stays in an active state, so every later
  request returns 409.
- **Review history is at risk:** `models/entities.py:78, 111, 139, 146` delete events and review actions with
  their parent. A rerun fixed by removing old events would silently erase human decisions.
- **Closed when:** tests cover double submit, queued cancel, late cancel, rerun and restart, and a rerun never
  deletes a review decision.

### F5. Memory and blocking
- **Evidence:** `video_processor.py:136, 225` keeps every annotated frame; `:160` runs inference and
  `:369` encodes inside async code; `routers/sessions.py:69` reads the whole upload into memory.
- **Estimate:** 1,000 frames at 1080p is about 6 GB. Not measured.
- **Closed when:** memory does not grow with clip length and the API answers during a job.

### F6. Dashboard states
- **Evidence:** `apps/web/src/app/page.tsx:101` refreshes only on `complete`; `:140–142` treats every
  state except `complete` and `failed` as running; `VideoViewport.tsx:46` plays the raw video.
- **Qualification:** a WebSocket failure message can appear briefly. The stored state is not
  refreshed and the stored error is not shown.
- **Closed when:** browser tests cover complete, failed and cancelled.

### F7. SPLIT and MERGE
- **Evidence:** `routers/road_events.py:46–47` writes `SPLITED` or `MERGED` and nothing else. The
  buttons in `ReviewPanel.tsx:194–217` offer only Confirm, Reject and Revisit, so this is an API defect.
- **Closed when:** the API rejects the two actions, or they are implemented.

### F8. Stability decision and video
- **Evidence:** `parking_occupancy_job_manager.py:415–423` computes the input video hash, but the
  re-check at `:455–492` never compares it with the assessment's `video_sha256`.
  `camera_stability_v1.yaml:15` allows the decision for 86,400 seconds.
- **Note:** both hashes are already stored, so detection needs no new column.
- **Decision D3:** assess stability on the exact video being processed. Reuse needs matching source video,
  camera, reference image, verified layout and configuration.
- **Closed when:** no clip can be authorised by another clip's assessment.

### F9. Restart recovery states
- **Evidence:** `main.py:73` omits `PENDING`, `TRACKING` and `RENDERING`.
- **Qualification:** the worker writes `VALIDATING`, `DETECTING`, `CLASSIFYING_OCCUPANCY`, `ENCODING`
  and `PUBLISHING`; it was not seen to write the three omitted states.
  `test_parking_retention_hardening.py:299–328` inserts `TRACKING` and `RENDERING` rows through the
  real factory, which can explain the stored rows. They are not evidence of production failures.
- **Closed when:** every non-final state in the model is recovered.

### F10. Health screen
- **Evidence:** `SystemHealthModal.tsx:62, 67` shows fixed text; `routers/health.py:126–127` falls back
  to "FFmpeg 9.0.1" and always returns zero active jobs.
- **Closed when:** each value is measured or removed.

### F11. Authentication
- **Evidence:** `routers/anpr.py:37` is the only router with an access dependency, and it is optional
  (`core/auth.py:86–100`). The default host is `127.0.0.1` (`core/config.py`).
- **Not verified:** whether the API is ever exposed on a network.
- **Closed when:** frontend and backend listen on localhost only and this is stated. Authentication must be
  reconsidered before any shared, LAN or public use.

### F12. Model-loader deadlock
- **Evidence:** `services/model_loader.py:17` creates `threading.Lock()`. `get_verified_model()` takes it
  at `:38` and calls `get_verified_model_info()` at `:39`, which takes it again at `:26`. This blocks
  forever, including when the metadata is already cached. The caller is `video_processor.py:118`.
- **Wider effect than reported:** the caller is an async function on the server's event loop. A blocked
  lock there stops the whole API process, including ANPR, parking and health, until it is restarted.
  The session has already been saved as `validating`, so F4 then keeps it stuck.
- **What is not proven:** that this caused the owner's failure. The 28 December audit found no session
  rows in `outputs/roadsense.db`. The default database path is relative to the working folder, so a run
  may have used another file.
- **How to confirm later:** the last stored state is `validating` and the health page stops answering.
- **Closed when:** first, cached and concurrent loads return within a time limit, a failed
  verification still raises, and health stays responsive.
- Do not retrain YOLO for this.

### F13. Representative evidence
- **Evidence:** `src/tracking/bytetrack_adapter.py:224–227` records the best frame.
  `event_fusion.py:94–109` drops it, keeping the best box and the first frame.
  `video_processor.py:315–325` crops the first frame with the best frame's box.
- **Also found:** the crop is taken from the annotated frame, so drawn markers appear in the evidence.
  On the track path the representative detection ID is never set. File names use the track ID or the
  first frame, so two untracked events starting on one frame overwrite each other.
- **Closed when:** frame, time, box and detection ID stay together, the crop comes from the
  unannotated frame (privacy mask applied if requested), and file names use the event ID.

### F14. Tracking failures and lost candidates
- **Evidence:** `bytetrack_adapter.py:149–153, 172–175` returns nothing on any tracker error.
  `video_processor.py:285–310` clusters raw detections only when there is no stable track at all.
  `:204–213` links tracks by confidence value alone.
- **Also found:** a time gap over 3 seconds resets the tracker and clears the tracks already recorded
  (`:140–141`). This needs a sampling rate below about 0.33 fps, which the API allows but does not
  default to.
- **Lead for the fix:** tracker rows appear to carry the input detection's index, which would replace
  confidence matching. Confirm this against the installed Ultralytics version first.
- **Unmatched detections** become deduplicated low-support candidates. They need review and are never counted
  as confirmed hazards. A tracker failure is a different outcome and is reported as a failure.
- **Closed when:** errors are visible, matching is deterministic, and counts are kept for raw,
  tracked, rejected and proposed items.

### F15. Deletion
- **Evidence:** `routers/sessions.py:196–199` removes the whole folder if either option is set, with
  errors ignored, and does not check for a running job. All options default to true.
- **Closed when:** source, artifacts and record are deleted separately, active sessions are refused,
  and partial failure is reported.

### F16. Empty processing marked complete
- **Evidence:** `video_processor.py:375–377` writes an empty MP4 and `:422` marks the session complete.
- **Also found:** decoding stops quietly at the first unreadable frame
  (`src/media/frame_pipeline.py:82–83`), so a damaged clip can be reported complete after a few frames.

| Outcome | Required status |
| --- | --- |
| Frames decoded, zero detections | COMPLETE |
| Zero frames decoded | FAILED |
| Decoding stopped early | COMPLETE with a visible partial-coverage warning, or FAILED; decided in C5 |
| Encoded video invalid | FAILED |
| Detector unavailable | FAILED or UNAVAILABLE |
| Operator cancelled | CANCELLED |

### F17. Capacity evidence
- **Evidence:** `routers/parking/hazards_capacity.py:445–451` and `:486–492` pick the latest assessment and
  latest job separately. `:496–500` measures age from job completion. `ParkingSetupGuide.tsx:166` says
  "Usable now".
- **Limit already present:** `src/parking/capacity_policy.py:82` treats occupancy older than 300 seconds
  as stale. The risk is therefore an old recording looking current for five minutes after processing.
- **Note:** the job already stores its layout, reference and assessment IDs, so most matching needs no
  new column. No capture time is stored, so that part needs a migration (Codex).
- **Closed when:** all identities in contract K1 match, and footage without a trusted capture time is
  shown as a historical estimate.

### F18. Acceptance policy
- **Evidence:** `src/anpr/acceptance_policy.py:41–43` sets review-only for RapidOCR alone.
  `local_runtime.py:45` defaults to EasyOCR and `pipeline.py:106` to a 0.75 threshold, so starting the
  API without the launcher can accept EasyOCR readings under a policy named `review_only`.
  `scripts/serve_anpr_local.py` defaults to RapidOCR.
- **Closed when:** no engine can accept unless an enabled, validated policy says so. Raw text is kept,
  and the reviewed candidate stays a separate field.

### F19. Evaluation units
- **Evidence:** `src/anpr/evaluation.py:108–155` scores plates. `scripts/car_eval.py:98–106, 136–143`
  scores images, and any matching text counts as a hit.
- **Also found:** the car manifest requires two non-empty labels, so it cannot hold negative images or
  unreadable plates. Its vehicle types are only `car`, `suv` and `other`. An image with two correctly
  read plates counts as a wrong acceptance, because one reference is compared with every accepted
  reading. In the plate evaluator, an accepted duplicate of a correct plate also counts as wrong.
- **Closed when:** both evaluators follow the protocol in the ML plan and agree on shared fixtures.

## 3. Open questions

These were H1–H5 in the first version. They are renamed because H now means an owner task.

| ID | Question | Answered by |
| --- | --- | --- |
| Q1 | Are missing potholes mostly low recall, or lost in tracking? | Stage counts from C4 |
| Q2 | How often does confidence-only matching link the wrong track? | C4 tests |
| Q3 | Does parking flicker occur on a real lot? The one job used unsuitable ferry-deck footage | Not planned; parking is a preview |
| Q4 | Did F12 cause the owner's road failure? | C0, then one permitted clip |
| Q5 | Why did CI fail (`pi_heif`, weights, tracker `frame_rate`, manifests)? | A1, from the log |

## 4. Where this plan differs from the Codex review

Codex's second review accepted the C0 order and the title, and moved the road work to weeks 4–6. Its
corrections on review history, low-support candidates, stability, migrations and clustering are included.

| Point | Codex | Decision here | Reason |
| --- | --- | --- | --- |
| Calibration size | 500–600 photos | Accept as the target, with a stated limit | At 35% acceptance it gives about 175–210 accepted, below the 236 needed to stay under 2% after one error. An 80% chance of 236 needs about 704 photos |
| Real-data collection | Weeks 4–5 | Weeks 2–8, alongside engineering | 750–950 photos in two weeks is about 375–475 vehicles a week. Over seven weeks it is 107–136 |
| C0 after A1 | C0 waits for CI repair | C0 depends on C2 only | CI repair may take longer, and C0 needs no model assets or database |
| C9 before A9 | Integrate, then evaluate | Same order, but switched off by default | Enabling an unevaluated policy would contradict F18 |
| Title "Risk-Controlled" | Recommended | "Selective" used instead | It suggests a guarantee that section 8 of the ML plan forbids claiming |
| F9 severity | P0 task group | P2, still fixed in C3 | No evidence that the worker reaches the omitted states |
| F12 as cause | Strong explanation | Agreed as a defect, unproven as the cause | No stored session shows it |
| Migration order | C1's migration before C3's (previous version) | Whichever is ready first merges; the other rebases | The two change different tables, and the old order made road work wait for parking |

Outdated statements to correct in A10: documents still say the map is a placeholder and that no API
container exists.
