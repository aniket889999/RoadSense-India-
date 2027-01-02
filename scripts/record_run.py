#!/usr/bin/env python
"""A3 run record: what was trained, from what, on which code and environment.

Writes run.json into the run folder under outputs/. It stores hashes, never data or plate text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(run_dir: Path, seed: int, config: Path, lock: Path, data: list[Path], weights: list[Path],
           seconds: float, notes: str) -> dict:
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()
    entry = {
        "seed": seed, "duration_seconds": seconds, "notes": notes,
        "code_commit": git("rev-parse", "HEAD"), "uncommitted_changes": bool(git("status", "--porcelain")),
        "hardware": f"{platform.system()} {platform.machine()}",
        "config_sha256": sha256(config), "environment_lock_sha256": sha256(lock),
        "data_sha256": {p.parent.name + "/" + p.name: sha256(p) for p in data},
        "weights_sha256": {p.name: sha256(p) for p in weights},
    }
    target = run_dir / "run.json"
    with target.open("x", encoding="utf-8") as handle:
        json.dump(entry, handle, indent=2)
        handle.write("\n")
    return entry


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--data", type=Path, nargs="+", required=True)
    parser.add_argument("--weights", type=Path, nargs="+", required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--notes", default="")
    args = parser.parse_args(argv)
    print(json.dumps(record(args.run_dir, args.seed, args.config, args.lock, args.data, args.weights,
                            args.seconds, args.notes), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
