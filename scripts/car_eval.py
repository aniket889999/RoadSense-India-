"""Own evaluation set: sheet template, checks and scoring under the written protocol.

  template  write an empty sheet (one row per plate)
  new-ids   print random vehicle and session codes
  hash      write a copy of the sheet with image hashes filled in
  validate  check permissions, sets, IDs, boxes, double labels and hashes
  evaluate  run the pipeline on one set and count by docs/anpr/evaluation_protocol.md

The sheet and images contain real plates: keep them in a Git-ignored folder such as
``data/raw/car_eval_v1/``. See docs/anpr/collection_kit.md.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

COLUMNS = ("image_file", "image_sha256", "target", "vehicle_id", "session_id", "set", "source", "licence",
           "permission", "readable", "x1", "y1", "x2", "y2", "labeler_a", "label_a", "labeler_b", "label_b",
           "adjudicated", "blur", "angle", "lighting", "plate_layout", "vehicle_type", "notes")
VOCAB = {
    "target": {"yes", "no"},
    "set": {"train", "dev", "cal", "shift"},
    "permission": {"own_vehicle", "owner_consent", "public_permitted"},
    "readable": {"yes", "no", "no_plate"},
    "blur": {"none", "mild", "strong"},
    "angle": {"frontal", "oblique_lt30", "oblique_ge30"},
    "lighting": {"day", "night", "glare", "shade"},
    "plate_layout": {"single_line", "two_line"},
    "vehicle_type": {"car", "suv", "commercial", "motorcycle", "other"},
}
TAGS = ("blur", "angle", "lighting", "plate_layout", "vehicle_type")
BOX = ("x1", "y1", "x2", "y2")
IMAGE_FIELDS = ("image_sha256", "set", "session_id", "source", "licence", "permission")
VEHICLE_ID = re.compile(r"V[0-9A-F]{6}")
SESSION_ID = re.compile(r"S[0-9A-F]{6}")
MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def norm(text: str) -> str:
    from src.anpr.validation import normalize_plate_text
    return normalize_plate_text(text or "")


def new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(3).upper()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _box(row: Dict[str, str]):
    try:
        x1, y1, x2, y2 = (float(row[c]) for c in BOX)
    except ValueError:
        return None
    return (x1, y1, x2, y2) if 0 <= x1 < x2 < float("inf") and 0 <= y1 < y2 < float("inf") else None


def _by_image(rows: Sequence[Dict[str, str]]) -> Dict[str, List[Dict[str, str]]]:
    images: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        images.setdefault(row["image_file"].strip(), []).append(row)
    return images


def validate_rows(rows: List[Dict[str, str]], image_dir: Path) -> dict:
    """Return {'errors': [...], 'stats': {...}}; errors are row-level, never plate strings."""
    errors: List[str] = []
    agree = disagree = 0
    hashes: Dict[str, str] = {}
    boxes = set()
    for i, row in enumerate(rows, start=2):  # CSV line numbers
        where = f"line {i}"
        missing = [c for c in COLUMNS if row.get(c) is None]
        if missing:
            errors.append(f"{where}: missing columns {missing}")
            continue
        for field, allowed in VOCAB.items():
            if row[field].strip() not in allowed:
                errors.append(f"{where}: {field} must be one of {sorted(allowed)}")
        readable = row["readable"].strip()

        name = row["image_file"].strip()
        if not name or Path(name).name != name or Path(name).suffix.lower() not in MEDIA:
            errors.append(f"{where}: image_file must be a plain .jpg/.jpeg/.png file name")
        elif not (image_dir / name).is_file():
            errors.append(f"{where}: image file not found")
        else:
            if name not in hashes:
                hashes[name] = file_sha256(image_dir / name)
            if row["image_sha256"].strip() != hashes[name]:
                errors.append(f"{where}: image_sha256 is empty or wrong; run the hash command")

        # Training rows may carry one publisher label and no IDs; evaluation sets may not.
        training = row["set"].strip() == "train"
        vehicle = row["vehicle_id"].strip()
        if (vehicle or (readable != "no_plate" and not training)) and not VEHICLE_ID.fullmatch(vehicle):
            errors.append(f"{where}: vehicle_id must be a random code from new-ids")
        session = row["session_id"].strip()
        if (session or not training) and not SESSION_ID.fullmatch(session):
            errors.append(f"{where}: session_id must be a random code from new-ids")
        if not row["source"].strip() or not row["licence"].strip():
            errors.append(f"{where}: source and licence are required")

        if readable == "no_plate":
            if any(row[c].strip() for c in BOX):
                errors.append(f"{where}: a no_plate row has no box")
        elif _box(row) is None:
            errors.append(f"{where}: box corners x1,y1,x2,y2 are required")
        elif (name, _box(row)) in boxes:
            errors.append(f"{where}: the same plate box is listed twice")
        else:
            boxes.add((name, _box(row)))

        second = row["labeler_b"].strip()
        if not row["labeler_a"].strip() or (not second and not training):
            errors.append(f"{where}: both labeler ids are required")
        elif row["labeler_a"].strip() == second:
            errors.append(f"{where}: the two labels must come from different people")
        a, b, final = norm(row["label_a"]), norm(row["label_b"]), norm(row["adjudicated"])
        if readable != "yes":
            if a or b or final:
                errors.append(f"{where}: labels must be empty unless readable is yes")
            continue
        if training and not second:
            if not a or b or final:
                errors.append(f"{where}: a single-label training row has label_a only")
        elif not a or not b:
            errors.append(f"{where}: both independent labels are required")
        elif a == b:
            agree += 1
            if final and final != a:
                errors.append(f"{where}: adjudicated text differs from two agreeing labels")
        else:
            disagree += 1
            if not final:
                errors.append(f"{where}: labels disagree; adjudicated text is required")

    if not errors:
        errors.extend(_set_errors(rows))
    total = agree + disagree
    return {"errors": errors, "stats": {
        "images": len({r.get("image_file") for r in rows}), "rows": len(rows), "double_labelled": total,
        "labeler_agreement": agree / total if total else None, "needed_adjudication": disagree,
        "by_set": dict(sorted(Counter((r.get("set") or "").strip() for r in rows).items())),
        "by_tag": {t: dict(sorted(Counter((r.get(t) or "").strip() for r in rows).items())) for t in TAGS},
    }}


def _set_errors(rows: Sequence[Dict[str, str]]) -> List[str]:
    """Rules across rows: one description per image, and no leakage between sets."""
    errors: List[str] = []
    content: Dict[str, str] = {}
    vehicle_sets = defaultdict(set)
    session_sets = defaultdict(set)
    calibration_images = defaultdict(set)
    for name, group in _by_image(rows).items():
        for field in IMAGE_FIELDS:
            if len({r[field].strip() for r in group}) > 1:
                errors.append(f"{name}: rows of one image disagree on {field}")
        digest = group[0]["image_sha256"].strip()
        if content.setdefault(digest, name) != name:
            errors.append(f"{name}: same image content as {content[digest]}")
        targets = sum(r["target"].strip() == "yes" for r in group)
        if any(r["readable"].strip() == "no_plate" for r in group):
            if len(group) != 1 or targets:
                errors.append(f"{name}: a no_plate image has one row with target=no")
        elif targets != 1:
            errors.append(f"{name}: exactly one plate must have target=yes")
        for r in group:
            vehicle, split = r["vehicle_id"].strip(), r["set"].strip()
            if r["session_id"].strip():
                session_sets[r["session_id"].strip()].add(split)
            if vehicle:
                vehicle_sets[vehicle].add(split)
                if split == "cal":
                    calibration_images[vehicle].add(name)
    errors += [f"vehicle {v} appears in more than one set" for v, s in vehicle_sets.items() if len(s) > 1]
    errors += [f"session {v} appears in more than one set" for v, s in session_sets.items() if len(s) > 1]
    errors += [f"vehicle {v} has more than one calibration image"
               for v, names in calibration_images.items() if len(names) > 1]
    return errors


def reference(row: Dict[str, str]) -> str:
    a, b, final = norm(row["label_a"]), norm(row["label_b"]), norm(row["adjudicated"])
    if not row.get("labeler_b", "").strip() and row.get("set", "").strip() == "train":
        return a
    return final or (a if a == b else "")


def units_for_image(rows: Sequence[Dict[str, str]], plates: Sequence[dict], available: bool = True) -> List[dict]:
    """Turn one image's labels and readings into counting units.

    Each plate dict has ``box``, ``text`` (normalised as read), ``candidate`` and ``accepted``.
    """
    from src.anpr.scoring import Prediction, Truth, score_image

    labelled = [r for r in rows if r["readable"].strip() != "no_plate"]
    scored = score_image(
        [Truth(_box(r), reference(r) if r["readable"].strip() == "yes" else None) for r in labelled],
        [Prediction(tuple(p["box"]), p["text"], p["accepted"]) for p in plates],
    )
    base = {"image_file": rows[0]["image_file"].strip(), "session_id": rows[0]["session_id"].strip(),
            "available": available}
    units = []
    for index, row in enumerate(labelled):
        plate = plates[scored.matches[index]] if index in scored.matches else None
        expected = reference(row)
        readable = row["readable"].strip() == "yes"
        units.append({
            **base, **{t: row[t].strip() for t in TAGS},
            "labelled": True, "readable": readable, "target": row["target"].strip() == "yes",
            "matched": plate is not None,
            "exact": readable and plate is not None and plate["text"] == expected,
            "exact_cleaned": readable and plate is not None and plate["candidate"] == expected,
            "accepted": index in scored.accepted_truths, "wrong": index in scored.wrong_truths,
            "duplicates": len(scored.duplicates.get(index, ())),
            "reference": expected, "reading": plate["text"] if plate else "",
        })
    tagged = next((r for r in rows if r["target"].strip() == "yes"), rows[0])
    for index in scored.false_detections:
        accepted = index in scored.accepted_false
        units.append({
            **base, **{t: tagged[t].strip() for t in TAGS},
            "labelled": False, "readable": False, "target": False, "matched": False, "exact": False,
            "exact_cleaned": False, "accepted": accepted, "wrong": accepted, "duplicates": 0,
            "reference": "", "reading": plates[index]["text"],
        })
    if not units:  # a no_plate image with no detection still counts as a photograph
        units.append({**base, **{t: tagged[t].strip() for t in TAGS}, "empty": True, "labelled": False,
                      "readable": False, "target": False, "matched": False, "exact": False,
                      "exact_cleaned": False, "accepted": False, "wrong": False, "duplicates": 0,
                      "reference": "", "reading": ""})
    return units


def _grouped(units: Sequence[dict], key: str) -> dict:
    """Bound with each image or session as one unit: wrong if any accepted reading in it is wrong."""
    from src.anpr.scoring import upper_bound_95

    groups: Dict[str, bool] = {}
    for u in units:
        if u["accepted"]:
            groups[u[key]] = groups.get(u[key], False) or u["wrong"]
    n, k = len(groups), sum(groups.values())
    return {"accepted": n, "wrong_accepted": k, "upper_bound_95": upper_bound_95(k, n)}


def _block(units: Sequence[dict]) -> dict:
    from src.anpr.scoring import upper_bound_95

    plates = [u for u in units if u["labelled"]]
    n = sum(u["accepted"] for u in units)
    k = sum(u["wrong"] for u in units)
    return {
        "photographs": len({u["image_file"] for u in units}),
        "ground_truth_plates": len(plates),
        "readable_plates": sum(u["readable"] for u in plates),
        "exact_as_read": sum(u["exact"] for u in plates),
        "exact_cleaned": sum(u["exact_cleaned"] for u in plates),
        "missed_plates": sum(not u["matched"] for u in plates),
        "false_detections": sum(not u["labelled"] and not u.get("empty", False) for u in units),
        "duplicate_detections": sum(u["duplicates"] for u in units),
        "unavailable_images": len({u["image_file"] for u in units if not u["available"]}),
        "accepted": n, "wrong_accepted": k,
        "coverage": sum(u["accepted"] for u in plates) / len(plates) if plates else None,
        "wrong_accepted_rate": k / n if n else None,
        "upper_bound_95": upper_bound_95(k, n),
    }


def summarize(units: Sequence[dict]) -> dict:
    overall = _block(units)
    clustering = {"per_image": _grouped(units, "image_file"), "per_session": _grouped(units, "session_id")}
    bounds = [b for b in (overall["upper_bound_95"], clustering["per_image"]["upper_bound_95"],
                          clustering["per_session"]["upper_bound_95"]) if b is not None]
    targets = [u for u in units if u["target"]]
    out = {
        "overall": overall, "clustering": clustering,
        "weakest_upper_bound_95": max(bounds) if bounds else None,
        "target_plates_exact": sum(u["exact"] for u in targets), "target_plates": len(targets),
        "by_tag": {},
    }
    for t in TAGS:
        groups = defaultdict(list)
        for u in units:
            groups[u[t]].append(u)
        out["by_tag"][t] = {k: _block(v) for k, v in sorted(groups.items())}
    return out


def evaluate(rows, image_dir: Path, device: str, auto_accept: bool) -> List[dict]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("serve_anpr_local_car", ROOT / "scripts" / "serve_anpr_local.py")
    launcher = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = launcher
    spec.loader.exec_module(launcher)
    env = launcher.build_environment("rapidocr", device, inherited={}, auto_accept=auto_accept)
    os.environ.update({k: v for k, v in env.items() if k.startswith("ROADSENSE_ANPR_")})
    if not auto_accept:  # never inherit an acceptance policy from the shell
        os.environ.pop("ROADSENSE_ANPR_ACCEPTANCE", None)
    from src.anpr.contracts import ReadStatus, ResultStatus
    from src.anpr.local_runtime import build_local_runtime
    from src.anpr.pipeline import AnprImageService

    service = AnprImageService(lambda: build_local_runtime(repo_root=ROOT))
    units: List[dict] = []
    for position, (name, group) in enumerate(_by_image(rows).items()):
        path = image_dir / name
        result = service.recognize_bytes(path.read_bytes(), MEDIA[path.suffix.lower()], "car-eval")
        available = result.status != ResultStatus.UNAVAILABLE
        if not available and position == 0:
            raise RuntimeError("The model did not load before the first image; the run is void.")
        plates = [{
            "box": (p.bbox.x1, p.bbox.y1, p.bbox.x2, p.bbox.y2),
            "text": p.normalized_text,
            "candidate": p.candidate_text if p.candidate_text is not None else p.normalized_text,
            "accepted": p.recognition_status == ReadStatus.READ,
        } for p in result.plates]
        units.extend(units_for_image(group, plates, available))
    return units


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("template")
    t.add_argument("--output", type=Path, required=True)
    ids = sub.add_parser("new-ids")
    ids.add_argument("--vehicles", type=int, default=0)
    ids.add_argument("--sessions", type=int, default=0)
    h = sub.add_parser("hash")
    h.add_argument("--manifest", type=Path, required=True)
    h.add_argument("--images", type=Path, required=True)
    h.add_argument("--output", type=Path, required=True)
    v = sub.add_parser("validate")
    v.add_argument("--manifest", type=Path, required=True)
    v.add_argument("--images", type=Path, required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--manifest", type=Path, required=True)
    e.add_argument("--images", type=Path, required=True)
    e.add_argument("--set", dest="split", choices=("cal", "dev", "shift"), required=True)
    e.add_argument("--device", choices=("mps", "cpu"), default="mps")
    e.add_argument("--auto-accept", action="store_true")
    e.add_argument("--frozen-pipeline-confirmed", action="store_true",
                   help="required for cal and shift: the pipeline is frozen and the run is approved")
    e.add_argument("--output", type=Path, required=True, help="new .json report under outputs/ (no plate strings)")
    args = parser.parse_args(argv)

    if args.command == "new-ids":
        for _ in range(args.vehicles):
            print(new_id("V"))
        for _ in range(args.sessions):
            print(new_id("S"))
        return 0

    if args.command == "template":
        if args.output.exists():
            print("ABORT: output exists", file=sys.stderr)
            return 1
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerow(COLUMNS)
        print(f"wrote {args.output}")
        return 0

    with args.manifest.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    if args.command == "hash":
        if args.output.exists():
            print("ABORT: output exists", file=sys.stderr)
            return 1
        for row in rows:
            path = args.images / (row.get("image_file") or "").strip()
            row["image_sha256"] = file_sha256(path) if path.is_file() else ""
        with args.output.open("x", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {args.output}")
        return 0

    checked = validate_rows(rows, args.images)
    if args.command == "validate":
        print(json.dumps(checked, indent=2))
        return 1 if checked["errors"] else 0
    if checked["errors"]:
        print("ABORT: manifest invalid; run validate first", file=sys.stderr)
        return 1
    if args.split != "dev" and not args.frozen_pipeline_confirmed:
        print("ABORT: this is an independent set. Re-run with --frozen-pipeline-confirmed only after the "
              "pipeline and policy are frozen and the run is approved.", file=sys.stderr)
        return 1
    selected = [r for r in rows if r["set"].strip() == args.split]
    if not selected:
        print("ABORT: no rows in that set", file=sys.stderr)
        return 1
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if output.suffix != ".json" or output.exists() or not output.resolve().is_relative_to((ROOT / "outputs").resolve()):
        print("ABORT: --output must be a new .json file inside outputs/", file=sys.stderr)
        return 1
    units = evaluate(selected, args.images, args.device, args.auto_accept)
    report = {"schema_version": "2.0", "set": args.split, "auto_accept": args.auto_accept,
              "labeling": validate_rows(selected, args.images)["stats"], **summarize(units)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    with output.with_suffix(".details.jsonl").open("x", encoding="utf-8") as handle:
        for unit in units:
            handle.write(json.dumps(unit) + "\n")
    print(json.dumps({k: report[k] for k in ("overall", "clustering", "weakest_upper_bound_95")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
