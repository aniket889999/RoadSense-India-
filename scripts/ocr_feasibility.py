#!/usr/bin/env python
"""A5: check that a fine-tuned recognizer exports to ONNX and loads in the app's adapter.

  package  (OCR environment)       embed the character list in the exported ONNX file
  parity   (OCR environment)       compare Paddle and ONNX Runtime outputs on sample crops
  adapter  (research environment)  load it through RapidOcrPlateRecognizer and compare texts

Steps and results are in docs/anpr/ocr_feasibility.md. Not an accuracy test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preprocess(path: Path):
    """The reader's recognition input: height 48, scaled to [-1, 1], right-padded to 320 or wider.

    Matches RapidOCR's resize_norm_img, which widens the input for long crops instead of squeezing.
    """
    import cv2
    import numpy as np

    image = cv2.imread(str(path))
    ratio = image.shape[1] / image.shape[0]
    total = int(48 * max(ratio, 320 / 48))
    width = min(total, int(math.ceil(48 * ratio)))
    resized = cv2.resize(image, (width, 48)).astype("float32").transpose(2, 0, 1)
    padded = np.zeros((1, 3, 48, total), dtype="float32")
    padded[0, :, :, :width] = (resized / 255 - 0.5) / 0.5
    return padded


def decode(probabilities, characters: list[str]) -> str:
    """Greedy CTC: blank is index 0, the space follows the dictionary."""
    table = [""] + characters + [" "]
    text, previous = [], 0
    for index in probabilities.argmax(axis=-1):
        if index != previous and index != 0:
            text.append(table[index])
        previous = index
    return "".join(text)


def package(args) -> int:
    import onnx

    characters = args.dictionary.read_text(encoding="utf-8").splitlines()
    model = onnx.load(str(args.input))
    classes = model.graph.output[0].type.tensor_type.shape.dim[-1].dim_value
    if classes not in (0, len(characters) + 2):
        raise SystemExit(f"model has {classes} classes, dictionary gives {len(characters) + 2}")
    model.metadata_props.add(key="character", value="\n".join(characters))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(model, str(args.output))
    print(json.dumps({"onnx": str(args.output), "sha256": sha256(args.output), "classes": len(characters) + 2}))
    return 0


def parity(args) -> int:
    import numpy as np
    import onnxruntime
    from paddle import inference

    characters = args.dictionary.read_text(encoding="utf-8").splitlines()
    config = inference.Config(str(args.inference / "inference.json"), str(args.inference / "inference.pdiparams"))
    config.disable_gpu()
    config.disable_glog_info()
    predictor = inference.create_predictor(config)
    session = onnxruntime.InferenceSession(str(args.model), providers=["CPUExecutionProvider"])
    feed = predictor.get_input_handle(predictor.get_input_names()[0])
    largest, differing, texts, seconds = 0.0, 0, {}, 0.0
    for path in sorted(args.images.glob("*.png"))[: args.count]:
        batch = preprocess(path)
        feed.copy_from_cpu(batch)
        predictor.run()
        paddle_out = predictor.get_output_handle(predictor.get_output_names()[0]).copy_to_cpu()
        started = time.perf_counter()
        onnx_out = session.run(None, {session.get_inputs()[0].name: batch})[0]
        seconds += time.perf_counter() - started
        largest = max(largest, float(np.abs(paddle_out - onnx_out).max()))
        texts[path.name] = decode(onnx_out[0], characters)
        differing += decode(paddle_out[0], characters) != texts[path.name]
    report = {"samples": len(texts), "largest_output_difference": largest, "texts_differing": differing,
              "onnx_ms_per_crop": round(1000 * seconds / len(texts), 2)}
    args.output.write_text(json.dumps({**report, "texts": texts}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if differing == 0 and largest < 1e-3 else 1


def adapter(args) -> int:
    import cv2
    import onnxruntime
    from src.anpr.ocr import RapidOcrPlateRecognizer

    recognizer = RapidOcrPlateRecognizer(
        model_dir=args.model_dir, repo_root=ROOT, rec_model_path=args.model, rec_model_sha256=sha256(ROOT / args.model))
    exported = json.loads(args.expected.read_text(encoding="utf-8"))["texts"]
    session = onnxruntime.InferenceSession(str(ROOT / args.model), providers=["CPUExecutionProvider"])
    characters = session.get_modelmeta().custom_metadata_map["character"].splitlines()
    same = same_as_export = read = 0
    for name, text in exported.items():
        image = cv2.imread(str(args.images / name))
        result, _ = recognizer._engine(image, use_det=False, use_cls=False, use_rec=True)
        engine_text = (result[0][0] if result else "").strip()
        # Judged inside one environment: a different OpenCV resizes a few pixels differently.
        plain = session.run(None, {session.get_inputs()[0].name: preprocess(args.images / name)})[0]
        same += engine_text == decode(plain[0], characters).strip()
        same_as_export += engine_text == text.strip()
        read += bool(recognizer.recognize(image).raw_text)
    report = {"samples": len(exported), "same_text_as_plain_onnx": same,
              "same_text_as_export_environment": same_as_export, "full_adapter_returned_text": read,
              "opencv": cv2.__version__}
    print(json.dumps(report))
    return 0 if same == len(exported) else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("package")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    q = sub.add_parser("parity")
    q.add_argument("--inference", type=Path, required=True)
    q.add_argument("--model", type=Path, required=True)
    q.add_argument("--dictionary", type=Path, required=True)
    q.add_argument("--images", type=Path, required=True)
    q.add_argument("--count", type=int, default=32)
    q.add_argument("--output", type=Path, required=True)
    a = sub.add_parser("adapter")
    a.add_argument("--model-dir", default="models/rapidocr", help="pinned detector and classifier")
    a.add_argument("--model", required=True, help="trained recognizer, under models/")
    a.add_argument("--images", type=Path, required=True)
    a.add_argument("--expected", type=Path, required=True)
    args = parser.parse_args(argv)
    return {"package": package, "parity": parity, "adapter": adapter}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
