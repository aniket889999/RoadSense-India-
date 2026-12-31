"""A6 runner: commands only, nothing is generated or trained."""
import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("train_ocr", ROOT / "scripts" / "train_ocr.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)
CONFIG = yaml.safe_load((ROOT / "configs/training/anpr_rec_ppocrv4_synthetic_v1.yaml").read_text())


def test_a_new_run_starts_from_pretrained_and_a_stopped_run_resumes(tmp_path):
    first = runner.commands(CONFIG, tmp_path, tmp_path / "w.pdparams", tmp_path / "work")
    assert len(first) == 4 and any(a.startswith("Global.pretrained_model=") for a in first[-1][0])

    for name in CONFIG["data"]:
        (tmp_path / "work/data" / name).mkdir(parents=True)
        (tmp_path / "work/data" / name / "card.json").write_text("{}")
    (tmp_path / "work/run").mkdir()
    (tmp_path / "work/run/latest.pdparams").write_bytes(b"")
    (again,) = runner.commands(CONFIG, tmp_path, tmp_path / "w.pdparams", tmp_path / "work")
    assert any(a.startswith("Global.checkpoints=") for a in again[0])
    assert not any(a.startswith("Global.pretrained_model=") for a in again[0])
    assert len({spec["seed"] for spec in CONFIG["data"].values()}) == 3
