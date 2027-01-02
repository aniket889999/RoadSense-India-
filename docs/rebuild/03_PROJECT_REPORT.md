# RoadSense India: project report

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

See [the plan](00_REBUILD_PLAN.md#4-objectives). Section 1 of the plan maps the six requirements to deliverables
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
used once. See [the ML plan](02_ML_PLAN.md#2-evaluation-protocol-task-a8a-before-collection).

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
[the findings](04_BASELINE_FINDINGS.md). Results will describe the images evaluated,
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
