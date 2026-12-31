# RoadSense India: audit, plan and engineering agreement

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

Master document, revised 30 December 2026. Code checked at commit `7dfc0e8`. It contains the full text of
the seven documents in `docs/rebuild/`, plus the original audit and novelty review. The earlier 18-page PDF
is out of date.

**Status: final documentation revision. H0 (`88e5b7f`) and H1 (`84a7c46`) are committed
locally. No implementation, test or model run has been made.**

## What changed in this revision

1. Codex's review was checked against the source. F1–F11 are kept, F9 is qualified, and F12–F19 are added.
2. The model-loader deadlock (F12) is an immediate P0 task, C0.
3. Every file has one owner, including those the review left unassigned.
4. The evaluation protocol comes before data collection.
5. Evaluation sizes, two data routes and rules for clustering and labelling are fixed before collection. The 2%
   figure is a target, not a promise.
6. Optional technology is reduced.
7. Eight differences from the Codex review are listed with reasons in Part G, section 4. The owner's decisions
   are in Part C, section 9.
8. After Codex's second review: review history survives reruns, unmatched detections become low-support
   candidates, stability is assessed on the processed video, migrations never fork, the schedule is
   realistic, and H0 and H1 have exact file lists.

## Contents

| Part | Title | Source file |
| --- | --- | --- |
| A | Original audit, 28 December 2026 | This file only |
| B | Novelty review | This file only |
| C | Rebuild plan | `00_REBUILD_PLAN.md` |
| D | Work split and task cards | `01_WORK_SPLIT.md` |
| E | ML plan | `02_ML_PLAN.md` |
| F | Project report | `03_PROJECT_REPORT.md` |
| G | Findings F1–F19 | `04_BASELINE_FINDINGS.md` |
| H | Execution tracker | `05_EXECUTION_TRACKER.md` |
| I | Agent handoff | `06_AGENT_HANDOFF.md` |

# Part A. Read-only audit

This part is the original audit of 28 December 2026, kept as a record. Where it differs from Parts C to G, those parts are current. Snapshot date: 28 December 2026. Findings describe commit `7dfc0e8` unless they say "working tree". No workflow was observed live: nothing was listening on ports 3000 or 8000.

## A1. Verdict

Plate recognition (ANPR) is a credible deliverable. Road inspection has its model but has real code defects. Parking's built web app calls API paths that do not exist. The project should be trimmed and repaired one workflow at a time, not rewritten.

## A2. Project understanding

RoadSense is currently several prototypes behind one sidebar. It began as road-condition inspection (manual annotation, a custom pothole detector, dashcam review), added a dashboard and fixed-camera parking, and now puts ANPR first for the college problem statement. The README leads with ANPR while the header, upload button and older documents still present a road-operations platform.

Proposed coherent statement: *a local, operator-assisted tool that reads vehicle plates from still images and flags possible potholes in recorded video, with every result reviewed by a person.* Parking is a research preview. No data link exists between plate readings and parking bays, road events or vehicle owners.

## A3. Repository snapshot

| Item | State at audit |
|---|---|
| GitHub `main` | `2a00cd4`, pull request #13 merged |
| Local checkout | `feat/anpr-foundation` at `7dfc0e8`, same files as remote `main` |
| Local `main` | Stale, at the initial commit |
| Uncommitted | 5 parking UI files, `tests/test_web_api_paths.py`, a YOLOv8s config, 2 staged `.agents`/`.claude` entries |
| Stashes | 3, untouched |
| Added after the audit | Branch `docs/rebuild-plan` with uncommitted `docs/rebuild/` and `AGENTS.md` |

## A4. Module status matrix

Status terms: a user report is not a verified run; code presence is not proof of a working workflow.

| Module | Intended | Actual code and evidence | Status | Main limitation |
|---|---|---|---|---|
| ANPR | Read and review plates | Upload, detect, OCR, checks, review, export; validation reports exist; owner reports it works | Working (owner report) | Truck-heavy data; held-out test pending |
| Drive sessions and road inspection | Video to reviewed report | Full code path; pothole model provenance verifies on this Mac; no session run or log found | Broken in code, not run | F3 to F7, F12 to F16 |
| Parking layout and occupancy | Bay states and safe capacity | Layout, stability gate and occupancy exist; one job completed 22 November | Broken in built UI | F1, F8, F9, F17 |
| Map | Place events from a GPS log | GPX, NMEA, CSV import; interpolation; MapLibre; GeoJSON export | Implemented, not run | Needs separate GPS log and online map tiles |
| Live camera | Live inference | Browser preview only; `/api/v1/live/offer` returns `supported=false` | Placeholder | No frame reaches a model |
| Health and banners | Actionable status | Some real checks, some fixed text | Partial | F6, F10 |
| Command center | Review selected session | Shows session and review queue | Partial | Depends on drive sessions |

Notes on the map: the maximum interpolation gap is 30 s, so events in longer gaps or outside the track stay unplaced; positions are interpolated from the log, not surveyed pothole locations; only map tiles need the internet.

## A5. Failure findings

F1–F11 came from this audit. F12–F19 came from Codex's review. The current text of all nineteen is in
Part G and replaces the original tables.

## A6. Hypotheses (not verified)

| ID | Hypothesis | Confidence | How to test |
|---|---|---|---|
| Q1 | "No potholes" is mostly low recall (31%), and tracking drops single-frame hits | Medium | Run a permitted non-test clip; count raw detections against events |
| Q2 | Track IDs are mislabelled because they are matched by confidence only (`video_processor.py:207`) | Fragile for certain; impact unmeasured | Two boxes with near-equal scores |
| Q3 | Parking flicker comes from small, distant vehicles | Medium | Label the clip's bays over time |

About Q3: the last real job logged 83 state changes across 4 bays and ended with all four vacant. The footage is a ferry deck with a distant parking area. The reference frame shows vehicles inside at least one bay outline, and two outlines sit on the empty ramp, so it is not suitable evidence either way.

Why road processing fails for the owner is not proven. Codex later found a deadlock (F12) that would stop it before the first prediction. The database has no drive sessions and no log of one running was found. Missing weights are ruled out: the pinned checkpoint and provenance verify. A newly built dashboard may also differ from the one observed by the owner.

## A7. CI findings

The latest run on `main` (run 47627339392, 6 December) failed the Python job and passed the frontend typecheck. Logs need sign-in, so the previously reported 554 passed, 16 failed, 2 skipped was not rechecked.

| Reported failure | Assessment |
|---|---|
| `pi_heif` import | Likely a missing dependency: Ultralytics imports it, it is installed locally, CI does not pin it |
| Missing YOLO weights | Tests assume local assets that Git excludes (test isolation) |
| ByteTrack `frame_rate` | Unexplained: local Ultralytics 8.4.124 accepts it; needs the log |
| Parking validation manifests | Possibly a cascade from the errors above; needs the log |

A local log from 23 November shows 573 passed, 1 failed (`test_split_scale`). That is history, not a current result.

## A8. Model and evidence assessment

| Measure | Evidence (validation unless stated) | What it does not show |
|---|---|---|
| Plate detector | Precision 0.998, recall 0.947, mAP50 0.992, mAP50-95 0.847 | Performance on cars or new cameras |
| OCR as read | 37/94 (39.4%), CER 24.1% | Independent accuracy |
| With cleanup | 58/94 (61.7%), CER 18.4%, 21 fixed, 0 broken | Rule was designed on the same data |
| Format check | Pattern-fitting reads 58/61 exact; non-fitting 0/29 | That a registration is valid |
| Opt-in auto-accept | 33/94 accepted, 0 wrong, 95% upper bound about 8.7% | Zero risk |
| Runtime | Median about 0.61 s per image on M4 | HTTP, UI or cold start |
| Pothole detector (one held-out run) | P 35.5%, R 31.5%, mAP50 29.3%, mAP50-95 10.8% | Usable road coverage |

A newer YOLOv8s pothole run stopped after 8 of 40 epochs (validation mAP50 about 0.09) and saved no weights. It is not a result. Real-world generalisation is unmeasured for every model.

## A9. Documentation drift

| Claim in documents | Current fact |
|---|---|
| README: map not implemented or placeholder | A MapLibre map and GPS import exist |
| Privacy threat model: MapLibre not implemented | Same as above |
| Architecture overview: no API container | A `Dockerfile` exists; no evidence it was built |
| Some documents: ANPR schema 1.2 | Code is at 1.3 |
| Architecture overview links `routers/parking.py` | It is now a folder |
| README: memory-bounded pipeline | Not true for the drive worker (F5) |
| Architecture diagram: PostGIS | No spatial columns or queries are used |

## A10. Recruiter and jury review

**Convincing:** a plate detector trained in the project, an adapted OCR recogniser, an engine comparison, failure analysis and honest limits. Hash-pinned models and review-first design are good engineering.

**Say accurately:** the plate detector was trained; EasyOCR was adapted; RapidOCR is pretrained; YOLO, ByteTrack and MapLibre are integrations.

**Biggest credibility risk:** the fictional owner record is shown by default (`RegistrationCard.tsx:61`). It is labelled and excluded from exports, but a fake name beside a real plate and real RTO office can look like a real lookup in a screenshot. Recommendation: remove it.

**Other risks:** unfinished tabs hide the strongest work, red CI on a public repository, no licence file detected. The plate dataset is CC BY-NC, so avoid commercial claims.

**Evidence a reviewer would expect:** one held-out ANPR run, a small double-labelled car set, green CI and a short demo recording.

**Three-minute demonstration:** a good image; a low-light failure; why the raw text is kept; the 39% to 62% story with its caveat; what you would measure next.

## A11. Real-user assessment

No user benefit has been demonstrated for any of these; all are proposed.

| User and problem | Input and hardware | Useful today | Human decides | If it is wrong | Missing |
|---|---|---|---|---|---|
| Gate attendant: record plates | Close, well-lit still image | Suggested reading and crop | Final text | Wrong vehicle logged | Camera feed, log, car and night evidence, retention |
| Parking operator: free bays | Fixed camera, verified layout | Little | Layout, hazards, inspection | Driver sent to a full or unsafe bay | Reliable states, continuous video, daily recheck |
| Municipal inspector: find potholes | Dashcam video, GPS log | Candidate queue once F3 to F6 and F12 to F16 are fixed | Confirm or reject | Damage missed | Much better recall, severity, work orders |
| Fleet team: audit routes | Video from many vehicles | Little | Confirm or reject | False reassurance | Batch processing, automatic GPS, accounts |

Constraints across all: camera geometry, vehicle type, low light, false detections, GPS quality, privacy of plates, upkeep effort and no integrations.

## A12 and A13. Priorities and next milestone

Replaced by the task order in Part D and the schedule in Part C. The milestone is unchanged: one permitted
clip becomes one reviewed, downloadable report (objective O3).

## A14. What the audit did and did not do

No repository file, commit or Git state was changed during the audit, and no inference, test, build or server was run. The pothole model was hash-checked without loading it, the database was read in read-only mode (very recent unmerged writes could be missed), and one test-media frame was viewed. ANPR held-out data and `.env` files were not opened. Not every component or router was read line by line, especially parking layout and capacity code.

# Part B. Novelty review

## B1. What exists in the project

| Idea | Novel? | Why |
|---|---|---|
| YOLO plate detection and OCR | No | Standard pipeline |
| Indian format and state-code checks | No | Open-source projects already do format-constrained decoding |
| Blur and tilt warnings | No | Image-quality scoring for OCR is established |
| Auto-accept gate `rapidocr_gated_v1` | Promising | Score, format and state code together with an error bound; small and unproven |
| Parking capacity excluding damaged bays | Possibly | No paper or patent combining them was found, but the pipeline is not reliable and there is no site data |

## B2. Proposed contribution

**Selective ANPR:** accept a plate automatically only under a policy whose error was measured on
independent data, and send everything else to a person. This is applied work that combines known methods.
It is not a new algorithm and not patent-level novelty.

The contribution would consist of:

1. Indian plate-specific reliability assessment.
2. Comparison of OCR confidence and format checks.
3. Image-quality signals.
4. Agreement between independent OCR readers.
5. Human review for uncertain readings.
6. Evaluation of a fixed policy on independent data.
7. Risk against coverage.
8. Behaviour under changed conditions.
9. Errors by plate layout, vehicle type and environment.
10. Operator workload, only where it is actually measured.

**Alternative:** hazard-aware parking may be more original, but it needs a reliable pipeline, a fixed camera
and ground truth. It stays future work.

**Safe sentence today:** "A review-first Indian ANPR system, with an ongoing study of when a reading is
reliable enough to accept automatically." The search behind this part was quick and used summaries. No
systematic literature or patent search has been done.

**Sources:** 
[Selective Conformal Risk Control](https://arxiv.org/pdf/2512.12844) ·
[Probabilistic deep learning for plate recognition](https://arxiv.org/html/2302.01427) ·
[Indian ALPR with format-constrained decoding](https://github.com/OMKAR580/Multi-Class-Vehicle-Localization-and-Automatic-License-Plate-Recognition-ALPR-/pull/20) ·
[Indian commercial truck plates](https://arxiv.org/pdf/2211.13194) ·
[Indian plate dataset in the wild](https://arxiv.org/pdf/2111.06054) ·
[Parking occupancy patent](https://patents.google.com/patent/US9852631B2/en) ·
[Pothole detection patent](https://patents.google.com/patent/US9626763B1/en)

# Part C. Rebuild plan

Revised 30 December 2026 after Codex's independent review, against commit `7dfc0e8`.
**Status: final documentation revision. The owner approved it and H0 is committed
(`88e5b7f`). H1, the earlier parking correction, is committed
(`84a7c46`). No agent task has started.**

| Document | Use |
| --- | --- |
| This file | Direction, scope, architecture, stack, schedule, risks |
| 01_WORK_SPLIT.md (Part D) | Ownership, contracts, task cards, order, worktrees |
| 02_ML_PLAN.md (Part E) | Protocol, data, experiments, statistics, claims |
| 03_PROJECT_REPORT.md (Part F) | Academic report, results pending |
| 04_BASELINE_FINDINGS.md (Part G) | F1–F19 with evidence, and differences from the Codex review |
| 05_EXECUTION_TRACKER.md (Part H) | Status of every task |
| 06_AGENT_HANDOFF.md (Part I) | Handoff template and first prompts |
| This file | All of the above in one file |

If two documents disagree, the numbered document for that topic wins and the other is corrected.

## 1. Problem and research question

> Indian number plates are often two-line, dirty, poorly lit or seen at an angle, so automatic readers
> make mistakes, and an operator cannot tell which readings to trust. RoadSense reads plates and
> accepts one automatically only under a policy whose error has been measured. Every other reading
> goes to a person with the evidence needed to decide.

**Title:** RoadSense India — Selective Indian Number Plate Recognition
with Human-in-the-Loop Verification.

**Research question:** How much manual plate verification can be reduced while maintaining a
statistically measured upper bound on incorrect automatic acceptance across different vehicle types,
lighting conditions and plate layouts?

### The supervisor's six requirements

| # | Requirement | Deliverable | Evaluation evidence | Tasks | Now |
| --- | --- | --- | --- | --- | --- |
| 1 | Detect the plate region | YOLOv8n plate detector | Precision, recall, mAP; missed plates and false detections | A8a, A9 | Validation result exists |
| 2 | Segment and recognise characters | OCR reader; two-line row segmentation (R4) | Exact match and CER, by line layout | A5, A6 | OCR works; segmentation planned |
| 3 | Validate supported Indian formats | Format and state-code check | Format result against labels; as-read and cleaned text compared (R6) | A8a, A6 | Implemented |
| 4 | Evaluate several images and report accuracy | Evaluation report | Validation table, then one independent run with counts | A6, A9 | Validation only; independent result pending |
| 5 | Investigate blur and skewed angles | Failure analysis; perspective correction (R5) | Results by blur and angle, with examples | A6, A9 | Planned |
| 6 | Discuss parking and toll use | Report section 11 | Written discussion, including the cost of a wrong reading | A10 | Planned |

## 2. Product hierarchy

| Level | Module | Decision |
| --- | --- | --- |
| **Primary** | Indian ANPR with selective acceptance and human verification | Main deliverable |
| **Secondary** | Recorded dashcam road inspection: tracked suggestions, evidence, review, report | Repair |
| **Research preview** | Fixed-camera parking occupancy and hazard-aware capacity | Fix provenance; no new features |
| **Deferred** | Live inference, barrier control, toll charging, owner lookup, shared or public hosting | Not built |

**Still in the current code, planned for removal in C8:** the simulated vehicle registration record
(`RegistrationCard.tsx`) and the live-camera tab (`Sidebar.tsx`). Neither has been removed yet.

ANPR is the primary academic and research contribution. Road inspection and parking are complementary
operational modules. This is a targeted repair. The monorepo is kept and nothing is rewritten.

## 3. Honest status

| Status | What is in it |
| --- | --- |
| Working and verified | ANPR validation measurements recorded in `docs/anpr/`. The owner also reports the ANPR screen works |
| Implemented, not verified | GPS map import; container file; parking client correction in the working tree |
| Partly operational | Parking layout, stability and occupancy (one job completed); health screen |
| Broken in code | Road processing (F12, then F3, F4, F13, F14, F16); committed parking job screens (F1) |
| Proposed research | Fine-tuned OCR, reliability score, independent bound, condition analysis |
| To be removed | Simulated registration record and live-camera tab, both still present (C8) |
| Future | Items marked deferred above |

## 4. Objectives

| # | Objective | Pass criterion |
| --- | --- | --- |
| O1 | Better plate reading | Beats 37/94 as read on the same validation plates, with a paired comparison |
| O2 | Measured selective acceptance | The upper bound is computed once on independent data and reported, met or missed. 2% is a target, not a promise |
| O3 | Road review end to end | One permitted clip goes from upload to a downloaded report containing the review decisions |
| O4 | Reproducible ML | Every model has a config, data hash, metrics and card |
| O5 | Demonstrable engineering | Green CI, a clean-clone start and a recorded demo |

A missed target is reported as a result. Nothing is tuned after calibration or test data is seen.

## 5. Architecture

```mermaid
flowchart LR
  UI[Next.js dashboard] --> API[FastAPI]
  API --> ANPR[Plate detect, read, format check]
  ANPR --> POL[Acceptance policy, off by default]
  API --> Q[Job runner off the event loop]
  Q --> ROAD[Pothole detect, track, group]
  API --> PARK[Parking preview with evidence identity]
  POL --> REV[Human review]
  ROAD --> REV
  REV --> DB[(SQLite or PostgreSQL)]
  REV -. corrections, with consent .-> DATA[Versioned datasets]
  DATA --> TRAIN[Training and evaluation]
  TRAIN --> REG[Frozen models, hashes, cards]
  REG --> API
```

The target architecture, not the current one: today road jobs run on the event loop. ANPR stores
nothing by default, and that stays true.

## 6. Technology

| Level | Technology | Reason |
| --- | --- | --- |
| **Core, existing** | Python, PyTorch, Ultralytics YOLO, OpenCV, FFmpeg and ffprobe, ByteTrack, RapidOCR, ONNX Runtime, FastAPI, SQLAlchemy, Alembic, Next.js, React, TypeScript, Tailwind CSS, MapLibre, Docker, GitHub Actions | Already in use |
| **Priority additions** | PaddleOCR recognition fine-tuning | Needed for O1; only if A5 passes |
| | Seeded synthetic plates | Two-line and low-light training examples |
| | Selective prediction and its evaluation | The research contribution, O2 |
| | Playwright | F1 and F6 were not caught without a browser test |
| | uv and Ruff, in a separate environment, gradually | Reproducible research environment |
| **Optional** | MLflow, DVC, Label Studio | Only when run records, dataset versions or labels outgrow files and the existing tools |
| | YOLO26 or RF-DETR comparison | Only in A7 |
| **Deferred** | LoRA vision-language model, more PostGIS, distributed infrastructure, live inference, more microservices | No need shown within this project |

Confirm versions and licences on official pages before installing. Known so far: Ultralytics is
AGPL-3.0 or commercial, and the Witvix data is CC BY-NC 4.0, so the project stays academic and
non-commercial. The working `.venv` is never upgraded.

## 7. Schedule: 14 weeks, 4 January to 11 April 2027

| Weeks | Dates | Work | Gate |
| --- | --- | --- | --- |
| 1 | 4–10 Jan | Approval, H0, H1, C2, C0, A1 investigation, A8a | No test can touch real data; the model loader returns; collection kit ready |
| 2–3 | 11–24 Jan | C1, A2, C3, A3, start A4; a manageable amount of collection. Lighter owner load during the examinations | Parking screens work; a rerun keeps review history |
| 4–6 | 25 Jan–14 Feb | C4–C8, full road demonstration, A4, A5, start A6 | O3 passes; OCR go or no-go |
| 7–8 | 15–28 Feb | A6 comparison, A8b freeze, C9 switched off; collection closes | O1 table; freeze record signed |
| 9–10 | 1–14 Mar | H6, then A9 | O2 reported |
| 11–12 | 15–28 Mar | C10, reproducibility, demo recording | O5 passes |
| 13–14 | 29 Mar–11 Apr | A10, academic report, viva, contingency | Every number traces to a file |

**Finish earlier where possible.** The owner wants the project done as soon as possible. A task starts as
soon as its dependencies are merged, whatever week is listed. No dependency, review or approval is skipped
to do so.

**What sets the speed.** C3–C8 are about 18–27 person-days (three L and three M tasks) and mostly run in
order, so a second agent does not shorten them much. The research chain runs beside them. Owner reviews,
labelling and merges are the likely bottleneck, above all during the examinations in weeks 2–3.

**Critical path (product):** H0 → H1 → C2 → C0 → C3 → C4 → C5 → C6 and C7 → C8 → C10. Road work does not
wait for parking.

**Critical path (research):** H0 → H1 → A8a → A4 → A5 → A6 → A8b → H6 → A9 → A10, with H4 and H5 finished by
the end of week 8.

**Can run in parallel:** A1 investigation and A8a with C2; A2 with C1 and C3; A3–A6 with C3–C8; collection
once A8a is ready. A7 stays optional.

## 8. Three levels of finish

| Level | Contents |
| --- | --- |
| **Minimum college submission** | The six supervisor requirements; ANPR upload to export; O1 comparison even if fine-tuning does not help; failure analysis; one independent evaluation at whatever size is usable; C0 and C2 done; report and viva |
| **Strong portfolio submission** | The minimum, plus O3, green CI, browser tests, a clean-clone start, model cards and a demo recording |
| **Optional research paper** | The above, plus own photographs as a second source, the full ablation and a proper literature review |

### Contingency

| Problem | Response |
| --- | --- |
| Fewer images than planned | Use the 550 fallback: 100 development and 450 calibration, conditions exploratory. Below that, report the weaker bound |
| Dataset licence or origin is unclear | Do not use it for evaluation. Record why |
| No second labeller | One person labelling twice is **exploratory only**. It cannot be reported as independent validation, and automatic acceptance stays off. `scripts/car_eval.py:67–70` already refuses two labels from one person |
| No cloud GPU | Fine-tune the small recogniser locally, or keep PP-OCRv4 and report R0, R1, R4 and R6 |
| Disk still full | Heavy data and training off the laptop; one worktree environment at a time |
| Agent usage limits | Finish the current task, update the tracker, stop at a commit boundary. P0 tasks first |
| Road repair overruns | Cut A7, then C10 containers, then C8 polish. Never cut C0, C2, C4 or the calibration data |
| Examinations reduce owner time | Agents continue only on tasks already approved; merges wait |

## 9. Decisions

| ID | Decision | State |
| --- | --- | --- |
| D1 | Title | **Settled:** "Selective Indian Number Plate Recognition with Human-in-the-Loop Verification" |
| D2 | Where evaluation images come from | **Owner to confirm.** The owner said on 30 December that ready Kaggle data will be used. The agreement plans for permitted photographs. Both routes are written in the ML plan, section 3. Recommendation: Kaggle data for training and development now, and permitted photographs for calibration if they can be collected; otherwise calibrate on one untouched Kaggle source and limit the claim to it |
| D3 | How F8 is fixed | **Settled:** assess stability on the exact video being processed; reuse only when every identity matches |
| D4 | Server or own computer | **Settled for this plan:** localhost only, frontend and backend. The owner is interested in a server later. That is possible but needs a new decision, because authentication, encryption, limits and plate-data privacy must be settled first |
| D5 | Unmatched road detections | **Settled:** deduplicated low-support candidates for review, never counted as confirmed |
| D6 | Calibration size | **Owner to confirm before collection ends:** 500–600 planned, 700 optional stretch |
| D7 | Untracked `pothole_yolov8s_rdd2022_india_v2.yaml` | **Owner to confirm:** in neither H0 nor H1. Keep it untracked until A7 is decided |

**Always true:** automatic acceptance is off by default. It needs independent evidence and the owner's
approval. The product never invents vehicle-owner information, GPS, occupancy, damage severity, accuracy
or registry verification.

## 10. Definition of done

1. One branch and one pull request, reviewed by the other agent and merged by the owner.
2. Regression tests exist and CI is green. Until A1 merges, there are no new failures against the base commit.
3. No private image, plate text, weight, database or `.env` value is committed.
4. Numbers name the file and command that produced them.
5. Unverified behaviour is called unverified.
6. The tracker and handoff note are updated.

## 11. Risks

| Risk | Effect | Response |
| --- | --- | --- |
| F12 is not the only cause of the road failure | Road still fails after C0 | One owner-run clip straight after C0, before C3 grows |
| Kaggle images overlap with training or Witvix data | A falsely good result | Duplicate check in A4; publisher labels checked again in H5 |
| Too few accepted readings on cars | A weaker bound | Report the achieved bound; do not change the threshold |
| One wrong acceptance | 2% missed at the planned size | Stated in advance; D2 |
| Speed leads to unreviewed merges | Hidden defects | Small pull requests; the other agent reviews; the owner merges |
| Both agents edit one file | Lost work | One owner per file, contracts, dependency requests |
| New worktree lacks files | Confusing failures | Provisioning steps in the work split |
| Low disk space (about 13 GB on 28 December) | Builds and training fail | H2 before a second environment |
| Plate photos are personal data | Harm and legal risk | Consent for own photographs; local storage; no plate text or images in Git. This applies to downloaded images too |
| A rerun or deletion destroys review history | Human decisions lost | Versioned attempts in C3; reruns of reviewed sessions refused until then |
| New columns missing in the existing database | API errors after an update | Migration steps in the work split, after a backup |
| Tests touch real data before C2 | Records changed | No API test on the owner's machine until C2 is merged |

# Part D. Work split and task cards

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
8. Update 05_EXECUTION_TRACKER.md (Part H) and use the template in
   06_AGENT_HANDOFF.md (Part I). Claude Code owns both files; Codex puts its update in the
   handoff note.
9. Stop and ask the owner when a task needs an irreversible step or another owner's file.

# Part E. ML plan

Revised 30 December 2026. No training or evaluation has been run for this revision.

## 1. Where we start

| Model | Current result | Note |
| --- | --- | --- |
| Plate detector, YOLOv8n | Validation P 0.998, R 0.947, mAP50 0.992 | Keep |
| OCR, PP-OCRv4 pretrained | 37/94 exact as read, CER 24.1%; 58/94 after cleanup | Cleanup was designed on these plates |
| OCR, EasyOCR adapted here | 3/94 to 22/94 | Earlier fine-tuning result |
| Opt-in gate `rapidocr_gated_v1` | 33/94 accepted, 0 wrong, upper bound 8.7% | Threshold chosen on the same data |
| Pothole, YOLOv8n | P 35.5%, R 31.5%, mAP50 29.3% (held-out, used once) | Weak |
| Pothole, YOLOv8s v2 | Stopped at 8 of 40 epochs, no weights | Not a result |

These are development results. Independent performance is **PENDING**.

## 2. Evaluation protocol (task A8a, before collection)

**Primary unit:** one ground-truth plate. **Primary metric:** wrong accepted readings divided by all
accepted readings. Both evaluators must follow this table.

| Case | Rule |
| --- | --- |
| Exact match | Normalised as-read text equals the adjudicated label. Cleaned text is scored separately |
| Match to a plate | By box overlap only, never by text |
| Wrong acceptance | Accepted text differs from the matched label, matches no labelled plate, or is on a plate labelled unreadable |
| Duplicate detections of one plate | One unit. It is wrong if any accepted duplicate is wrong. Duplicates are also counted separately |
| Several plates in one image | Each labelled plate is a unit. Calibration uses one target plate per image |
| Image-level success | Secondary metric, reported separately |
| Missed plate | Labelled plate with no match; counts against coverage, not as a wrong acceptance |
| False detection | Reported separately; if accepted, it is also a wrong acceptance |
| Unavailable inference | Not accepted, counted and reported. A run is void only if the model failed to load before the first image |
| Negative image | No readable plate. Any acceptance is wrong |

**Report these separately:** photographs; ground-truth plates; accepted readings (`n`); wrong accepted
readings (`k`); acceptance coverage (accepted plates ÷ ground-truth plates); wrong-acceptance rate
(`k ÷ n`).

**Independence.** The bound assumes independent readings. Readings from one image, one vehicle or one
capture session are not independent. The rules, fixed in advance:

- One calibration photograph per vehicle, with one designated target plate.
- Record the capture session, and spread calibration over many sessions.
- Count every accepted reading in the main result, including extra ones.
- If any image or session gives more than one accepted reading, also compute the bound per image and per
  session, where a group is wrong if any of its accepted readings is wrong. Report all of them and base the
  conclusion on the weakest.

**Manifest fields to add:** `vehicle_id`, `session_id`, `set`, `readable` (yes, no, no plate), plate box,
and vehicle types `car`, `suv`, `commercial`, `motorcycle`, `other`. IDs are random codes, not plate text. Also record `source`, `licence` and the
image hash.

## 3. Data

### Planned sizes

| Set | Used for | Planned | Fallback |
| --- | --- | --- | --- |
| `train` | Gradient updates: synthetic plates, Witvix training split, other licensed data | As needed | As needed |
| `dev` | Choosing models, score and threshold: Witvix validation (94 plates) plus new images | 100 | 100 |
| `cal` | The frozen policy, once | 500–600 | 450 |
| `shift` | Challenging conditions, once, no overlap | 150–250 | None; conditions exploratory |
| `witvix-test` | One final comparison after H6 | 70 images, 87 plates | Same |
| **New images in total** | | **750–950** | **550** |

**Optional stretch:** 700 for `cal`, which makes 950–1,050 in total. These are targets. **No quantity is
guaranteed**, and the owner is not assumed to be able to collect any of them.

### Two routes for the new images (decision D2)

| | Route A: permitted photographs | Route B: ready Kaggle data |
| --- | --- | --- |
| Status | Planned in the agreement | Preferred by the owner on 30 December |
| Independence | Strong: nobody has trained on them | Weaker: images may repeat across datasets |
| Vehicle and session IDs | Known | Vehicle by plate number; session usually unknown |
| Labels | Two different people | Publisher labels, checked by two different people |
| What a result describes | The places and conditions photographed | That dataset only |
| Effort | High | Low |

**Recommended:** use Kaggle data for `train` and `dev` now. Use photographs for `cal` and `shift` if they can
be collected at a manageable pace. If not, use one untouched Kaggle source for `cal` and limit the claim to
it. Do not mix the two routes inside `cal`.

### Kaggle sources checked on 30 December 2026

Licences are as shown in search results. **Confirm the licence and real file counts on each page when
downloading;** they could not be read without signing in.

| Dataset | What its page says | Use here |
| --- | --- | --- |
| [Data Cluster Labs, Indian Number Plates](https://www.kaggle.com/datasets/dataclusterlabs/indian-number-plates-dataset) | CC0. Boxes with a plate-text attribute. Images owned by the publisher. The full set is sold, so the free part may be small | First choice for `dev`, or for `cal` under route B, but not both from the same images |
| [Indian License Plate Images (umar1103)](https://www.kaggle.com/datasets/umar1103/final-licence) | CC BY 4.0. About 30,000 images named by plate number; real, synthetic and outside images mixed | `train` only |
| [Indian Number Plate Annotation](https://www.kaggle.com/datasets/sunrajbishnolia/license-plate-detection) | 15,338 images with boxes; no plate text mentioned | Detector work only |
| [Indian vehicle dataset (saisirishan)](https://www.kaggle.com/datasets/saisirishan/indian-vehicle-dataset) | CC BY-NC-ND 4.0; collected from the OLX website | Not used |
| [Indian License Plates (thamizhsterio)](https://www.kaggle.com/datasets/thamizhsterio/indian-license-plates) | Licence unknown | Not used |

### Collection kit (part of A8a, needed before collection)

- **Sheet:** image file, random vehicle ID, random session ID, set, permission, both labeller IDs and labels,
  settled label, readable or not, blur, angle, lighting, plate layout, vehicle type.
- **Consent:** what is photographed, why, where it is stored, who sees it, how to withdraw. Cloud upload only
  if the note covers it.
- **Labelling:** two different people, from the image alone, without seeing model output or each other's
  answer. Write what is visible. Mark unreadable plates instead of guessing.

### Rules

1. Fix the `cal` size, the stop date and this protocol before looking at any calibration result. Collection
   stops at the fixed size or date, whichever comes first, and never because of a result.
2. Group by vehicle and session. Neither appears in two sets.
3. Remove exact and near-identical images within and between sources, including Witvix.
4. A source used for `cal` or `shift` is never used for training.
5. **One person labelling twice is exploratory.** It cannot be reported as independent validation.
   `scripts/car_eval.py` requires two different labeller identities, and that check stays.
6. Save the page address, licence, version and date of every download.
7. Plate images are personal data whatever the licence. Keep them local and out of Git, and mask plates in
   the report.

**Coverage to aim for:** cars, commercial vehicles, motorcycles where feasible; day, night, glare; blur;
oblique angles; one-line and two-line plates; partly hidden and unreadable plates; scenes with no plate or
several vehicles.

## 4. What the numbers allow

Recalculated on 30 December 2026 with the same one-sided 95% Clopper–Pearson method as
`scripts/measure_anpr_acceptance.py:33–51`.

| Upper bound wanted | Accepted readings, 0 wrong | Accepted readings, 1 wrong |
| --- | --- | --- |
| Below 5% | 59 | 93 |
| Below 2% | 149 | 236 |
| Below 1% | 299 | Not planned |

Chance of reaching 149 accepted readings, assuming independent decisions at a fixed acceptance rate:

| Calibration plates | 25% accepted | 30% | 35% | 40% |
| --- | --- | --- | --- | --- |
| 450 | under 1% | 8% | **81%** | over 99% |
| 500 | 1% | 56% | 99% | over 99% |
| 550 | 14% | 94% | over 99% | over 99% |
| 600 | 55% | over 99% | over 99% | over 99% |
| 700 (stretch) | 99% | over 99% | over 99% | over 99% |

- 450 plates at 35% give 157.5 accepted on average. Codex's 81% is confirmed.
- The 35% rate comes from Witvix trucks. **The rate on passenger cars and on any new data is unknown.**
- One error with 175–210 accepted readings gives a bound of about 2.7% to 2.2%, so the 2% target would
  be missed. An 80% chance of 236 accepted at 35% needs about 704 calibration plates.
- The 700 stretch target at 35% gives about a **77.4%** chance of at least 236 accepted readings. That allows
  one error; it does not guarantee the 2% target.
- A good policy can still miss. If its true wrong rate were 0.5%, the chance of seeing no error in 158
  accepted readings would be about 45%.
- At 35%, the `shift` set gives about 52–87 accepted readings: a bound of 5.6% to 3.4% with no error,
  for the whole set. Subgroups will be smaller and are exploratory.

**No 2% result is promised.** The measured bound is reported whatever it is.

## 5. Plate reading experiments (A5, A6)

Runs are numbered R0–R7 so they are not confused with task IDs.

| Run | Change |
| --- | --- |
| R0 | Existing PP-OCRv4 baseline |
| R1 | Newer compatible pretrained recogniser |
| R2 | Fine-tuned on synthetic plates only |
| R3 | Fine-tuned on synthetic plus permitted real crops |
| R4 | Two-line plates split into rows, then read |
| R5 | Perspective correction, only where plate corners are estimated reliably |
| R6 | As-read compared with cleaned text, for each model above |
| R7 | Reliability-score ablation (section 6) |

Compare every run on the same plates with a paired test (McNemar for exact match). Report exact match,
CER, one-line and two-line, low light, blur, angle, latency and model size. Export the winner to ONNX
and pin its hash. If A5 shows the export does not work, keep PP-OCRv4 and report why.

**Synthetic generator:** state codes, RTO numbers and series in one and two lines, with perspective,
blur, low light, glare, dirt, emblem and bolts. Seeded. Never reported as real accuracy.

## 6. Selective acceptance (A8b, A9)

**Signals:** OCR score, format validity, known state code, whether cleanup was needed, image quality,
agreement between two OCR readers.

**Methods compared:** score only; format only; current `rapidocr_gated_v1`; quality only; reader
agreement only; one simple combined model. Remove one signal at a time for the ablation.

**Protocol**
1. Fit the score and choose one threshold on `dev`.
2. Freeze weights, code, preprocessing, score, threshold and this protocol. Record hashes. Owner signs off.
3. After H6, run once on `cal`. Count `n` and `k`.
4. Report the one-sided 95% upper bound, met or missed.
5. Run once on `shift` and once on `witvix-test`. Label small subgroups exploratory.

**Automatic acceptance stays off** until these results exist and the owner approves it.

Choosing or changing anything after step 3 makes the bound invalid. A new attempt needs new data.

**Also report:** risk against coverage, errors by layout, vehicle type and condition, and operator
workload only if it is actually timed. Otherwise coverage is described as readings that would not need
review, not as time saved.

## 7. Pothole detector (A7, optional)

Starts only after the road workflow works and C4's counts show whether recall or tracking loses
candidates. Compare the YOLOv8n baseline with at most one newer detector on the validation split. The
India test split was already used once, so any second use is labelled **reused test**.

## 8. What may be claimed

Use this wording: **"independently measured upper confidence bound on the wrong-acceptance rate"**,
always with the data and conditions it covers.

A Clopper–Pearson bound on a frozen policy is not conformal risk control and guarantees nothing under
different conditions. Do not claim: world's first, a new algorithm, patent-level novelty, guaranteed
accuracy, zero error, production or commercial readiness, or any result not measured.

State what is pretrained, fine-tuned, engineered and researched.

## 9. Experiment records

For every run: config, seed, data manifest hash, code commit, environment lock, hardware, duration,
metrics, weight hash and a one-page model card. Files in a run folder are enough. MLflow and DVC are
added only if the number of runs or dataset versions makes files hard to manage.

Read before writing the paper: [selective conformal risk control](https://arxiv.org/pdf/2512.12844),
[uncertainty in plate recognition](https://arxiv.org/html/2302.01427),
[VLM plate reading with human review](https://arxiv.org/abs/2602.07051). They have not been read in full,
and no systematic literature or patent search has been done.

# Part F. Project report

**Title:** RoadSense India — Selective Indian Number Plate Recognition
with Human-in-the-Loop Verification

**Status: working draft, revised 30 December 2026.** Items marked **PENDING** have no result yet.
Replace them only with measured values.

## Abstract

RoadSense India is a local, review-first inspection tool. Its main part reads Indian vehicle number
plates and studies how much manual checking can be avoided while the rate of wrong automatic
acceptance is measured on independent data. A second part flags possible potholes in recorded dashcam
video for human review. Fixed-camera parking is a research preview. A plate detector trained in the
project reaches mAP50 0.992 on validation. Pretrained OCR reads 37 of 94 validation plates exactly, and
58 after a cleanup rule designed on those same plates. Fine-tuned OCR, the reliability score and the
independent upper bound are **PENDING**.

## 1. Introduction

Parking gates and campus entries often record vehicles by hand. Automatic reading helps only if
the operator knows which readings to trust. Indian plates add two-line layouts, emblems, dirt
and poor lighting.

## 2. Problem statement

The supervisor's problem has six parts: detect the plate region; segment and recognise characters;
validate supported Indian formats; evaluate several images and report accuracy; investigate blur and
skewed angles; discuss parking and toll use. The research extends this without replacing it: accept a
reading automatically only under a policy whose error has been measured, and send the rest to a person.

**Research question.** How much manual plate verification can be reduced while maintaining a
statistically measured upper bound on incorrect automatic acceptance across different vehicle types,
lighting conditions and plate layouts?

## 3. Objectives

See the plan (Part C). Section 1 of the plan maps the six requirements to deliverables
and evidence.

## 4. Related work

Detection followed by OCR is the standard plate pipeline. Format-constrained decoding for Indian
plates appears in open-source projects. Selective prediction and conformal risk control give
ways to abstain with a controlled error rate; this project does not claim to implement conformal risk control. LoRA-tuned vision-language models have been
applied to plate reading. A quick search found no
study that measures automatic acceptance in this way for Indian plates. That is not a literature review.
A proper review is **PENDING**.

## 5. System design

Next.js dashboard, FastAPI service, local models with pinned hashes, SQLite or PostgreSQL for
review records. Plate uploads and text are not stored by the server.

Pipeline: bounded image decode → plate detector → crop → OCR → normalisation → candidate cleanup
→ format and state-code check → accept or review → annotated image and JSON export.

Road pipeline (under repair; not verified end to end): upload → sampled frames → pothole detector → tracking → event
grouping → human review → report.

## 6. Data

Witvix Indian truck plate sample, CC BY-NC 4.0: 470 images, 589 plates; 329 train, 71
validation, 70 reserved test images. Mostly commercial trucks, publisher labels.
RDD2022 India derivative for potholes: 5,394 train, 1,156 validation, 1,156 test images.
New images for development, calibration and challenging conditions, with labels from two different people,
grouped by vehicle and session, and synthetic plates: **PENDING**. The source is decision D2 in the plan.

## 7. Method

**Detector.** Single-class YOLOv8n, trained here for 50 epochs on Apple MPS.

**Reading.** RapidOCR with PP-OCRv4, pretrained. An EasyOCR recogniser was fine-tuned here as an earlier
comparison. Planned runs cover a newer pretrained model, synthetic-only and mixed fine-tuning, two-line
row segmentation and perspective correction: **PENDING**.

**Acceptance.** Compare OCR score, format check, image quality and reader agreement, alone and together.
Choose one score and threshold on development data, then freeze them: **PENDING**.

**Evaluation.** The unit is one ground-truth plate. The main measure is wrong accepted readings divided
by all accepted readings, with a one-sided 95% Clopper–Pearson upper bound, on independent images
used once. See the ML plan (Part E).

**What is whose.** Pretrained: PP-OCRv4. Fine-tuned here: plate detector, EasyOCR recogniser, pothole
detector. Libraries: YOLO, ByteTrack, MapLibre. Research: the acceptance study.

## 8. Results so far

| Measurement (validation) | Result |
| --- | --- |
| Plate detector precision, recall, mAP50, mAP50-95 | 0.998, 0.947, 0.992, 0.847 |
| EasyOCR pretrained, then fine-tuned | 3/94, then 22/94 exact |
| PP-OCRv4 as read | 37/94 exact, CER 24.07% |
| PP-OCRv4 with cleanup | 58/94 exact, CER 18.38%, 21 fixed, 0 broken |
| Opt-in acceptance gate | 33/94 accepted, 0 wrong, upper bound about 8.7% |
| Median warm service time, M4 | about 0.61 s per image |

| Measurement (pothole, one held-out run) | Result |
| --- | --- |
| Precision, recall, mAP50, mAP50-95 | 35.54%, 31.45%, 29.26%, 10.84% |

Sources: [ANPR report](../anpr/final_report.md), [OCR adaptation](../anpr/ocr_adaptation_results.md),
[frozen pothole baseline](../frozen_baseline_results.md).

All of the above are development results, except the pothole run.

| Planned result | Status |
| --- | --- |
| O1 comparison, as read and cleaned | **PENDING** |
| Reliability-score ablation | **PENDING** |
| Accepted readings, wrong accepted readings, coverage, upper bound | **PENDING** |
| Challenging-condition results | **PENDING** |
| Held-out Witvix run | **PENDING** |
| Blur and angle failure analysis | **PENDING** |
| Road workflow, one clip end to end | **PENDING** |
| Operator workload, if timed | **PENDING** |

## 9. Discussion

The largest reading failure was correct plates with extra characters (28 of 57). Low light
remains difficult (12 of 29 after cleanup). Pothole recall is too low to rely on without review.
Findings from the rebuild: **PENDING**.

## 10. Limitations

Truck-heavy data; publisher labels; rules designed on validation data; no independent car
evaluation yet; pothole model trained on one camera source; no field study; no authentication
beyond an optional ANPR key; 19 known defects found by code review, listed in
the findings (Part G). Results will describe the images evaluated,
not all Indian vehicles. The current code still shows a simulated registration record and a live-camera
tab; both are planned for removal.

## 11. Parking and toll applications

Discussion only: **PENDING**. It covers entry logging with a person checking uncertain readings, what a
wrong reading would cost at a gate or toll, and why this project controls no barrier and charges nobody.

## 12. Ethics and privacy

Plate numbers are personal data under India's DPDP Act 2023. Photos are taken with permission,
stored locally and never committed. No owner lookup exists, and the simulated record still in
the code will be removed. The application is for one computer only; authentication must be reconsidered before
any shared use. Every uncertain output goes to a
person. The system controls no barrier and charges nobody.

## 13. Conclusion and future work

**PENDING.** Candidates: plate rectification, multi-frame voting, hazard-aware parking capacity.

## 14. My contribution

Fill in truthfully before submission. Separate: what I did myself; what teammates did; what AI
coding assistants (Claude Code, Codex) wrote and how I reviewed it; what is pretrained or a
library. Follow the college's rule on AI assistance.

## References

1. [Witvix Indian truck plate dataset](https://github.com/witvix/indian-truck-license-plates)
2. RDD2022, Arya et al., DOI 10.6084/m9.figshare.21431547.v1
3. [Selective conformal risk control](https://arxiv.org/pdf/2512.12844)
4. [Probabilistic deep learning for plate recognition](https://arxiv.org/html/2302.01427)
5. [Neural Sentinel](https://arxiv.org/abs/2602.07051)
6. [Indian commercial truck plate recognition](https://arxiv.org/pdf/2211.13194)

# Part G. Findings F1–F19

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

# Part H. Execution tracker

Created 30 December 2026. **Agent tasks are NOT STARTED unless marked otherwise.** H0 and H1 are committed locally. Branches not named in a row may not exist yet.

Status values: NOT STARTED, IN PROGRESS, IN REVIEW, COMMITTED LOCAL (committed, not pushed or merged),
MERGED, BLOCKED, DROPPED. A task is COMMITTED LOCAL or MERGED only with
a commit SHA and evidence. Task details are in 01_WORK_SPLIT.md (Part D).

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

# Part I. Agent handoff

Created 30 December 2026. **The prompts below are for future use. Do not run them until the
owner has approved this revision and H0 and H1 are committed.**

## Handoff template (both agents, in every pull request)

```text
Task ID and title:
Owner (agent):
Branch and commit SHA:
Findings addressed:
What changed (files and behaviour):
What was deliberately not changed:
How it was verified (commands, where they ran, results):
Not verified:
Evidence (paths or links):
Contracts affected (K1, K2, OpenAPI):
Dependency requests to the other agent:
Decisions needed from the owner:
Temporary ownership returned (if any):
Tracker update (status, SHA, verification, blockers):
```

Rules: write "not verified" where that is true. Do not include plate text, private paths to photographs,
credentials or `.env` values.

## Dependency request

```text
From / to:
File:
Change needed and why:
Blocking task:
Needed by:
```

## Prompt: Codex, task C2

Use after H0 and H1.

```text
You are Codex, software engineering lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/01_WORK_SPLIT.md (ownership, C2 card, bootstrap problem and
worktree steps) and finding F2 in docs/rebuild/04_BASELINE_FINDINGS.md.

Do task C2 only: isolate every test from the real database and storage.

Branch: codex/c2-test-isolation, from a commit that contains both H0 and H1
You may edit: services/api/tests/**, and temporarily the root conftest.py and pytest.ini.
Do not edit: application code, dependencies, CI, other tests. If you need such a change, write a
dependency request and stop.

Requirements:
- Database, MEDIA_ROOT and session storage point to temporary folders before the app is imported.
- The run aborts if any of them resolves inside the repository's outputs/ folder.
- Tests that use async_session_factory directly no longer reach the real database. Check
  video_processor's own reference as well.
- Existing assertions are not weakened.

Verification:
- Do NOT run API tests on the owner's machine. Use GitHub Actions on a pull request to main, or a
  disposable clone or container without the real outputs/ folder.
- Compare with the base commit, because CI may already be failing.
- Show that a stand-in database keeps the same hash and that no -wal or -shm file appears.

Do not clean the real database, touch stashes, or start C0.
Finish with the handoff template, return conftest.py and pytest.ini to Claude Code, and stop.
```

## Prompt: Claude Code, task A1

Use after H0 and H1. Investigation may run alongside C2. Merge after C2.

```text
You are Claude Code, ML research and data lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/01_WORK_SPLIT.md (ownership and A1 card) and question Q5 in
docs/rebuild/04_BASELINE_FINDINGS.md.

Do task A1 only: find out why CI fails and repair it.

Branch: claude/a1-green-ci, from a commit that contains both H0 and H1
You may edit: .github/**, Python requirements files, and tests that Claude Code owns.
Do not edit: root conftest.py or pytest.ini (Codex holds them until C2 is merged),
services/api/tests/**, application code, or the existing .venv.

Steps:
1. Get the failing CI log. If it needs sign-in, ask the owner for it. Do not guess causes.
2. List each failure with its cause: missing dependency, missing local asset, real defect, or unknown.
3. Fix dependencies. Make asset-dependent tests skip with the missing file named.
4. Explain the ByteTrack frame_rate failure before changing anything for it.
5. Send Codex a dependency request for failures in Codex-owned files.

Rules: do not weaken or delete assertions. Do not run API tests on the owner's machine. Do not open
calibration or held-out data.
Finish with a green pull request run, the failure table and the handoff template, then stop.
```

## Prompt: Claude Code, task A8a

Use after H0 and H1. May run alongside C2 and A1.

```text
You are Claude Code, ML research and data lead for RoadSense India.

Read AGENTS.md, then docs/rebuild/02_ML_PLAN.md (sections 2 to 4), the A8a card in
docs/rebuild/01_WORK_SPLIT.md, and findings F18 and F19 in docs/rebuild/04_BASELINE_FINDINGS.md.

Do task A8a only.

Branch: claude/a8a-evaluation-protocol, from a commit that contains both H0 and H1
You may edit: src/anpr/**, scripts/car_eval.py, docs/anpr/**, and ANPR tests that Claude Code owns.
Do not edit: services/api/**, apps/web/**, root conftest.py or pytest.ini.

Deliver in this order:
1. The collection kit: sheet with random vehicle and session IDs, consent requirements, labelling
   instructions. The owner must be able to start from this alone.
2. The written protocol: scoring unit, clustering rule, calibration size, stopping rule.
3. Both evaluators giving the same counts on shared synthetic fixtures.
4. One acceptance rule: under review_only no OCR engine can accept.
5. A draft of contract K2 for Codex.

Rules: keep the check that the two labellers are different people. No score fitting and no threshold
choice. No real plate text in Git. Do not open calibration or held-out data. Do not run API tests on
the owner's machine; the ANPR unit tests run in CI.
Finish with the handoff template, then stop.
```
