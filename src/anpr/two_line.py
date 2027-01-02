"""Find the gap between the two rows of a two-line plate, or say there is no clear one.

Looks at how much left-to-right contrast each pixel row has: character strokes give a lot, the gap
between two rows very little. Works for dark-on-light and light-on-dark. It does not read text.
"""
from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

MAX_ASPECT = 2.6          # width / height; Indian two-line plates are about 1.7 to 2.0
GAP_TO_TEXT = 0.5         # the gap must have at most this share of the weaker row's contrast
MIN_TEXT_CONTRAST = 4.0   # grey levels; below this there is no readable row


def find_row_cut(plate_bgr: np.ndarray) -> Optional[float]:
    """Height of the gap as a fraction of the crop, or None when the evidence is weak."""
    height, width = plate_bgr.shape[:2]
    if height < 24 or width / height > MAX_ASPECT:
        return None
    gray = plate_bgr if plate_bgr.ndim == 2 else cv2.cvtColor(plate_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (max(2, round(width * 100 / height)), 100), interpolation=cv2.INTER_AREA)
    # Leave out the left strip ("IND", emblem) and the frame on the right.
    region = gray[:, int(gray.shape[1] * 0.18):int(gray.shape[1] * 0.94)].astype(np.float32)
    if region.shape[1] < 8:
        return None
    profile = np.convolve(np.abs(np.diff(region, axis=1)).mean(axis=1), np.ones(5) / 5, mode="same")
    cut = 35 + int(np.argmin(profile[35:66]))
    weaker_row = min(profile[10:cut].max(), profile[cut:90].max())
    if weaker_row < MIN_TEXT_CONTRAST or profile[cut] > GAP_TO_TEXT * weaker_row:
        return None
    return cut / 100


def split_rows(plate_bgr: np.ndarray, cut: float) -> tuple[np.ndarray, np.ndarray]:
    """Copies of the upper and lower row, overlapping slightly so no stroke is lost."""
    height = plate_bgr.shape[0]
    line, margin = round(cut * height), max(1, round(0.02 * height))
    return plate_bgr[: line + margin].copy(), plate_bgr[max(0, line - margin):].copy()
