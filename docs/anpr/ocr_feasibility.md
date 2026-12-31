# OCR fine-tuning feasibility (A3, A5)

**Decision: go** for A6, with full training on a cloud GPU. This trial says nothing about accuracy.

## Environments (A3)

| Lock file | For | Packages |
| --- | --- | --- |
| `environments/research-macos-arm64.lock.txt` | Detector, app reader, tests | 60 |
| `environments/ocr-macos-arm64.lock.txt` | PaddleOCR training and ONNX export | 89 |

Both are macOS arm64 with hashes. Recreating them from the lock files is **not yet tested**, and a
Linux GPU host needs its own lock. The OCR environment holds both `opencv-contrib-python` 4.10
and `opencv-python-headless` 5.1; `cv2` reports 5.1. The application's `.venv` is unchanged.

PaddleOCR v3.8.0 (source archive SHA-256 `69bf8f1e91b9acde40e0401d0a756d1f4e09b49cb980ae5308c2c9763fa04ba4`),
starting weights `en_PP-OCRv4_mobile_rec_pretrained`
(`d44bb3a571b719cfd8ac2949ecc8a5777107ced0a00b98808ab5112b74ee8a46`).

## Trial (A5)

256 synthetic plates (seed 11), 32 more for checks (seed 12), 1 epoch, 24 steps, batch 16,
learning rate 0.0001, CPU, about 4 minutes (about 1.2 images per second).

| Check on the 32 crops | Result |
| --- | --- |
| Paddle export against ONNX Runtime, same input | Largest output difference 0.00009; texts identical |
| Training framework (`tools/infer_rec.py`) against ONNX | 32 of 32 same text |
| App adapter against plain ONNX Runtime, same input | Identical output (checked on one crop) |
| App adapter against plain ONNX Runtime, both in the app environment | 32 of 32 same text |
| Same texts as the export environment | 31 of 32 |
| Time per crop, ONNX Runtime on CPU | 7 ms |

**The 31 of 32.** The export environment has OpenCV 5.1 and the app environment 5.0. They resize
some pixels one grey level apart, which changed one reading of a barely trained model. Inside one
environment the adapter and plain ONNX Runtime agree on every crop. So the export is sound, and the
OCR environment for A6 should pin the app's OpenCV version before any comparison is reported.

A second difference was found and corrected: the parity script squeezed crops wider than 320 pixels
at height 48, while the reader widens its input. None of the 32 crops is that wide.

The trained model read 1 of 32 synthetic plates exactly. That is expected after 24 steps and is
**not** an accuracy result.

## Loading a trained model

`RapidOcrPlateRecognizer(rec_model_path=..., rec_model_sha256=...)`, in code only. No environment
variable can replace the pinned production recognizer, and review-only stays the default.

## Repeat the trial

1. `scripts/build_anpr_dataset.py synth` for training and check crops.
2. In the PaddleOCR folder: `tools/train.py`, then `tools/export_model.py`, with
   `configs/rec/PP-OCRv4/en_PP-OCRv4_mobile_rec.yml`, `Global.use_gpu=false`, `Global.distributed=false`.
3. `paddle2onnx`, then `scripts/ocr_feasibility.py package`, `parity` and `adapter`.
4. `scripts/record_run.py` to record hashes.

## For A6

- At the measured CPU speed, one epoch of 100,000 images takes about 23 hours. Use a GPU.
- Only synthetic images go to a cloud service unless the consent note covers more.
- Train on the `en` dictionary; the current production recognizer is the `ch` PP-OCRv4 model, so
  the comparison must be run on the same plates.
