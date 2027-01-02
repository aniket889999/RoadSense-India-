"""Own evaluation set: sheet checks, set leakage, refusal to run unfrozen."""
import csv
import hashlib
import importlib.util
from pathlib import Path
import sys

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("car_eval", REPO / "scripts" / "car_eval.py")
ce = importlib.util.module_from_spec(_spec)
sys.modules["car_eval"] = ce
_spec.loader.exec_module(ce)


def row(**overrides):
    base = {"image_file": "a.jpg", "image_sha256": hashlib.sha256(b"a").hexdigest(), "target": "yes",
            "vehicle_id": "V0000A1", "session_id": "S0000A1", "set": "dev", "source": "own", "licence": "own",
            "permission": "own_vehicle", "readable": "yes", "x1": "10", "y1": "10", "x2": "50", "y2": "30",
            "labeler_a": "AP", "label_a": "MH12AB1234", "labeler_b": "RK", "label_b": "mh 12 ab 1234",
            "adjudicated": "", "blur": "none", "angle": "frontal", "lighting": "day",
            "plate_layout": "single_line", "vehicle_type": "car", "notes": ""}
    return {**base, **overrides}


@pytest.fixture
def images(tmp_path):
    for name in ("a", "b"):
        (tmp_path / f"{name}.jpg").write_bytes(name.encode())
    return tmp_path


def second(**overrides):
    return row(**{"image_file": "b.jpg", "image_sha256": hashlib.sha256(b"b").hexdigest(), **overrides})


def test_valid_double_labelled_row(images):
    checked = ce.validate_rows([row()], images)
    assert checked["errors"] == [] and checked["stats"]["labeler_agreement"] == 1.0


def test_negative_and_unreadable_rows_are_valid(images):
    rows = [row(readable="no", label_a="", label_b=""),
            second(target="no", vehicle_id="", session_id="S0000A2", readable="no_plate",
                   x1="", y1="", x2="", y2="", label_a="", label_b="")]
    assert ce.validate_rows(rows, images)["errors"] == []


def test_validation_errors_never_echo_plate_strings(images):
    bad = [row(label_b="MH12AB1284"),
           row(labeler_b="AP"),
           row(image_file="../x.jpg", permission="found_online", blur="very", vehicle_id="MH12AB1234")]
    joined = " ".join(ce.validate_rows(bad, images)["errors"])
    for expected in ("adjudicated text is required", "different people", "listed twice", "permission",
                     "blur", "plain", "random code"):
        assert expected in joined
    assert "MH12AB" not in joined


@pytest.mark.parametrize("other, message", [
    (dict(set="cal"), "more than one set"),
    (dict(set="dev", image_sha256=None), "empty or wrong"),
])
def test_leakage_and_hash_problems_are_refused(images, other, message):
    if other.get("image_sha256", "") is None:
        other["image_sha256"] = ""
    errors = ce.validate_rows([row(), second(**other)], images)["errors"]
    assert any(message in e for e in errors)


def test_one_calibration_image_per_vehicle(images):
    errors = ce.validate_rows([row(set="cal"), second(set="cal")], images)["errors"]
    assert any("more than one calibration image" in e for e in errors)


def test_single_label_is_allowed_for_training_only(images):
    single = dict(labeler_b="", label_b="", vehicle_id="", session_id="")
    assert ce.validate_rows([row(set="train", **single)], images)["errors"] == []
    assert ce.validate_rows([row(set="dev", **single)], images)["errors"]


def test_reference_prefers_adjudication():
    assert ce.reference(row(label_b="MH12AB1284", adjudicated="MH12AB1234")) == "MH12AB1234"


def test_calibration_refuses_without_frozen_confirmation(images, capsys):
    manifest = images / "m.csv"
    with manifest.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ce.COLUMNS)
        writer.writeheader()
        writer.writerow(row(set="cal"))
    code = ce.main(["evaluate", "--manifest", str(manifest), "--images", str(images), "--set", "cal",
                    "--output", "outputs/never.json"])
    assert code == 1 and "frozen" in capsys.readouterr().err


def test_template_hash_and_ids(images, capsys):
    template = images / "manifest.csv"
    assert ce.main(["template", "--output", str(template)]) == 0
    assert template.read_text().strip().split(",") == list(ce.COLUMNS)
    with template.open("a", newline="") as handle:
        csv.DictWriter(handle, fieldnames=ce.COLUMNS).writerow(row(image_sha256=""))
    hashed = images / "hashed.csv"
    assert ce.main(["hash", "--manifest", str(template), "--images", str(images), "--output", str(hashed)]) == 0
    assert ce.main(["validate", "--manifest", str(hashed), "--images", str(images)]) == 0
    capsys.readouterr()
    ce.main(["new-ids", "--vehicles", "2", "--sessions", "1"])
    ids = capsys.readouterr().out.split()
    assert [bool(ce.VEHICLE_ID.fullmatch(i)) for i in ids] == [True, True, False]
    assert ce.SESSION_ID.fullmatch(ids[2])
