# Collection kit: photographs, consent and labelling

Use this to start collecting (owner tasks H3, H4, H5). Rules for scoring are in
[evaluation_protocol.md](evaluation_protocol.md).

## 1. Before the first photograph

1. Arrange a second labeller. One person labelling twice is exploratory only.
2. Make a Git-ignored folder. Plate images and the sheet are never committed or shared.
3. Create the sheet and a stock of random IDs:

```bash
.venv/bin/python scripts/car_eval.py template --output data/raw/car_eval_v1/manifest.csv
```

```bash
.venv/bin/python scripts/car_eval.py new-ids --vehicles 50 --sessions 10
```

A **vehicle ID** (`V` + 6 characters) stands for one vehicle for the whole project. A **session
ID** (`S` + 6 characters) stands for one outing: one place, one stretch of time. Never build an
ID from a plate number, a name or a date of birth.

## 2. Consent note

Fill in the blanks, show it before photographing a person's vehicle, and keep your record of who
agreed separately from the images.

> I am [name], a B.Tech student at [college], testing how reliably software reads number plates.
> I would like to photograph your vehicle and its number plate. The photo is stored on my own
> computer, is seen only by me and my labelling partner [name], and is never published with a
> readable plate. It is deleted by [date]. [It will not be uploaded anywhere.] or [It may be
> uploaded to (service) to train the model.] Saying no has no consequence. To withdraw later,
> contact me at [contact] and I will delete the photo and its record.

Only photograph your own vehicles, vehicles whose owners agreed, or use images you are
permitted to use. A public licence on a dataset does not make a plate any less personal data.

## 3. Taking the photographs

- One vehicle per calibration photograph where possible, and only one calibration photograph per
  vehicle.
- Spread over many sessions, places and times of day.
- Include: cars, commercial vehicles and motorcycles where feasible; day, night and glare; blur;
  oblique angles; one-line and two-line plates; partly hidden or unreadable plates; some scenes
  with no plate, and some with several vehicles.
- Do not delete a photograph because it looks hard. Decide the set (`dev`, `cal`, `shift`) before
  any model has seen it.

## 4. The sheet

One row per plate. A photograph with two plates has two rows. A photograph with no plate has one
row.

| Column | Value |
| --- | --- |
| `image_file` | File name only, `.jpg`, `.jpeg` or `.png` |
| `image_sha256` | Leave empty; `car_eval.py hash` fills it |
| `target` | `yes` for the plate the photo was taken for, else `no`. Exactly one `yes` per photo with a plate |
| `vehicle_id` | Random code. Empty only for a `no_plate` row |
| `session_id` | Random code |
| `set` | `dev`, `cal` or `shift`. `train` for training-only data, which may have one label and no IDs |
| `source` | `own` or the dataset page address |
| `licence` | `own` or the licence shown on that page, with the download date in `notes` |
| `permission` | `own_vehicle`, `owner_consent` or `public_permitted` |
| `readable` | `yes`, `no` (plate present, cannot be read) or `no_plate` |
| `x1`, `y1`, `x2`, `y2` | Plate corners in pixels of the upright image. Empty for `no_plate` |
| `labeler_a`, `labeler_b` | Initials of two different people |
| `label_a`, `label_b` | What each person reads. Empty unless `readable` is `yes` |
| `adjudicated` | Required when the two labels differ |
| `blur` | `none`, `mild`, `strong` |
| `angle` | `frontal`, `oblique_lt30`, `oblique_ge30` |
| `lighting` | `day`, `night`, `glare`, `shade` |
| `plate_layout` | `single_line`, `two_line` |
| `vehicle_type` | `car`, `suv`, `commercial`, `motorcycle`, `other` |
| `notes` | Never a plate number or a name |

For a `no_plate` row, give the condition columns that describe the scene and use `single_line`
and `other` for the last two.

Box corners can be drawn in any annotation tool that exports pixel coordinates.

## 5. Labelling instructions (give these to both labellers)

1. Work alone, from the image only. Do not look at the software's output or the other person's
   answer.
2. Type exactly what is on the plate. Do not correct it to what you expect, and do not add `IND`.
   Spaces, dashes and lower case are ignored later.
3. If any character cannot be read, mark the plate `readable = no`. Do not guess.
4. When the two answers differ, a third look decides and writes `adjudicated`. If it cannot be
   decided, the plate is `readable = no`.
5. AI-assisted transcription is not a human label.

## 6. Check your work

```bash
.venv/bin/python scripts/car_eval.py hash --manifest data/raw/car_eval_v1/manifest.csv --images data/raw/car_eval_v1/images --output data/raw/car_eval_v1/manifest_hashed.csv
```

```bash
.venv/bin/python scripts/car_eval.py validate --manifest data/raw/car_eval_v1/manifest_hashed.csv --images data/raw/car_eval_v1/images
```
