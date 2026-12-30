"""One counting rule for every ANPR evaluator (docs/anpr/evaluation_protocol.md).

The unit is one ground-truth plate. Predictions are matched to plates by box overlap only,
never by text. Extra overlapping detections of a matched plate are duplicates of that unit.
An accepted detection that overlaps no plate is its own, wrong, unit.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import comb
from typing import Optional, Sequence

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Truth:
    box: Box
    text: Optional[str]  # normalised label; None means the plate cannot be read


@dataclass(frozen=True)
class Prediction:
    box: Box
    text: str  # normalised as-read text; the only value that can be accepted
    accepted: bool


@dataclass(frozen=True)
class ImageScore:
    matches: dict[int, int]                 # truth index -> primary prediction index
    duplicates: dict[int, tuple[int, ...]]  # truth index -> extra prediction indices
    false_detections: tuple[int, ...]
    accepted_truths: tuple[int, ...]
    wrong_truths: tuple[int, ...]           # accepted and wrong
    accepted_false: tuple[int, ...]

    @property
    def accepted(self) -> int:
        return len(self.accepted_truths) + len(self.accepted_false)

    @property
    def wrong(self) -> int:
        return len(self.wrong_truths) + len(self.accepted_false)


def iou(left: Box, right: Box) -> float:
    width = max(0.0, min(left[2], right[2]) - max(left[0], right[0]))
    height = max(0.0, min(left[3], right[3]) - max(left[1], right[1]))
    intersection = width * height
    union = ((left[2] - left[0]) * (left[3] - left[1])
             + (right[2] - right[0]) * (right[3] - right[1]) - intersection)
    return intersection / union if union > 0 else 0.0


def score_image(truths: Sequence[Truth], predictions: Sequence[Prediction],
                threshold: float = 0.5) -> ImageScore:
    pairs = sorted((-iou(t.box, p.box), ti, pi)
                   for ti, t in enumerate(truths) for pi, p in enumerate(predictions)
                   if iou(t.box, p.box) >= threshold)
    matches: dict[int, int] = {}
    used: set[int] = set()
    for _, ti, pi in pairs:
        if ti not in matches and pi not in used:
            matches[ti] = pi
            used.add(pi)
    duplicates: dict[int, list[int]] = {}
    for _, ti, pi in pairs:  # best overlap first
        if pi not in used and ti in matches:
            duplicates.setdefault(ti, []).append(pi)
            used.add(pi)
    false = tuple(i for i in range(len(predictions)) if i not in used)

    accepted, wrong = [], []
    for ti, primary in matches.items():
        members = [predictions[i] for i in (primary, *duplicates.get(ti, ()))]
        chosen = [m for m in members if m.accepted]
        if not chosen:
            continue
        accepted.append(ti)
        if truths[ti].text is None or any(m.text != truths[ti].text for m in chosen):
            wrong.append(ti)
    return ImageScore(
        matches=matches,
        duplicates={k: tuple(v) for k, v in duplicates.items()},
        false_detections=false,
        accepted_truths=tuple(sorted(accepted)),
        wrong_truths=tuple(sorted(wrong)),
        accepted_false=tuple(i for i in false if predictions[i].accepted),
    )


def upper_bound_95(errors: int, n: int) -> Optional[float]:
    """One-sided 95% Clopper-Pearson upper bound on a binomial rate (bisection, no SciPy)."""
    if n <= 0:
        return None
    if errors >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if sum(comb(n, k) * mid ** k * (1 - mid) ** (n - k) for k in range(errors + 1)) > 0.05:
            lo = mid
        else:
            hi = mid
    return hi
