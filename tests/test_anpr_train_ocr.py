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


_finish_spec = importlib.util.spec_from_file_location("finish_ocr_run", ROOT / "scripts" / "finish_ocr_run.py")
finish = importlib.util.module_from_spec(_finish_spec)
_finish_spec.loader.exec_module(finish)


def test_training_log_metrics_and_runtime_estimate():
    line = ("ppocr INFO: epoch: [2/3], global_step: 9, lr: 0.000050, acc: 0.250000, norm_edit_dis: 0.500000, "
            "CTCLoss: 1.0, NRTRLoss: 2.0, loss: 3.500000, avg_samples: 8, ips: 1000.0 samples/s\n"
            "ppocr INFO: cur metric, acc: 0.5, norm_edit_dis: 0.75, fps: 9\n")
    steps, evals = finish.parse_log(line)
    assert steps[0]["epoch"] == 2 and steps[0]["loss"] == 3.5 and evals == [{"acc": 0.5, "norm_edit_dis": 0.75}]
    assert finish.estimate_hours(steps, 200_000, 18) == 1.0
    assert finish.text_metrics([("AB12", "AB 12"), ("CD34", "CD35")]) == {"samples": 2, "exact_match": 0.5, "cer": 0.125}


def test_time_limit_stops_and_reports_it(tmp_path):
    import sys
    import time

    assert runner.execute([sys.executable, "-c", "pass"], tmp_path, None) is True
    assert runner.execute([sys.executable, "-c", "import time; time.sleep(30)"], tmp_path, time.monotonic()) is False
