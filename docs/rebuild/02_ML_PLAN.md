# ML plan

Project: **RoadSense India — Selective Indian Number Plate Recognition with Human-in-the-Loop Verification**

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
