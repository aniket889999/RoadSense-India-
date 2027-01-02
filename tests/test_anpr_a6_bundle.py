"""A6 bundle: exactly the listed files go in, and they are enough to run. Offline, no training."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_a6_bundle", ROOT / "scripts" / "make_a6_bundle.py")
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)

EXCLUDED = (".env", "data/plate.png", "outputs/reading.json", "models/weights.onnx", "src/anpr/ocr.py",
            "scripts/serve_anpr_local.py", "configs/training/pothole.yaml",
            "environments/ocr-macos-arm64.lock.txt")


def write(root: Path, name: str, text: str = "x") -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text)


def test_only_the_listed_files_are_bundled(tmp_path, monkeypatch):
    repo, downloads = tmp_path / "repo", tmp_path / "downloads"
    for name in (*bundle.FILES, *EXCLUDED):
        write(repo, name)
    write(downloads, "PaddleOCR-v3.8.0.tar.gz")
    write(downloads, bundle.WEIGHTS)
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for step in (["init", "-q"], ["add", "-f", "."], ["commit", "-qm", "fixture"]):
        subprocess.run([*git, *step], check=True)
    digest = hashlib.sha256(b"x").hexdigest()
    monkeypatch.setattr(bundle, "ROOT", repo)
    monkeypatch.setattr(bundle, "SOURCE_SHA256", digest)
    monkeypatch.setattr(bundle, "WEIGHTS_SHA256", digest)

    assert bundle.main(["--downloads", str(downloads)]) == 0
    (built,) = (repo / "outputs").glob("a6_bundle_*.zip")
    expected = {f"repo/{name}" for name in bundle.FILES} | {"paddleocr_source.bin", bundle.WEIGHTS, "BUNDLE.json"}
    assert set(zipfile.ZipFile(built).namelist()) == expected
    with pytest.raises(FileExistsError):  # an existing bundle is never overwritten
        bundle.main(["--downloads", str(downloads)])


def test_the_listed_files_alone_can_generate_plan_and_report(tmp_path):
    for name in bundle.FILES:
        assert "/Users/" not in (ROOT / name).read_text(encoding="utf-8"), name
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    environment = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    environment["PYTHONDONTWRITEBYTECODE"] = "1"

    def run(*args):
        done = subprocess.run([sys.executable, *args], cwd=tmp_path, env=environment, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr

    run("scripts/build_anpr_dataset.py", "synth", "--count", "2", "--seed", "1", "--output", "outputs/s")
    weights = tmp_path / "w.pdparams"
    weights.write_bytes(b"x")
    config = tmp_path / "configs/training/anpr_rec_probe_gpu.yaml"
    config.write_text(config.read_text().replace(bundle.WEIGHTS_SHA256, hashlib.sha256(b"x").hexdigest()))
    run("scripts/train_ocr.py", "--config", str(config), "--paddleocr", ".", "--pretrained", str(weights),
        "--work", "outputs/w")
    run("scripts/finish_ocr_run.py", "--help")
    run("-c", "import sys; sys.path[:0] = ['.', 'scripts']; import finish_ocr_run, ocr_feasibility; "
              "assert finish_ocr_run.text_metrics([('AB', 'AB')])['cer'] == 0")
