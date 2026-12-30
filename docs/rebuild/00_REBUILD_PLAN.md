# RoadSense India: rebuild plan

Revised 30 December 2026 after Codex's independent review, against commit `7dfc0e8`.
**Status: final documentation revision. The owner agreed to the plan in principle on 30 December 2026. H0
and H1 wait for explicit approval of this revision. No implementation has started.**

| Document | Use |
| --- | --- |
| This file | Direction, scope, architecture, stack, schedule, risks |
| [01_WORK_SPLIT.md](01_WORK_SPLIT.md) | Ownership, contracts, task cards, order, worktrees |
| [02_ML_PLAN.md](02_ML_PLAN.md) | Protocol, data, experiments, statistics, claims |
| [03_PROJECT_REPORT.md](03_PROJECT_REPORT.md) | Academic report, results pending |
| [04_BASELINE_FINDINGS.md](04_BASELINE_FINDINGS.md) | F1–F19 with evidence, and differences from the Codex review |
| [05_EXECUTION_TRACKER.md](05_EXECUTION_TRACKER.md) | Status of every task |
| [06_AGENT_HANDOFF.md](06_AGENT_HANDOFF.md) | Handoff template and first prompts |
| [FULL_REPORT.md](FULL_REPORT.md) | All of the above in one file |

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
