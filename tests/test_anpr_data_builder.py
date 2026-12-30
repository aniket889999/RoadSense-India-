"""Seeded synthesis, cross-set leakage and crop export, on generated fixtures only."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image
import pytest

from src.anpr.data_builder import Item, find_leakage
from src.anpr.synthetic import generate_plate

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_anpr_dataset", REPO / "scripts" / "build_anpr_dataset.py")
build = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = build
_spec.loader.exec_module(build)
ce = build._car_eval()


def picture(path: Path, seed: int, size=(120, 80), **save):
    pixels = np.random.default_rng(seed).integers(0, 255, (8, 12, 3), dtype=np.uint8)
    Image.fromarray(pixels).resize(size, Image.Resampling.BILINEAR).save(path, **save)
    return path


def test_same_seed_gives_same_plates():
    first, again, other = generate_plate(7, 3), generate_plate(7, 3), generate_plate(8, 3)
    assert first.image.tobytes() == again.image.tobytes() and first.text == again.text
    assert other.image.tobytes() != first.image.tobytes()
    assert re.fullmatch(r"[A-Z]{2}\d{2}[A-HJ-NP-Z]{1,3}\d{4}", first.text)


def test_both_layouts_are_generated():
    assert {generate_plate(1, i).layout for i in range(12)} == {"single_line", "two_line"}


def test_leakage_is_found_without_echoing_plates(tmp_path):
    a = picture(tmp_path / "a.png", 1)
    resaved = picture(tmp_path / "b.jpg", 1, size=(240, 160), quality=70)
    different = picture(tmp_path / "c.png", 2)
    items = [Item(a, "train", ("MH12AB1234",), "a.png"), Item(resaved, "cal", (), "b.jpg"),
             Item(different, "dev", ("MH12AB1234",), "c.png", ("V000001",))]
    problems = find_leakage(items)
    assert any(p.startswith("near-identical") for p in problems)
    assert any(p.startswith("same plate") for p in problems)
    assert "MH12AB1234" not in " ".join(problems)
    assert find_leakage([items[0], Item(different, "cal", ("KA01CD5678",), "c.png")]) == []


def _sheet(folder: Path, rows):
    manifest = folder / "m.csv"
    with manifest.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ce.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return manifest


def _row(folder: Path, name: str, seed: int, **overrides):
    picture(folder / name, seed)
    base = {c: "" for c in ce.COLUMNS}
    base.update(image_file=name, image_sha256=hashlib.sha256((folder / name).read_bytes()).hexdigest(),
                target="yes", vehicle_id=f"V00000{seed}", session_id=f"S00000{seed}", set="dev", source="own",
                licence="own", permission="own_vehicle", readable="yes", x1="10", y1="10", x2="90", y2="50",
                labeler_a="AP", label_a=f"MH12AB100{seed}", labeler_b="RK", label_b=f"MH12AB100{seed}",
                blur="none", angle="frontal", lighting="day", plate_layout="single_line", vehicle_type="car")
    return {**base, **overrides}


def test_build_exports_train_and_dev_but_never_calibration(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    rows = [_row(tmp_path, "d.png", 1), _row(tmp_path, "k.png", 2, set="cal"),
            _row(tmp_path, "u.png", 3, readable="no", label_a="", label_b=""),
            _row(tmp_path, "n.png", 4, target="no", vehicle_id="", readable="no_plate",
                 x1="", y1="", x2="", y2="", label_a="", label_b="")]
    manifest = _sheet(tmp_path, rows)
    assert build.main(["build", "--manifest", str(manifest), "--images", str(tmp_path),
                       "--output", "outputs/set"]) == 0
    out = tmp_path / "outputs" / "set"
    assert (out / "dev.tsv").read_text() == "dev/d_0.png\tMH12AB1001\n"
    assert (out / "train.tsv").read_text() == "" and not (out / "cal").exists()
    card = (out / "card.json").read_text()
    assert "MH12AB" not in card and json.loads(card)["checked_against_protected_data"] is False


def test_output_outside_ignored_folders_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    with pytest.raises(SystemExit):
        build.main(["synth", "--count", "1", "--seed", "1", "--output", "docs/x"])
