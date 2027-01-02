# A6 plan: synthetic-only recognizer training on a free GPU

**Not started.** Needs the owner's approval to upload code and weights to Kaggle and to train.
Steps: [a6_kaggle_launch.md](a6_kaggle_launch.md). Notebook: `notebooks/a6_kaggle_synthetic.ipynb`.

## What runs
Run R2 of the ML plan, from `configs/training/anpr_rec_ppocrv4_synthetic_v1.yaml`:

```bash
python scripts/train_ocr.py --config configs/training/anpr_rec_ppocrv4_synthetic_v1.yaml --paddleocr PADDLEOCR_DIR --pretrained WEIGHTS.pdparams --work outputs/ocr_runs/r2
```

Without `--run` it only prints the commands. Run the same command with `--run` to train.
Only this repository's ANPR code, the PaddleOCR source and the pretrained weights are uploaded.
Synthetic images are generated there, so no image or plate data is uploaded.

## Resources
| Item | Figure | Basis |
| --- | --- | --- |
| Training images on disk | about 5.7 GB | Measured: 28 KB each |
| Data generation | under 1 hour | Measured on the Mac: more than 65 images a second |
| One checkpoint | about 190 MB | Measured: weights 69 MB, optimizer 122 MB |
| Training, 20 epochs (4 million images) | 1 to 4 GPU hours | **Assumed** 300 to 1000 images a second; not measured |
| Kaggle allowance | about 30 GPU hours a week, 12-hour sessions | Third-party summaries; check the account |

After the first epoch, multiply its time by 20. If that exceeds 20 hours, lower the epochs or the
image count in a new config version.

## Checkpoints and recovery
PaddleOCR writes `latest` at the end of each epoch and `best_accuracy` on the validation set, so an
interrupted epoch is lost. Running the command again resumes from `latest`. The config also keeps a
spare every 5 epochs. `--max-hours` stops training before the host cuts the session off.

**Tried on the Mac's CPU** (64 synthetic plates, 3 epochs): stopped during epoch 2 and rerun, it
resumed at epoch 2 with the optimizer loaded, and the learning rate matched the exact cosine schedule
to rounding, as an uninterrupted run did. Loss is not identical after a resume, and a stop in the
middle of writing a checkpoint was not tried.

Seeds fix the data and initialisation. GPU training is not expected to repeat bit for bit.

## Environment
`environments/ocr-linux-gpu.requirements.txt`, with PaddlePaddle GPU 3.3.1 (CUDA 11.8 build) from
Paddle's index. From package metadata only: every pinned package has a Linux wheel on Python 3.12, and
on 3.11 all but SciPy 1.18, for which an older range is allowed. **Not installed on Linux yet.** The
notebook saves `pip freeze`.

## Evaluation
| Step | Data | Purpose |
| --- | --- | --- |
| Checkpoint choice | Synthetic `val` | Picks `best_accuracy` |
| Sanity | Synthetic `holdout` | Confirms training worked. Never reported as accuracy |
| Model choice | `dev` real crops, when the owner allows | R2 against R0 (production `ch` PP-OCRv4) and the untuned `en` model |

- Export to ONNX, check parity, then score every model **in the app environment through the app's
  reader**, on the same crops. This keeps the OpenCV version out of the comparison.
- Report exact match and CER, raw and cleaned, by one-line and two-line, with latency and size.
  Compare exact match with McNemar's test.
- R2 replaces nothing unless it beats R0 on `dev`. Calibration, shift and held-out sets are not used.

```bash
python scripts/compare_readers.py --labels SET/train.tsv --model current=pinned --model r2=models/anpr_ocr/recognizer.onnx --output outputs/ocr_runs/compare_r2.json
```

The first model is the baseline. The report gives raw and cleaned exact match and CER, by layout, with
latency, size, McNemar p-values and hashes, and no plate text. It reads synthetic sets, or a `dev.tsv`
with `--owner-approved-dev`, and refuses calibration, shift and held-out folders. **Not covered yet:**
breakdown by blur, angle or light, and the Witvix validation crops, which are not in `dev.tsv` form.

## Risks
- The synthetic font is not the real number plate typeface, so gains may not carry to real plates.
- Plates on the road differ from the generator in ways only `dev` can show.

After training, `scripts/finish_ocr_run.py` writes `report.json` (hashes, exact match, CER, parity),
`metrics.csv` and `loss.png`. Then write a one-page model card.
