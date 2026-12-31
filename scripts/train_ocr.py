#!/usr/bin/env python
"""Build the data and training commands for a recognizer run, resuming from the last checkpoint.

Prints the commands by default. --run executes them. Data is generated on the training host.
--max-hours stops cleanly before a hosted session is cut off; running again resumes. Exit code 3
means stopped by that limit.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import time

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


def bytes_needed(config: dict) -> int:
    """Images at about 30 KB each, plus room for checkpoints and the export."""
    return 30_000 * sum(spec["count"] for spec in config["data"].values()) + 2 * 1024**3


def preflight(config: dict, work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    have, need = shutil.disk_usage(work).free, bytes_needed(config)
    made = sum((work / "data" / name / "card.json").exists() for name in config["data"])
    if made < len(config["data"]) and have < need:
        raise SystemExit(f"need about {need / 1e9:.1f} GB free, have {have / 1e9:.1f} GB")
    if config["overrides"].get("Global.use_gpu"):
        query = ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]
        if not shutil.which("nvidia-smi"):
            raise SystemExit("this config needs a GPU and nvidia-smi is not available")
        print("GPU:", subprocess.run(query, capture_output=True, text=True, check=True).stdout.strip())


def execute(command: list, folder: Path, deadline: float | None) -> bool:
    """False when the time limit stopped the command (and its data-loader workers)."""
    process = subprocess.Popen(command, cwd=folder, start_new_session=True)
    try:
        code = process.wait(None if deadline is None else max(1.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    except BaseException:
        os.killpg(process.pid, signal.SIGKILL)
        raise
    if code:
        raise SystemExit(f"command failed with exit code {code}")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--paddleocr", type=Path, required=True, help="unpacked PaddleOCR source")
    parser.add_argument("--pretrained", type=Path, required=True, help=".pdparams file")
    parser.add_argument("--work", type=Path, required=True, help="under outputs/ inside this repository")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--max-hours", type=float)
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    work = args.work.resolve()
    if not work.is_relative_to(ROOT / "outputs"):
        parser.error("--work must be under outputs/")
    if hashlib.sha256(args.pretrained.read_bytes()).hexdigest() != config["paddleocr"]["pretrained_sha256"]:
        parser.error("pretrained weights do not match the configured SHA-256")
    deadline = None
    if args.run:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so the training process is stopped too
        preflight(config, work)
        deadline = time.monotonic() + args.max_hours * 3600 if args.max_hours else None
        for name in config["data"]:  # a half-generated set has no card.json: start it again
            folder = work / "data" / name
            if folder.exists() and not (folder / "card.json").exists():
                shutil.rmtree(folder)
    for command, folder in commands(config, args.paddleocr.resolve(), args.pretrained.resolve(), work):
        print(f"cd {folder} && {shlex.join(command)}", flush=True)
        if args.run and not execute(command, folder, deadline):
            print("stopped at the time limit; run the same command again to resume")
            return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
