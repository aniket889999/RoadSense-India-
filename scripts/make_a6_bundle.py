#!/usr/bin/env python
"""Zip what the Kaggle notebook needs: committed code, PaddleOCR source and pretrained weights.

Only the files listed in FILES are taken. No images and no plate data. Refuses to build from
uncommitted files.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# Exactly what the notebook runs. A new import needs a new entry; tests check the set is enough.
FILES = (
    "configs/training/anpr_rec_ppocrv4_synthetic_v1.yaml",
    "configs/training/anpr_rec_probe_gpu.yaml",
    "configs/training/anpr_rec_resume_check_cpu.yaml",
    "environments/ocr-linux-gpu.requirements.txt",
    "scripts/build_anpr_dataset.py",
    "scripts/finish_ocr_run.py",
    "scripts/ocr_feasibility.py",
    "scripts/train_ocr.py",
    "src/__init__.py",
    "src/anpr/__init__.py",
    "src/anpr/contracts.py",
    "src/anpr/dataset.py",
    "src/anpr/evaluation.py",
    "src/anpr/pipeline.py",
    "src/anpr/runtime_contracts.py",
    "src/anpr/scoring.py",
    "src/anpr/synthetic.py",
    "src/anpr/validation.py",
)
SOURCE_SHA256 = "69bf8f1e91b9acde40e0401d0a756d1f4e09b49cb980ae5308c2c9763fa04ba4"
WEIGHTS = "en_PP-OCRv4_mobile_rec_pretrained.pdparams"
WEIGHTS_SHA256 = "d44bb3a571b719cfd8ac2949ecc8a5777107ced0a00b98808ab5112b74ee8a46"


def checked(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"{path.name}: SHA-256 does not match")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--downloads", type=Path, required=True, help="folder with PaddleOCR archive and weights")
    parser.add_argument("--output", type=Path, help="default: outputs/a6_bundle_<commit>.zip; never overwritten")
    args = parser.parse_args(argv)
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, check=True).stdout
    if git("status", "--porcelain", "--", *FILES).strip():
        raise SystemExit("commit the code first: the bundle records one commit")
    commit = git("rev-parse", "HEAD").decode().strip()
    args.output = args.output or ROOT / "outputs" / f"a6_bundle_{commit[:7]}.zip"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "x", zipfile.ZIP_DEFLATED) as bundle:
        with tarfile.open(fileobj=io.BytesIO(git("archive", "HEAD", *FILES))) as code:
            for member in code.getmembers():
                if member.isfile():
                    bundle.writestr(f"repo/{member.name}", code.extractfile(member).read())
        # ".bin" so the host does not unpack it on upload
        bundle.writestr("paddleocr_source.bin", checked(args.downloads / "PaddleOCR-v3.8.0.tar.gz", SOURCE_SHA256))
        bundle.writestr(WEIGHTS, checked(args.downloads / WEIGHTS, WEIGHTS_SHA256))
        bundle.writestr("BUNDLE.json", json.dumps({"commit": commit}) + "\n")
    print(json.dumps({"bundle": str(args.output), "commit": commit,
                      "megabytes": round(args.output.stat().st_size / 1e6, 1),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
