# Launching A6 on Kaggle

Synthetic plates only. Nothing is uploaded until you do the steps below.

## Once, on your Mac
From the OCR worktree (`roadsense-worktrees/a1`):

```bash
"/Users/aniket/Downloads/ROADSENSE INDIA CUSTOM ML/.venv/bin/python" scripts/make_a6_bundle.py --downloads /Users/aniket/Downloads/roadsense-envs/downloads
```

This writes `outputs/a6_bundle_<commit>.zip` (about 170 MB): the files listed in
`scripts/make_a6_bundle.py`, PaddleOCR 3.8.0 and its pretrained weights. No images, plate text or
credentials.

## On Kaggle
1. **Datasets → New dataset**, upload that zip, keep it **Private**.
2. **Code → New notebook → File → Import notebook**: `notebooks/a6_kaggle_synthetic.ipynb`.
3. Add the dataset as input. Settings: **Accelerator GPU T4**, **Internet On** (needs a phone-verified account).
4. Leave `MODE = "probe"`. **Save Version → Save & Run All**.
5. Read `hours_for_200000_images_20_epochs` in the last cell. Under 20: set `MODE = "full"` and save again.
   Over 20: tell Claude Code, which will make a smaller config version.
6. If it says **STOPPED at the time limit**, add that version's output as input and **Save & Run All** again.
7. Download the output folder `ocr_run/r2/report/` and `pip-freeze.txt`.

## Back on your Mac
Give Claude Code the downloaded folder. It will check `report.json` hashes, copy `recognizer.onnx` to
`models/anpr_ocr/` and run the reader parity check:

```bash
python scripts/ocr_feasibility.py adapter --model models/anpr_ocr/recognizer.onnx --images SYNTHETIC_IMAGES --expected report/parity.json
```

`parity.json` covers synthetic images `000000.png` to `000031.png` of the holdout set, which the same seed
and Pillow version recreate.

## Integration and fallback
- The app keeps its pinned PP-OCRv4 model. Nothing replaces it by copying a file or setting a variable.
- A trained model loads only in code: `RapidOcrPlateRecognizer(rec_model_path=..., rec_model_sha256=...)`.
  Wiring that into the API is Codex's work, after R2 beats the current model on real `dev` crops.
- To go back, stop passing those two arguments.
- Automatic acceptance stays off whichever model is used.

## Not tested until the first Kaggle run
The Linux package install, the GPU build of Paddle on a T4, Kaggle's Python version and paths, training
speed, and saving or restoring output between sessions. A P100 is not recommended: support is unconfirmed.
