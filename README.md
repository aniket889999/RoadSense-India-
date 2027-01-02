# RoadSense India

**Reads number plates, finds potholes and counts parking bays, and sends doubtful results to a person instead of guessing.**

[![CI](https://github.com/aniket889999/RoadSense-India-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aniket889999/RoadSense-India-/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-1d4ed8)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-15803d)
![Next.js 14](https://img.shields.io/badge/Next.js-14-111827)
![YOLOv8](https://img.shields.io/badge/YOLOv8-detection-6d28d9)

![Pothole suggestions circled on a road video, marked for human review](docs/images/road-replay.gif)

RoadSense is an end-to-end computer vision application: trained detection models, a FastAPI
backend, a Next.js web app, human review and tests. It is a final-year B.Tech project that runs on
one computer. Demo footage is stock video and a synthetic number plate.

## What this project shows

| Skill | What was built | Look here |
| --- | --- | --- |
| Machine learning | Trained plate and pothole detectors, OCR pipeline, error rates reported with their limits | [src/anpr](src/anpr), [results](#results) |
| Computer vision on video | Detection, tracking, event grouping, camera-stability check, parking occupancy | [src/parking](src/parking), [src/tracking](src/tracking) |
| Backend | REST and WebSocket API, database migrations, background jobs, optional access key | [services/api](services/api) |
| Frontend | Seven-step parking setup, bay drawing, review queue, map, live camera | [apps/web](apps/web) |
| Reliability | Deadlock, stale-evidence and wrong-count defects found and fixed | [problems found](#problems-found-and-fixed) |
| Testing and CI | 688 tests, type checks, clean-machine CI | [tests](tests), [workflow](.github/workflows/ci.yml) |

[Problem](#the-problem) · [Parking demo](#parking-layout-demo) · [Demo videos](#demo-videos) · [Results](#results) · [Engineering](#problems-found-and-fixed) · [Architecture](#architecture) · [Workflows](#workflows) · [Run it](#run-it-yourself) · [Limits](#limits)

## The problem

A plate reader that gets one character wrong can send a fine to the wrong person. A parking counter
that cannot see a bay, because a bus is in front of it, may call the bay empty. A pothole detector
misses things.

RoadSense is built around that. Every machine result comes with its evidence, and anything uncertain
stays marked for a person. Automatic acceptance of plate readings is off by default.

## Parking layout demo

Draw the bays, have the layout verified, check that the camera has not moved, then count.
Green is full, red is empty, amber means the view is blocked.

![Overhead parking workflow: bays drawn by hand, layout verified, camera checked, bays counted](docs/images/parking-layout.gif)

Overhead drone view: 3 steady seconds of stock footage, cropped to one section of a lot, with 12
bays drawn by hand. The app reported 7 full and 5 empty, which matches the frame when checked by
eye. It is one short clip, not a measured accuracy. Animation sped up; full video:
[overhead view](docs/videos/7-overhead-parking.mp4).

The overhead view uses the [geo-trax](https://huggingface.co/rfonod/geo-trax) vehicle detector
(CC BY 4.0), which is not stored in this repository. To use it, save
`geotrax_hbb_yolov8s_1920_v1.onnx` in `models/` and start the API with
`ROADSENSE_PARKING_VIEW=overhead`.

## Demo videos

| Workflow | What it shows | Video |
| --- | --- | --- |
| Plate recognition | Photo → plate found → text read → format check → export | [Watch](docs/videos/1-plate-recognition.mp4) |
| Road inspection | Video → pothole suggestions → annotated replay → confirm or reject | [Watch](docs/videos/2-road-inspection.mp4) |
| Drive sessions | Rerun, cancel, download the reviewed report, delete | [Watch](docs/videos/3-drive-sessions.mp4) |
| GPS map | Attach a GPS log → events placed on the map → GeoJSON export | [Watch](docs/videos/4-gps-map.mp4) |
| Parking, overhead view | Outline bays → verify layout → check camera is still → count | [Watch](docs/videos/7-overhead-parking.mp4) |
| Parking, ground level | The same steps, with bays hidden by a passing car | [Watch](docs/videos/5-parking.mp4) |
| Live camera | Analyse camera frames locally (simulated camera in the demo) | [Watch](docs/videos/6-live-camera.mp4) |

**[Download all seven videos (.zip)](https://github.com/aniket889999/RoadSense-India-/raw/main/docs/videos/roadsense-workflow-videos.zip)**

Captions were added while recording. The GPS track in the map video is invented and labelled so.

## Screens

| ![A plate read and marked as needing review](docs/images/plate-reading.png) | ![Pothole suggestions with confirm, reject and revisit](docs/images/road-review.png) |
| --- | --- |
| ![Road events placed along a GPS track](docs/images/gps-map.png) | ![Parking bays marked full, empty or blocked](docs/images/parking-count.png) |

## Results

| What was measured | Result |
| --- | --- |
| Plate reading, full pipeline, 94 validation plates | 58 read exactly after cleanup (37 before) |
| Character error rate on the same plates | 18.4% after cleanup (24.1% before) |
| Two-line plates, 63 validation crops, optional row split | 39 read exactly against 33, both after cleanup |
| Pothole suggestions, Grid mode, validation set | Recall 48.0%, precision 43.7% |
| Automated tests | 688 passed on macOS; CI runs the suite on Linux |

Read these with care:

- The plate cleanup rules were designed from failures on these same validation images, so 58 of 94
  is optimistic. The data is mostly trucks. The held-out test has **not** been run.
- The two-line figures use hand-drawn plate boxes, not the detector, and the split is off by default.
- Parking accuracy has **not** been measured.

Details: [final ANPR report](docs/anpr/final_report.md), [cleanup results](docs/anpr/text_cleanup_policy_results.md),
[pothole baseline](docs/frozen_baseline_results.md).

## Problems found and fixed

| What was wrong | Fix |
| --- | --- |
| The model loader locked itself, so road processing could hang for ever | Lock corrected, with a test |
| A passing car hid two parked cars and their bays were reported empty | A hidden bay is now "occluded", never counted as free |
| A stability check on one video could approve counting on a different one | Results are tied to the exact clip, layout and camera |
| Parking code worked on one laptop only, because an installed library had been edited by hand | Code uses the published library; CI catches it |
| Two database tests were migrating the application's own database | Tests use temporary databases and refuse any other |

## Architecture

```mermaid
flowchart LR
    browser["Web app · Next.js"]
    subgraph api["API · FastAPI, localhost only"]
        anpr["Plate pipeline<br/>YOLOv8 + RapidOCR"]
        road["Road pipeline<br/>YOLOv8 + ByteTrack + FFmpeg"]
        park["Parking pipeline<br/>stability gate + occupancy"]
        geo["GPS placement"]
    end
    db[("SQLite<br/>sessions, events, reviews, layouts")]
    files[("Local files<br/>videos, evidence")]
    person(("Reviewer"))

    browser --> anpr
    browser --> road
    browser --> park
    browser --> geo
    road --> db
    park --> db
    geo --> db
    road --> files
    anpr -->|"reading + reasons"| person
    road -->|"suggestions + crops"| person
    park -->|"bay states"| person
```

Plate photos and readings are not stored by the server; exports are saved only when you download them.

## Workflows

### Plate recognition

```mermaid
flowchart LR
    a["Vehicle photo"] --> b["Find plate"] --> c["Read text<br/>raw kept"] --> d["Clean and check<br/>format, state code"] --> e{"Opt-in policy<br/>enabled and passed?"}
    e -->|No, the default| f["Needs review"]
    e -->|Yes| g["Accepted"]
```

### Road inspection

```mermaid
flowchart LR
    a["Video"] --> b["Detect on frames"] --> c["Track and group<br/>into events"] --> d["Annotated replay<br/>and crops"] --> e{"Person"}
    e --> f["Confirm"]
    e --> g["Reject"]
    e --> h["Revisit"]
```

### Parking

```mermaid
flowchart LR
    a["Reference frame"] --> b["Draw bays"] --> c["A person verifies<br/>the layout"] --> d{"Camera still<br/>on this clip?"}
    d -->|No| x["Blocked"]
    d -->|Yes| e["Count bays"] --> f["Full · Empty · Occluded · Unknown"] --> g["Estimate; empty bays need<br/>a pavement inspection"]
```

Step-by-step notes and what each test used: [docs/WORKFLOWS.md](docs/WORKFLOWS.md).

## Tech stack

| Area | Used |
| --- | --- |
| Machine learning | PyTorch, Ultralytics YOLOv8, RapidOCR (PP-OCRv4) on ONNX Runtime, EasyOCR for comparison |
| Video | OpenCV, FFmpeg, ByteTrack |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, SQLite |
| Frontend | Next.js 14, React, TypeScript, Tailwind CSS, MapLibre |
| Quality | pytest, TypeScript checks, GitHub Actions |

Trained here: the plate detector and the pothole detector. Used pretrained: the text reader and the
vehicle detector. A locally adapted EasyOCR reader is kept for comparison. A PaddleOCR fine-tuning run is prepared but has not been run.

## Run it yourself

Model weights and datasets are **not in Git**. Without them the screens load, but detection does not
run. A fresh clone with new model files has not been tested.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-anpr.txt -r requirements.txt -r services/api/requirements.txt
uvicorn services.api.app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd apps/web
npm install
npm run dev
```

Open <http://localhost:3000>. FFmpeg must be installed. Set `ROADSENSE_API_KEY` to require an access
key. Tests:

```bash
python -m pytest -q -o asyncio_mode=auto tests/ services/api/tests/
```

## Project structure

```text
apps/web/        web app
services/api/    API, database, migrations
src/             anpr, parking, tracking, media and ml logic
configs/         pinned inference, training and parking settings
scripts/         training, evaluation and preparation tools
tests/           tests
docs/            reports, protocols, workflows, demo media
```

## Documentation

[Workflows](docs/WORKFLOWS.md) · [ANPR final report](docs/anpr/final_report.md) ·
[Model card](docs/anpr/model_card.md) · [Data card](docs/anpr/data_card.md) ·
[Privacy and retention](docs/anpr/privacy_and_retention.md) ·
[Evaluation protocol](docs/anpr/evaluation_protocol.md) · [Rebuild plan](docs/rebuild/00_REBUILD_PLAN.md) ·
[Project history](docs/PROJECT_HISTORY.md)

## Limits

- **Potholes are missed.** More than half of labelled potholes in the validation set are not found.
- **Parking needs a fixed, ground-level camera.** On an overhead view the vehicle detector found
  4 of roughly 500 cars.
- **Counts are estimates from recorded clips,** never live availability.
- **No vehicle owner lookup, fines or barrier control.**
- **Localhost only.** The optional access key is one shared secret, not user accounts.
- **The map needs the internet** for OpenStreetMap tiles; video and data stay on the computer.

## Author

[Aniket Panchal](https://github.com/aniket889999), B.Tech CSE, MIT Art, Design and Technology
University, Pune. Built with AI coding assistants (Claude Code and Codex).
