#!/usr/bin/env python
"""Compare plate recognizers on the same crops, through the app's own reader.

The first --model is the baseline. Each later model is paired with it crop by crop (McNemar).
The report holds counts and hashes only, never plate text. Only synthetic sets, or a dev set with
the owner's approval, are accepted; calibration, shift and held-out sets are refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from math import comb
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.anpr.evaluation import character_edit_distance  # noqa: E402
from src.anpr.validation import derive_candidate_text, normalize_plate_text  # noqa: E402

PROTECTED = {"cal", "calibration", "shift", "challenging", "test", "heldout", "held-out", "witvix-test"}
PINNED_RECOGNIZER = "ch_PP-OCRv4_rec_infer.onnx"


def data_kind(labels: Path, dev_approved: bool) -> str:
    """Refuse anything that is not clearly synthetic or an approved dev set."""
    parts = {part.lower() for part in (*labels.resolve().parent.parts[-3:], labels.stem)}
    if parts & PROTECTED:
        raise ValueError(f"refusing a protected set: {sorted(parts & PROTECTED)}")
    card = labels.parent / "card.json"
    if labels.name == "train.tsv" and card.is_file() and json.loads(card.read_text()).get("kind") == "synthetic":
        return "synthetic"
    if labels.name == "dev.tsv":
        if not dev_approved:
            raise ValueError("a dev set holds real plates: pass --owner-approved-dev once the owner allows it")
        return "dev"
    raise ValueError("expected a synthetic train.tsv (with its card.json) or a dev.tsv")


def read_labels(labels: Path) -> list[tuple[Path, str, str]]:
    """(image, reference, layout) per crop; layout comes from layouts.tsv when present."""
    folder = labels.parent.resolve()
    table = folder / "layouts.tsv"
    layouts = dict(line.split("\t") for line in table.read_text().splitlines()) if table.is_file() else {}
    rows = []
    for line in labels.read_text(encoding="utf-8").splitlines():
        name, reference = line.split("\t")
        image = (folder / name).resolve()
        if not image.is_relative_to(folder):
            raise ValueError("a label points outside its folder")
        rows.append((image, normalize_plate_text(reference), layouts.get(name, "unknown")))
    if not rows or any(not reference for _, reference, _ in rows):
        raise ValueError("the label file needs at least one crop and no empty references")
    return rows


def cleaned(raw: str) -> str:
    normalized = normalize_plate_text(raw)
    return derive_candidate_text(normalized)[0] or normalized


def scores(references: list[str], reads: list[str]) -> dict:
    exact = sum(a == b for a, b in zip(references, reads))
    edits = sum(character_edit_distance(a, b) for a, b in zip(references, reads))
    return {"crops": len(references), "exact": exact, "exact_match": exact / len(references),
            "cer": edits / sum(map(len, references))}


def mcnemar(baseline: list[bool], other: list[bool]) -> dict:
    """Exact two-sided McNemar test on the crops where only one of the two is right."""
    only_base = sum(a and not b for a, b in zip(baseline, other))
    only_other = sum(b and not a for a, b in zip(baseline, other))
    n, k = only_base + only_other, min(only_base, only_other)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n) if n else 1.0
    return {"only_baseline_right": only_base, "only_this_model_right": only_other, "p_value": p}


def count_passes(reader) -> list[int]:
    """Count whole-crop and row reads, for readers that expose them."""
    calls = []
    for method in ("_run_rapidocr_on_view", "_read_row"):
        inner = getattr(reader, method, None)
        if inner is None:
            continue
        calls = calls or [0]

        def counted(view, inner=inner):
            calls[0] += 1
            return inner(view)

        setattr(reader, method, counted)
    return calls


def compare(rows: list, readers: dict, load) -> dict:
    """readers: name -> object with recognize(image).raw_text. The first name is the baseline."""
    images = [load(path) for path, _, _ in rows]
    references = [reference for _, reference, _ in rows]
    layouts = sorted({layout for _, _, layout in rows})
    models, right = {}, {}
    passes = {name: count_passes(reader) for name, reader in readers.items()}
    for reader in readers.values():
        reader.recognize(images[0])  # warm-up, not timed
    for counter in passes.values():
        counter[:] = [0] * len(counter)
    raw, seconds = {name: [] for name in readers}, {name: [] for name in readers}
    splits = dict.fromkeys(readers, 0)
    # Readers take turns on each crop, so a busy machine slows all of them alike.
    for image in images:
        for name, reader in readers.items():
            started = time.perf_counter()
            read = reader.recognize(image)
            seconds[name].append(time.perf_counter() - started)
            raw[name].append(read.raw_text)
            splits[name] += getattr(read, "whole_crop_raw_text", None) is not None
    for name in readers:
        texts = {"raw": [normalize_plate_text(t) for t in raw[name]], "cleaned": [cleaned(t) for t in raw[name]]}
        models[name] = {"median_ms_per_crop": round(1000 * statistics.median(seconds[name]), 2),
                        "mean_ms_per_crop": round(1000 * statistics.fmean(seconds[name]), 2),
                        "crops_read_by_rows": splits[name],
                        "reader_passes_per_crop": round(passes[name][0] / len(images), 2) if passes[name] else None,
                        "empty_reads": sum(not t for t in texts["raw"])}
        for kind, reads in texts.items():
            right[name, kind] = [a == b for a, b in zip(references, reads)]
            models[name][kind] = scores(references, reads)
            models[name][kind]["by_layout"] = {
                layout: scores(*zip(*[(a, b) for a, b, (_, _, own) in zip(references, reads, rows) if own == layout]))
                for layout in layouts}
    baseline, *others = readers
    def pick(values, layout):
        return [v for v, (_, _, own) in zip(values, rows) if own == layout]

    paired = {name: {kind: {**mcnemar(right[baseline, kind], right[name, kind]),
                            "by_layout": {layout: mcnemar(pick(right[baseline, kind], layout),
                                                          pick(right[name, kind], layout)) for layout in layouts}}
                     for kind in ("raw", "cleaned")}
              for name in others}
    return {"baseline": baseline, "models": models, "paired_with_baseline": paired}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels", type=Path, required=True, help="synthetic train.tsv, or dev.tsv")
    parser.add_argument("--model", action="append", required=True,
                        help="NAME=pinned or NAME=models/... (trained ONNX), optionally +split; first is the baseline")
    parser.add_argument("--model-dir", default="models/rapidocr")
    parser.add_argument("--output", type=Path, required=True, help="new .json under outputs/")
    parser.add_argument("--owner-approved-dev", action="store_true")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "outputs") or output.exists():
        parser.error("--output must be a new file under outputs/")
    try:
        kind = data_kind(args.labels, args.owner_approved_dev)
        rows = read_labels(args.labels)
    except ValueError as error:
        parser.error(str(error))
    specs = dict(item.split("=", 1) for item in args.model)
    if len(specs) != len(args.model) or len(specs) < 2:
        parser.error("give at least two models with different names")

    import cv2
    from src.anpr.ocr import RapidOcrPlateRecognizer

    readers, files = {}, {}
    for name, spec in specs.items():
        spec, _, option = spec.partition("+")
        if option not in ("", "split"):
            parser.error("the only option is +split")
        extra = {"split_two_line": option == "split"}
        path = ROOT / args.model_dir / PINNED_RECOGNIZER if spec == "pinned" else ROOT / spec
        if spec != "pinned":
            extra |= {"rec_model_path": spec, "rec_model_sha256": sha256(path)}
        readers[name] = RapidOcrPlateRecognizer(model_dir=args.model_dir, repo_root=ROOT, **extra)
        files[name] = {"sha256": sha256(path), "megabytes": round(path.stat().st_size / 1e6, 2)}

    report = compare(rows, readers, lambda path: cv2.imread(str(path)))
    for name in specs:
        report["models"][name].update(files[name])
    crops = hashlib.sha256("".join(sha256(path) for path, _, _ in rows).encode()).hexdigest()
    report = {"data_kind": kind, "note": "synthetic figures are never real-world accuracy" if kind == "synthetic"
              else "p-values assume independent crops; several crops of one vehicle are not",
              "labels_sha256": sha256(args.labels), "crops_sha256": crops, "opencv": cv2.__version__, **report}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
