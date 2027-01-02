# ANPR evaluation protocol (A8a)

Version 1.0, written before any calibration data exists. Both evaluators
(`src/anpr/evaluation.py`, `scripts/car_eval.py`) count through `src/anpr/scoring.py`.

## 1. Unit and measures

**Unit:** one ground-truth plate. An accepted false detection is a unit of its own.
**Primary measure:** wrong accepted units (`k`) divided by all accepted units (`n`).

| Case | Rule |
| --- | --- |
| Exact match | Normalised as-read text equals the adjudicated label. Cleaned text is scored separately |
| Matching | By box overlap only (IoU 0.5 or more), never by text |
| Wrong acceptance | Accepted as-read text differs from the label, matches no labelled plate, or is on an unreadable plate |
| Duplicate detections | One unit. Wrong if any accepted duplicate is wrong. Also counted separately |
| Several plates | Each labelled plate is a unit |
| Missed plate | Counts against coverage, not as a wrong acceptance |
| False detection | Counted separately; if accepted, it is a wrong acceptance |
| Unavailable inference | Not accepted, counted and reported. A run is void only if no model loaded before the first image |
| No plate in image | Any acceptance is wrong |
| Image-level success | Secondary: the target plate is read exactly |

Always report photographs, ground-truth plates, `n`, `k`, coverage (accepted labelled plates over
labelled plates) and `k / n`.

## 2. Independence

The bound assumes independent readings.

- One calibration photograph per vehicle, one target plate per photograph.
- Sessions are recorded and calibration is spread over many of them.
- Every accepted unit counts in the main result.
- The bound is also computed with each image, and each session, as one unit that is wrong if any
  accepted reading in it is wrong. All are reported; the conclusion uses the weakest (highest)
  bound. With few sessions the per-session bound will be much weaker.

## 3. Fixed before calibration

| Item | Value |
| --- | --- |
| Bound | One-sided 95% Clopper-Pearson |
| Calibration size | 500 photographs (**owner to confirm, decision D6**; 700 is the stretch) |
| Stop rule | Stop at the size above or on 28 February 2027, whichever comes first. Never stop or continue because of a result |
| Runs | One per set, after approval (H6), with weights, code commit, preprocessing, score, threshold and this file frozen |
| Change after the run | Invalidates the bound. A new attempt needs new data |

The size and date may be changed only before any model has been run on a calibration image.

## 4. Sets

`dev` may be run repeatedly. `cal` and `shift` are run once and require
`--frozen-pipeline-confirmed`. A vehicle or session never appears in two sets.
`car_eval.py validate` enforces this within one sheet; checks for near-identical images and
overlap with training data come with the dataset builder (A4).

## 5. Acceptance

`review_only` is the default for every OCR engine: nothing is accepted automatically. The opt-in
`rapidocr_gated_v1` policy is **not independently evaluated** and stays off.

## 6. What may be claimed

"An independently measured upper confidence bound on the wrong-acceptance rate", with the data
and conditions it covers. Single-labeller data is exploratory. No zero-error or general
accuracy claim.
