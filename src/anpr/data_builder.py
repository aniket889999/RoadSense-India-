"""Duplicate and leakage checks, and recognizer training crops, for A8a-format sheets.

A plate, vehicle or near-identical image may appear in only one set. Calibration and shift
images are checked but never exported. Messages and the dataset card hold no plate strings.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

import numpy as np
from PIL import Image, ImageOps

from src.anpr.validation import normalize_plate_text

EXPORTED_SETS = ("train", "dev")
NEAR_DISTANCE = 4  # differing bits of 64 in the difference hash


class LeakageError(ValueError):
    """Data from one set also appears in another."""


@dataclass(frozen=True)
class Item:
    """One image with its set and the normalised plate strings readable on it."""

    path: Path
    split: str
    texts: tuple[str, ...]
    name: str
    vehicles: tuple[str, ...] = ()


def image_hashes(path: Path) -> tuple[str, int]:
    """(sha256 of the file, 64-bit difference hash of the upright picture)."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with Image.open(path) as source:
        small = ImageOps.exif_transpose(source).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = np.asarray(small, dtype=np.int16)
    bits = (pixels[:, 1:] > pixels[:, :-1]).flatten()
    return digest, int.from_bytes(np.packbits(bits).tobytes(), "big")


def find_leakage(items: Sequence[Item], near_distance: int = NEAR_DISTANCE) -> list[str]:
    """Every cross-set repeat, by exact file, near-identical picture, plate text or vehicle ID."""
    problems: list[str] = []
    hashes = [image_hashes(item.path) for item in items]
    seen: dict[tuple[str, str], Item] = {}
    for item, (digest, _) in zip(items, hashes):
        keys = [("same file", digest)]
        keys += [("same plate", text) for text in item.texts]
        keys += [("same vehicle", vehicle) for vehicle in item.vehicles]
        for key in keys:
            other = seen.setdefault(key, item)
            if other.split != item.split:
                problems.append(f"{key[0]}: {other.split}/{other.name} and {item.split}/{item.name}")

    perceptual = np.array([h for _, h in hashes], dtype=np.uint64)
    splits = np.array([item.split for item in items])
    for index, item in enumerate(items):
        if item.split == "train":
            continue  # every other set is compared against all images, which covers train
        distance = np.bitwise_count(perceptual ^ perceptual[index])
        for other in np.flatnonzero((distance <= near_distance) & (splits != item.split)):
            if hashes[other][0] != hashes[index][0]:  # exact copies are reported above
                problems.append(f"near-identical: {item.split}/{item.name} and "
                                f"{items[other].split}/{items[other].name}")
    return sorted(set(problems))


def export_crops(rows_by_image: dict[str, list[dict]], image_dir: Path, output: Path, box_of, reference) -> dict[str, int]:
    """Write ``<set>/<stem>_<name hash>_<n>.png`` and ``<set>.tsv`` (path, label) for readable train/dev plates.

    The hash of the sheet's image name keeps a/car.jpg, b/car.jpg and a/car.png apart.
    """
    lines: dict[str, list[str]] = {split: [] for split in EXPORTED_SETS}
    layouts: list[str] = []
    for name, rows in sorted(rows_by_image.items()):
        split = rows[0]["set"].strip()
        if split not in EXPORTED_SETS:
            continue
        readable = [r for r in rows if r["readable"].strip() == "yes"]
        if not readable:
            continue
        with Image.open(image_dir / name) as source:
            upright = ImageOps.exif_transpose(source).convert("RGB")
        stem = f"{Path(name).stem}_{hashlib.sha256(name.encode()).hexdigest()[:8]}"
        for number, row in enumerate(readable):
            box = box_of(row)
            if box[2] > upright.width or box[3] > upright.height:
                raise ValueError(f"{name}: a plate box is outside the image")
            relative = f"{split}/{stem}_{number}.png"
            (output / split).mkdir(parents=True, exist_ok=True)
            upright.crop(tuple(int(round(v)) for v in box)).save(output / relative)
            lines[split].append(f"{relative}\t{reference(row)}")
            layouts.append(f"{relative}\t{(row.get('plate_layout') or '').strip() or 'unknown'}\n")
    for split, entries in lines.items():
        (output / f"{split}.tsv").write_text("".join(f"{e}\n" for e in entries), encoding="utf-8")
    (output / "layouts.tsv").write_text("".join(layouts), encoding="utf-8")
    return {split: len(entries) for split, entries in lines.items()}


def protected_items(manifest: Path, image_root: Path, load_manifest) -> list[Item]:
    """Images of an existing prepared dataset (Witvix), so new data cannot repeat them."""
    items = []
    for record in load_manifest(manifest, prepared=True):
        split = {"train": "train", "val": "dev", "test": "witvix-test"}[record.split]
        items.append(Item(path=image_root / record.image_path, split=split, name=record.image_id,
                          texts=tuple(normalize_plate_text(p.text) for p in record.plates)))
    return items
