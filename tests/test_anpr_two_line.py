"""Two-line split: only with a clear gap, opt-in, and the whole-crop read is kept."""
import cv2
import numpy as np

from src.anpr import ocr
from src.anpr.runtime_contracts import OcrRead
from src.anpr.two_line import find_row_cut, split_rows


def plate(lines, size=(200, 340), ink=0, paper=255):
    image = np.full((*size, 3), paper, dtype=np.uint8)
    for number, text in enumerate(lines):
        y = int(size[0] * (number + 0.75) / len(lines))
        cv2.putText(image, text, (int(size[1] * 0.22), y), cv2.FONT_HERSHEY_SIMPLEX, 2, (ink,) * 3, 5)
    return image


def test_gap_found_only_on_a_clear_two_line_crop():
    for colours in ({"ink": 0, "paper": 255}, {"ink": 255, "paper": 20}):
        cut = find_row_cut(plate(["MH 12", "AB 1234"], **colours))
        assert 0.38 <= cut <= 0.57  # inside the blank band between the drawn rows
    assert find_row_cut(plate(["MH12AB1234"])) is None               # one row, tall crop
    assert find_row_cut(plate(["MH12AB1234"], size=(80, 340))) is None  # wide single-line crop
    assert find_row_cut(np.full((200, 340, 3), 128, np.uint8)) is None  # nothing to read


def test_rows_are_copies_and_the_input_is_unchanged():
    image = plate(["MH 12", "AB 1234"])
    before = image.copy()
    top, bottom = split_rows(image, find_row_cut(image))
    top[:] = 0
    assert np.array_equal(image, before) and top.shape[0] + bottom.shape[0] >= image.shape[0]


def reader(split, answers):
    instance = object.__new__(ocr.RapidOcrPlateRecognizer)
    instance.crop_view, instance.review_only, instance.split_two_line = "original_bgr", True, split
    queue = iter(answers)
    instance._run_rapidocr_on_view = instance._read_row = lambda view: OcrRead(raw_text=next(queue), confidence=0.9)
    return instance


def test_split_is_opt_in_keeps_the_whole_read_and_falls_back():
    image = plate(["MH 12", "AB 1234"])
    off = reader(False, ["whole"]).recognize(image)
    assert (off.raw_text, off.whole_crop_raw_text) == ("whole", None)
    on = reader(True, ["whole", "MH 12", "AB 1234"]).recognize(image)
    assert (on.raw_text, on.whole_crop_raw_text) == ("MH 12 AB 1234", "whole")
    assert on.review_only and on.confidence is None
    weak = reader(True, ["whole", "MH 12", ""]).recognize(image)
    assert (weak.raw_text, weak.whole_crop_raw_text) == ("whole", None)


def test_a_row_is_recognised_without_text_detection():
    instance = object.__new__(ocr.RapidOcrPlateRecognizer)
    calls = []
    instance._engine = lambda image, **options: (calls.append(options) or [["MH12", 0.8]], 0.0)
    assert instance._read_row(np.zeros((40, 120, 3), np.uint8)).raw_text == "MH12"
    assert calls == [{"use_det": False, "use_cls": False, "use_rec": True}]
