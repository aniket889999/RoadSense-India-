"""A5: a trained recognizer loads only with its hash, and the parity decoder is greedy CTC."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import types

import numpy as np
import pytest

from src.anpr import ocr
from src.anpr.runtime_contracts import RuntimeUnavailable

_spec = importlib.util.spec_from_file_location(
    "ocr_feasibility", Path(__file__).resolve().parents[1] / "scripts" / "ocr_feasibility.py")
feasibility = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(feasibility)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    models = tmp_path / "models" / "rapidocr"
    models.mkdir(parents=True)
    pinned = [models / name for name in ("det.onnx", "cls.onnx", "rec.onnx")]
    for path in pinned:
        path.write_bytes(b"pinned")
    (tmp_path / "models" / "trained.onnx").write_bytes(b"trained")
    loaded = []
    monkeypatch.setattr(ocr, "_verify_local_rapidocr_assets", lambda directory: list(pinned))
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime",
                        types.SimpleNamespace(RapidOCR=lambda **kwargs: loaded.append(kwargs)))
    return tmp_path, loaded


def _load(root, **extra):
    return ocr.RapidOcrPlateRecognizer(model_dir="models/rapidocr", repo_root=root, **extra)


def test_trained_recognizer_needs_the_matching_hash(repo):
    root, loaded = repo
    digest = hashlib.sha256(b"trained").hexdigest()
    recognizer = _load(root, rec_model_path="models/trained.onnx", rec_model_sha256=digest)
    assert loaded[-1]["rec_model_path"].endswith("trained.onnx") and recognizer.review_only is True
    for wrong in (None, "0" * 64):
        with pytest.raises(RuntimeUnavailable, match="SHA-256"):
            _load(root, rec_model_path="models/trained.onnx", rec_model_sha256=wrong)


def test_environment_cannot_replace_the_pinned_recognizer(repo, monkeypatch):
    root, loaded = repo
    monkeypatch.setenv("ROADSENSE_ANPR_OCR_RECOGNIZER_WEIGHTS", "models/trained.onnx")
    _load(root)
    assert loaded[-1]["rec_model_path"].endswith("rec.onnx")


def test_ctc_decode_collapses_repeats_and_drops_blanks():
    steps = [1, 1, 0, 1, 2, 2, 0, 3]
    probabilities = np.eye(4)[steps]
    assert feasibility.decode(probabilities, ["A", "B"]) == "AAB "
