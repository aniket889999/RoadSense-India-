"""One counting rule: the shared scorer, and both evaluators agreeing on the same fixtures."""
import importlib.util
from pathlib import Path
import sys

import pytest

from src.anpr.evaluation import evaluate_predictions
from src.anpr.scoring import Prediction, Truth, score_image, upper_bound_95
from tests.test_anpr_evaluation import prediction, record

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("car_eval_scoring", REPO / "scripts" / "car_eval.py")
ce = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ce
_spec.loader.exec_module(ce)

A, B, ELSEWHERE = (10, 10, 50, 30), (60, 10, 90, 30), (10, 60, 50, 80)
TEXT_A, TEXT_B = "MH12AB1234", "KA01CD5678"

# name: (truths, predictions, (accepted units, wrong units, duplicates, false detections))
CASES = {
    "two plates read correctly": (
        [(A, TEXT_A), (B, TEXT_B)], [(A, TEXT_A, True), (B, TEXT_B, True)], (2, 0, 0, 0)),
    "accepted correct duplicate is one unit": (
        [(A, TEXT_A)], [(A, TEXT_A, True), (A, TEXT_A, True)], (1, 0, 1, 0)),
    "one wrong accepted duplicate makes the unit wrong": (
        [(A, TEXT_A)], [(A, TEXT_A, True), (A, TEXT_B, True)], (1, 1, 1, 0)),
    "accepted false detection": ([(A, TEXT_A)], [(ELSEWHERE, TEXT_A, True)], (1, 1, 0, 1)),
    "unaccepted false detection": ([(A, TEXT_A)], [(ELSEWHERE, TEXT_A, False)], (0, 0, 0, 1)),
    "negative image": ([], [(A, TEXT_A, True)], (1, 1, 0, 1)),
    "missed plate": ([(A, TEXT_A)], [], (0, 0, 0, 0)),
    "unreadable plate accepted": ([(A, None)], [(A, TEXT_A, True)], (1, 1, 0, 0)),
}


@pytest.mark.parametrize("name", CASES)
def test_shared_scorer(name):
    truths, predictions, expected = CASES[name]
    scored = score_image([Truth(*t) for t in truths], [Prediction(*p) for p in predictions])
    assert (scored.accepted, scored.wrong, sum(map(len, scored.duplicates.values())),
            len(scored.false_detections)) == expected


def _rows(truths):
    base = {"image_file": "a.jpg", "session_id": "S000001", "set": "dev", "blur": "none", "angle": "frontal",
            "lighting": "day", "plate_layout": "single_line", "vehicle_type": "car", "label_a": "",
            "label_b": "", "adjudicated": ""}
    rows = [{**base, "target": "yes" if i == 0 else "no", "readable": "yes" if text else "no",
             "label_a": text or "", "label_b": text or "",
             **dict(zip(ce.BOX, map(str, box)))} for i, (box, text) in enumerate(truths)]
    return rows or [{**base, "target": "no", "readable": "no_plate", **{c: "" for c in ce.BOX}}]


@pytest.mark.parametrize("name", CASES)
def test_own_set_evaluator_counts_like_the_shared_rule(name):
    truths, predictions, expected = CASES[name]
    plates = [{"box": b, "text": t, "candidate": t, "accepted": a} for b, t, a in predictions]
    block = ce.summarize(ce.units_for_image(_rows(truths), plates))["overall"]
    assert (block["accepted"], block["wrong_accepted"], block["duplicate_detections"],
            block["false_detections"]) == expected


@pytest.mark.parametrize("observed", ["MH12AB1234", "MH12AB1235"])
def test_both_evaluators_agree_on_one_plate(observed):
    truth, result = record(), prediction(observed)
    plate = result.plates[0]
    box = (plate.bbox.x1, plate.bbox.y1, plate.bbox.x2, plate.bbox.y2)
    gt = truth.plates[0]
    manifest = evaluate_predictions([truth], {truth.image_id: result})["overall"]
    own = ce.summarize(ce.units_for_image(
        _rows([((gt.bbox.x1, gt.bbox.y1, gt.bbox.x2, gt.bbox.y2), gt.text)]),
        [{"box": box, "text": plate.normalized_text, "candidate": plate.normalized_text,
          "accepted": plate.recognition_status == "READ"}]))["overall"]
    assert (own["accepted"], own["wrong_accepted"], own["ground_truth_plates"]) == (
        manifest["accepted_reads"], manifest["wrong_accepted_reads"], manifest["ground_truth_plates"])


def test_clustered_bound_is_weaker_than_the_per_reading_bound():
    plates = [{"box": b, "text": t, "candidate": t, "accepted": True} for b, t in ((A, TEXT_A), (B, TEXT_B))]
    summary = ce.summarize(ce.units_for_image(_rows([(A, TEXT_A), (B, TEXT_B)]), plates))
    assert summary["clustering"]["per_image"]["accepted"] == 1
    assert summary["weakest_upper_bound_95"] > summary["overall"]["upper_bound_95"]


@pytest.mark.parametrize("errors, n, bound", [(0, 59, 0.05), (0, 149, 0.02), (1, 236, 0.02), (0, 299, 0.01)])
def test_upper_bound_matches_the_planned_sample_sizes(errors, n, bound):
    assert upper_bound_95(errors, n) < bound <= upper_bound_95(errors, n - 1)
