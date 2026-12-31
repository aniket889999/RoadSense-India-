#!/usr/bin/env python
"""Build the data and training commands for a recognizer run, resuming from the last checkpoint.

Prints the commands by default. --run executes them. Data is generated on the training host.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shlex
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]


def commands(config: dict, paddleocr: Path, pretrained: Path, work: Path, python: str = sys.executable):
    """[(command, working directory)] for the steps that are still needed."""
    steps = []
    for name, spec in config["data"].items():
        folder = work / "data" / name
        if not (folder / "card.json").exists():  # card.json is written last
            steps.append(([python, "scripts/build_anpr_dataset.py", "synth", "--count", str(spec["count"]),
                           "--seed", str(spec["seed"]), "--output", str(folder)], ROOT))
    run = work / "run"
    options = dict(config["overrides"])
    options["Global.save_model_dir"] = run
    if (run / "latest.pdparams").exists():
        options["Global.checkpoints"] = run / "latest"  # weights, optimizer and epoch
    else:
        options["Global.pretrained_model"] = pretrained.with_suffix("")
    for part, name in (("Train", "train"), ("Eval", "val")):
        options[f"{part}.dataset.data_dir"] = work / "data" / name
        options[f"{part}.dataset.label_file_list"] = [str(work / "data" / name / "train.tsv")]
    pairs = [f"{key}={str(value).lower() if isinstance(value, bool) else value}" for key, value in options.items()]
    steps.append(([python, "tools/train.py", "-c", config["paddleocr"]["config"], "-o", *pairs], paddleocr))
    return steps


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--paddleocr", type=Path, required=True, help="unpacked PaddleOCR source")
    parser.add_argument("--pretrained", type=Path, required=True, help=".pdparams file")
    parser.add_argument("--work", type=Path, required=True, help="under outputs/ inside this repository")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    work = args.work.resolve()
    if not work.is_relative_to(ROOT / "outputs"):
        parser.error("--work must be under outputs/")
    if hashlib.sha256(args.pretrained.read_bytes()).hexdigest() != config["paddleocr"]["pretrained_sha256"]:
        parser.error("pretrained weights do not match the configured SHA-256")
    for command, folder in commands(config, args.paddleocr.resolve(), args.pretrained.resolve(), work):
        print(f"cd {folder} && {shlex.join(command)}", flush=True)
        if args.run:
            subprocess.run(command, cwd=folder, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
