# Dataset builder and synthetic plates (A4)

## Synthetic plates

```bash
.venv/bin/python scripts/build_anpr_dataset.py synth --count 1000 --seed 1 --output data/processed/synth_seed1
```

Writes `images/`, `train.tsv` (path, label) and `card.json`. The same seed, Pillow version and
font give the same `content_sha256`. The default font is the one bundled with Pillow; it is not
the registration-plate typeface. Pass `--font` with a closer font you are licensed to use.
Training only: results on synthetic plates are never reported as real accuracy.

## Real data

Use the sheet from [collection_kit.md](collection_kit.md), then:

```bash
.venv/bin/python scripts/build_anpr_dataset.py build --manifest data/raw/car_eval_v1/manifest_hashed.csv --images data/raw/car_eval_v1/images --output data/processed/anpr_v1
```

It refuses the same file, a near-identical picture, the same plate or the same vehicle ID in two
sets. Only `train` and `dev` crops are exported.

To check against Witvix too, add `--protected-manifest` and `--protected-images` with the
prepared dataset. **This opens the held-out Witvix images and labels to compare them, so it needs
the owner's approval first.** A run without it records `checked_against_protected_data: false`.

The near-identical check compares a 64-bit picture hash. It can miss heavy crops or re-takes,
and can flag two similar scenes; look at flagged pairs before removing one.

Synthetic labels are random and are not compared with evaluation plates.
