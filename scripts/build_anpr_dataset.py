#!/usr/bin/env python
"""Synthetic plates, and checked recognizer training data from an A8a-format sheet.

  synth  write seeded synthetic plate crops and labels
  build  refuse cross-set repeats, then export train and dev crops

Output must be inside data/processed/ or outputs/, which Git ignores.
See docs/anpr/dataset_builder.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _car_eval():
    spec = importlib.util.spec_from_file_location("car_eval_for_builder", Path(__file__).with_name("car_eval.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _new_output(path: Path) -> Path:
    path = (path if path.is_absolute() else ROOT / path).resolve()
    allowed = [(ROOT / "data" / "processed").resolve(), (ROOT / "outputs").resolve()]
    if not any(path != base and path.is_relative_to(base) for base in allowed):
        raise SystemExit("ABORT: --output must be a folder inside data/processed/ or outputs/")
    if path.exists():
        raise SystemExit("ABORT: output exists")
    path.mkdir(parents=True)
    return path


def synth(args) -> int:
    import PIL
    from src.anpr.synthetic import generate_plate

    output = _new_output(args.output)
    (output / "images").mkdir()
    combined = hashlib.sha256()
    lines, layouts = [], []
    for index in range(args.count):
        sample = generate_plate(args.seed, index, args.font)
        relative = f"images/{index:06d}.png"
        sample.image.save(output / relative)
        combined.update(sample.image.tobytes() + sample.text.encode())
        lines.append(f"{relative}\t{sample.text}\n")
        layouts.append(f"{relative}\t{sample.layout}\n")
    (output / "train.tsv").write_text("".join(lines), encoding="utf-8")
    (output / "layouts.tsv").write_text("".join(layouts), encoding="utf-8")
    card = {"kind": "synthetic", "seed": args.seed, "count": args.count, "pillow": PIL.__version__,
            "font": Path(args.font).name if args.font else "Pillow default", "content_sha256": combined.hexdigest()}
    (output / "card.json").write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(card, indent=2))
    return 0


def build(args) -> int:
    from src.anpr.data_builder import Item, export_crops, find_leakage, protected_items
    from src.anpr.dataset import load_manifest

    ce = _car_eval()
    with args.manifest.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    checked = ce.validate_rows(rows, args.images)
    if checked["errors"]:
        print("\n".join(checked["errors"][:50]), file=sys.stderr)
        return 1
    images = ce._by_image(rows)
    items = [Item(path=args.images / name, split=group[0]["set"].strip(), name=name,
                  texts=tuple(ce.reference(r) for r in group if r["readable"].strip() == "yes"),
                  vehicles=tuple(r["vehicle_id"].strip() for r in group if r["vehicle_id"].strip()))
             for name, group in images.items()]
    if args.protected_manifest:
        items += protected_items(args.protected_manifest, args.protected_images, load_manifest)
    problems = find_leakage(items)
    if problems:
        print(f"ABORT: {len(problems)} cross-set repeats", file=sys.stderr)
        print("\n".join(problems[:50]), file=sys.stderr)
        return 1
    output = _new_output(args.output)
    crops = export_crops(images, args.images, output, ce._box, ce.reference)
    card = {"kind": "real", "manifest_sha256": ce.file_sha256(args.manifest), "images": len(images),
            "sets": checked["stats"]["by_set"], "exported_crops": crops, "conditions": checked["stats"]["by_tag"],
            "checked_against_protected_data": bool(args.protected_manifest)}
    (output / "card.json").write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(card, indent=2))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("synth")
    s.add_argument("--count", type=int, required=True)
    s.add_argument("--seed", type=int, required=True)
    s.add_argument("--font", help="optional .ttf or .otf you are licensed to use")
    s.add_argument("--output", type=Path, required=True)
    b = sub.add_parser("build")
    b.add_argument("--manifest", type=Path, required=True)
    b.add_argument("--images", type=Path, required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--protected-manifest", type=Path, help="prepared manifest.jsonl to stay clear of (Witvix)")
    b.add_argument("--protected-images", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build" and bool(args.protected_manifest) != bool(args.protected_images):
        parser.error("--protected-manifest and --protected-images go together")
    return synth(args) if args.command == "synth" else build(args)


if __name__ == "__main__":
    raise SystemExit(main())
