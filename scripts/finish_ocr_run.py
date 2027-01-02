#!/usr/bin/env python
"""After training: export to ONNX, check parity, score synthetic sets and write the run report.

Writes <work>/report/: recognizer.onnx, report.json, metrics.csv and loss.png. All figures are on
synthetic images and are never real-world accuracy.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.anpr.evaluation import character_edit_distance  # noqa: E402

LINE = re.compile(r"epoch: \[(\d+)/\d+\], global_step: (\d+), lr: ([\d.]+), acc: ([\d.]+), "
                  r"norm_edit_dis: ([\d.]+).*?\bloss: ([\d.]+).*?ips: ([\d.]+)")
FIELDS = ("epoch", "step", "lr", "train_acc", "train_norm_edit", "loss", "images_per_second")


def parse_log(text: str) -> tuple[list[dict], list[dict]]:
    steps = [dict(zip(FIELDS, (int(m[1]), int(m[2]), *map(float, m.groups()[2:])))) for m in LINE.finditer(text)]
    evals = [{"acc": float(m[1]), "norm_edit_dis": float(m[2])}
             for m in re.finditer(r"cur metric, acc: ([\d.]+), norm_edit_dis: ([\d.]+)", text)]
    return steps, evals


def text_metrics(pairs: list[tuple[str, str]]) -> dict:
    """pairs of (reference, read). Spaces are ignored."""
    clean = [(a.replace(" ", ""), b.replace(" ", "")) for a, b in pairs]
    errors = sum(character_edit_distance(a, b) for a, b in clean)
    return {"samples": len(clean), "exact_match": sum(a == b for a, b in clean) / len(clean),
            "cer": errors / sum(len(a) for a, _ in clean)}


def estimate_hours(steps: list[dict], images_per_epoch: int, epochs: int) -> float | None:
    """From the median logged speed; the first entries include warm-up."""
    speeds = sorted(row["images_per_second"] for row in steps)
    return round(images_per_epoch * epochs / speeds[len(speeds) // 2] / 3600, 2) if speeds else None


def loss_curve(steps: list[dict], path: Path) -> None:
    from PIL import Image, ImageDraw

    width, height, pad = 800, 400, 50
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    losses = [row["loss"] for row in steps]
    low, high = min(losses), max(losses)
    points = [(pad + i * (width - 2 * pad) / max(1, len(losses) - 1),
               height - pad - (v - low) / ((high - low) or 1) * (height - 2 * pad)) for i, v in enumerate(losses)]
    draw.line([(pad, pad), (pad, height - pad), (width - pad, height - pad)], fill="black")
    draw.line(points, fill="blue", width=2)
    draw.text((pad, 15), f"training loss: {high:.2f} (top) to {low:.2f} (bottom), {len(losses)} logged steps",
              fill="black")
    image.save(path)


def read_set(folder: Path, model: Path) -> dict:
    import onnxruntime

    sys.path.insert(0, str(ROOT / "scripts"))
    from ocr_feasibility import decode, preprocess

    session = onnxruntime.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    characters = session.get_modelmeta().custom_metadata_map["character"].splitlines()
    pairs = []
    for line in (folder / "train.tsv").read_text(encoding="utf-8").splitlines():
        name, reference = line.split("\t")
        output = session.run(None, {session.get_inputs()[0].name: preprocess(folder / name)})[0]
        pairs.append((reference, decode(output[0], characters)))
    return text_metrics(pairs)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--paddleocr", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    work, paddleocr = args.work.resolve(), args.paddleocr.resolve()
    run, report = work / "run", work / "report"
    report.mkdir(parents=True, exist_ok=True)
    chosen = "best_accuracy" if (run / "best_accuracy.pdparams").exists() else "latest"
    inference, model = report / "inference", report / "recognizer.onnx"
    dictionary = paddleocr / "ppocr/utils/en_dict.txt"
    feasibility = [sys.executable, str(ROOT / "scripts/ocr_feasibility.py")]

    def call(command, folder=ROOT):
        subprocess.run([str(part) for part in command], cwd=folder, check=True)

    call([sys.executable, "tools/export_model.py", "-c", run / "config.yml", "-o", "Global.use_gpu=false",
          "Global.checkpoints=null", f"Global.pretrained_model={run / chosen}",
          f"Global.save_inference_dir={inference}"], paddleocr)
    call([Path(sys.executable).with_name("paddle2onnx"), "--model_dir", inference, "--model_filename",
          "inference.json", "--params_filename", "inference.pdiparams", "--save_file", report / "raw.onnx"])
    call([*feasibility, "package", "--input", report / "raw.onnx", "--dictionary", dictionary, "--output", model])
    call([*feasibility, "parity", "--inference", inference, "--model", model, "--dictionary", dictionary,
          "--images", work / "data/holdout/images", "--output", report / "parity.json"])

    steps, evals = parse_log((run / "train.log").read_text(encoding="utf-8"))
    if steps:
        with (report / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(steps)
        loss_curve(steps, report / "loss.png")
    parity = json.loads((report / "parity.json").read_text(encoding="utf-8"))
    bundle = ROOT / "BUNDLE.json"
    summary = {
        "run_id": config["run_id"], "data_kind": "synthetic only; not real-world accuracy",
        "checkpoint_used": chosen, "config_sha256": sha256(args.config), "host": platform.platform(),
        "code_commit": json.loads(bundle.read_text())["commit"] if bundle.exists() else subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "validation": read_set(work / "data/val", model), "holdout": read_set(work / "data/holdout", model),
        "evaluations_during_training": evals,
        "parity": {key: parity[key] for key in parity if key != "texts"},
        "hours_for_200000_images_20_epochs": estimate_hours(steps, 200_000, 20),
        "sha256": {p.name: sha256(p) for p in [model, run / f"{chosen}.pdparams", run / "latest.pdparams"]},
        "data_sha256": {name: json.loads((work / "data" / name / "card.json").read_text())["content_sha256"]
                        for name in config["data"]},
    }
    (report / "report.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
