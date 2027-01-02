"""Paired reader comparison, with fake readers and made-up plate strings."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("compare_readers", ROOT / "scripts" / "compare_readers.py")
compare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compare)


class Reader:
    def __init__(self, answers):
        self.answers = answers

    def recognize(self, image):
        return SimpleNamespace(raw_text=self.answers[image])


def test_mcnemar_is_the_exact_two_sided_test():
    assert compare.mcnemar([True] * 5, [False] * 5)["p_value"] == pytest.approx(0.0625)
    assert compare.mcnemar([True, False], [True, False])["p_value"] == 1.0
    result = compare.mcnemar([False] * 8 + [True], [True] * 8 + [False])
    assert (result["only_this_model_right"], result["only_baseline_right"]) == (8, 1)
    assert result["p_value"] == pytest.approx(20 / 512)


def test_paired_scores_by_layout_and_without_plate_text():
    rows = [(Path("a"), "MH12AB1234", "single_line"), (Path("b"), "KA01CD5678", "two_line")]
    readers = {"old": Reader({"a": "MH 12 AB 1234", "b": ""}), "new": Reader({"a": "MH12AB1234", "b": "KA01CD5678"})}
    report = compare.compare(rows, readers, lambda path: path.name)
    assert report["models"]["old"]["raw"]["exact"] == 1 and report["models"]["old"]["empty_reads"] == 1
    assert report["models"]["old"]["raw"]["cer"] == 0.5
    assert report["models"]["old"]["raw"]["by_layout"]["two_line"]["exact"] == 0
    assert report["paired_with_baseline"]["new"]["raw"]["only_this_model_right"] == 1
    assert "MH12" not in json.dumps(report) and "KA01" not in json.dumps(report)


def labelled(folder: Path, name: str, kind=None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("x.png\tMH12AB1234\n")
    if kind:
        (folder / "card.json").write_text(json.dumps({"kind": kind}))
    return folder / name


def test_only_synthetic_or_approved_dev_sets_are_read(tmp_path):
    assert compare.data_kind(labelled(tmp_path / "s", "train.tsv", "synthetic"), False) == "synthetic"
    dev = labelled(tmp_path / "d", "dev.tsv")
    assert compare.data_kind(dev, True) == "dev"
    for refused, approved in ((dev, False), (labelled(tmp_path / "real", "train.tsv"), True),
                              (labelled(tmp_path / "cal", "dev.tsv"), True),
                              (labelled(tmp_path / "test" / "x", "dev.tsv"), True),
                              (labelled(tmp_path / "s2", "cal.tsv", "synthetic"), True)):
        with pytest.raises(ValueError):
            compare.data_kind(refused, approved)


def test_labels_cannot_point_outside_their_folder(tmp_path):
    labels = labelled(tmp_path / "s", "train.tsv", "synthetic")
    labels.write_text("../secret.png\tMH12AB1234\n")
    with pytest.raises(ValueError, match="outside"):
        compare.read_labels(labels)
