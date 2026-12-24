"""
Build one per-cell classification dataset (empty / sprouted)
from the public datasets in ../donnees and, later, from our own photos.

The model is trained on 2 classes; its probability for "sprouted" is the
cell's score from 0 to 1. "Unsure" is NOT a trained class: it comes from
thresholds on that score. Cells we label "unsure" in our own photos are
written to a separate folder (holdout_unsure/) to help set the thresholds.

Each crop shows the cell IN THE CENTRE plus a border of half a cell of its
neighbours on every side (--pad 0.5), at 128 x 128 px. The label is about
the centre cell only. The border lets the model see a leaf or root that
leans into, or comes from, a neighbouring cell, and learn which cell the
plant grows from.

Output (ImageFolder layout, ready for PyTorch / Ultralytics "classify"):

    computer_vision/donnees/cells/
        train/empty/*.jpg   train/sprouted/*.jpg
        val/...             test/...
        holdout_unsure/*.jpg  our "unsure" cells, never used for training
        manifest.csv        one line per crop: where it came from
        summary.json        counts per split, class and source

Two reviewed files in computer_vision/donnees/ correct the public data (24/12/2026):

    tray_groups.csv     which photos show the same tray, and the split of each
                        tray, so one tray is never in both train and test.
                        "drop" = second copy of a photo we already have.
    label_review.csv    labels checked by eye. They replace the original
                        label; "unsure" goes to holdout_unsure/, "skip" is
                        left out. Cells not listed keep their original label.

Run from the project folder:

    python computer_vision/scripts/build_cell_dataset.py                 # default sources
    python computer_vision/scripts/build_cell_dataset.py --pad 0.15 --size 96   # old, tight crops
    python computer_vision/scripts/build_cell_dataset.py --include-noncommercial
    python computer_vision/scripts/build_cell_dataset.py --only rf_cabai_v3 own_white_foam

Needs only Pillow (pip install pillow).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent          # .../cart
DATA = ROOT / "donnees"
CLASSES = ("empty", "sprouted")
SPLIT_NAMES = {"train": "train", "valid": "val", "val": "val", "test": "test"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# --------------------------------------------------------------------------
# Sources. Each maps its own label names to ours; None means "skip it".
#   kind "yolo_cells": every YOLO box (or polygon) is one cell -> one crop
#   kind "voc_whole" : every image is one cell; sprouted if it holds any
#                      object in `positive`, empty if it only holds `negative`
# --------------------------------------------------------------------------
SOURCES = [
    dict(
        name="rf_broccoli_seedling_v1", kind="yolo_cells", enabled=True,
        license="CC BY 4.0", noncommercial=False,
        class_map={"seedling": "sprouted", "twoseedling": "sprouted",
                   "weak": "sprouted", "askew": "sprouted",
                   "noseedling": "empty", "processed": None},
    ),
    dict(
        name="rf_cabai_v3", kind="yolo_cells", enabled=True,
        license="CC BY 4.0", noncommercial=False,
        class_map={"Tidak Berkecambah": "empty",      # not germinated
                   "Berkecambah": "sprouted",          # germinated
                   "Daun_Kotiledon": "sprouted"},      # cotyledon leaves
    ),
    dict(
        # Only seedling boxes, so it only adds "sprouted" examples.
        # Its "plug" boxes outline the WHOLE TRAY, not empty cells: skipped.
        # Its 155 images are 67 photos + flipped copies.
        name="rf_plug_tray_v9", kind="yolo_cells", enabled=True,
        license="CC BY 4.0", noncommercial=False,
        class_map={"seedling": "sprouted", "plug": None},
    ),
    dict(
        name="kaggle_logiqs_plugs", kind="voc_whole", enabled=True,
        license="CC BY-NC-SA 4.0", noncommercial=True,
        images="Keria_1904", annotations="Keria1904xml",
        positive={"Basil"}, negative={"Nothing"},
    ),
    dict(
        # OUR OWN PHOTOS. Label them in Roboflow (or any YOLO tool) with
        # one box per cell and the classes empty / sprouted (unsure only
        # when really impossible to tell), export as YOLOv8 into
        # computer_vision/donnees/own_white_foam. Several crops and tray sizes.
        name="own_white_foam", kind="yolo_cells", enabled=True,
        license="ours", noncommercial=False,
        class_map={"empty": "empty", "sprouted": "sprouted", "unsure": "unsure"},
        optional=True,
    ),
]


# ------------------------------------------------------------------ helpers
def read_yaml_names(path: Path) -> list[str]:
    """Read `names:` from a Roboflow data.yaml without needing PyYAML."""
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("names:"):
            body = s.split(":", 1)[1].strip()
            if body.startswith("["):
                return [x.strip().strip("'\"") for x in body.strip("[]").split(",")]
    # block style:  names:\n  0: a\n  1: b   or   - a
    names, inside = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("names:"):
            inside = True
            continue
        if inside:
            s = line.strip()
            if not s or (not line.startswith((" ", "\t", "-"))):
                break
            names.append(s.lstrip("-").split(":", 1)[-1].strip().strip("'\""))
    if not names:
        raise ValueError(f"no class names in {path}")
    return names


def square_box(cx, cy, w, h, pad, W, H):
    """Square pixel box centred on a normalised YOLO box, with a border of
    `pad` x the box size on every side. NOT clamped to the image: the cell
    stays in the centre of the crop, and any part outside the photo is
    filled with black (as for a cell at the edge of a real photo)."""
    side = max(w * W, h * H) * (1 + 2 * pad)
    x0, y0 = cx * W - side / 2, cy * H - side / 2
    return (round(x0), round(y0), round(x0 + side), round(y0 + side))


def yolo_boxes(label_file: Path):
    """Yield (class_id, cx, cy, w, h) from a YOLO txt, boxes or polygons."""
    if not label_file.exists():
        return
    for line in label_file.read_text().split("\n"):
        p = line.split()
        if len(p) < 5:
            continue
        cid, nums = int(p[0]), list(map(float, p[1:]))
        if len(nums) == 4:
            yield (cid, *nums)
        else:                                   # polygon -> bounding box
            xs, ys = nums[0::2], nums[1::2]
            yield (cid, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                   max(xs) - min(xs), max(ys) - min(ys))


def hash_split(key: str) -> str:
    """Stable 80/10/10 split for sources without their own split."""
    v = int(hashlib.md5(key.encode()).hexdigest(), 16) % 10
    return "train" if v < 8 else ("val" if v == 8 else "test")


def read_tray_groups() -> dict:
    """(source, photo) -> (tray group, split)."""
    path = DATA / "tray_groups.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {(r["source"], r["orig_image"]): (r["tray_group"], r["split"])
                for r in csv.DictReader(fh)}


def read_label_review() -> dict:
    """(source, photo, box index) -> (original label, reviewed label)."""
    path = DATA / "label_review.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {(r["source"], r["orig_image"], int(r["box_index"])): (r["orig_class"], r["label"])
                for r in csv.DictReader(fh)}


# ------------------------------------------------------------------ readers
def crops_yolo_cells(src, args):
    root = DATA / src["name"]
    names = read_yaml_names(root / "data.yaml")
    unknown = set(names) - set(src["class_map"])
    if unknown:
        print(f"  ! {src['name']}: labels not in class_map, skipped: {sorted(unknown)}")
    for split_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        split = SPLIT_NAMES.get(split_dir.name)
        if not split or not (split_dir / "images").is_dir():
            continue
        for img_path in sorted((split_dir / "images").iterdir()):
            if img_path.suffix.lower() not in IMG_EXT:
                continue
            boxes = list(yolo_boxes(split_dir / "labels" / (img_path.stem + ".txt")))
            if not boxes:
                continue
            with Image.open(img_path) as im:
                im = im.convert("RGB")
                W, H = im.size
                for i, (cid, cx, cy, w, h) in enumerate(boxes):
                    orig = names[cid] if cid < len(names) else str(cid)
                    target = src["class_map"].get(orig)
                    if target is None:
                        continue
                    if max(w * W, h * H) < args.min_px:          # the cell itself is too small
                        continue
                    box = square_box(cx, cy, w, h, args.pad, W, H)
                    yield dict(split=split, cls=target, orig_class=orig,
                               orig_image=img_path.name, idx=i, box=box,
                               image=im.crop(box))


def crops_voc_whole(src, args):
    root = DATA / src["name"]
    ann_dir = root / src["annotations"]
    for img_path in sorted((root / src["images"]).rglob("*")):
        if img_path.suffix.lower() not in IMG_EXT:
            continue
        xml = ann_dir / (img_path.stem + ".xml")
        if not xml.exists():
            continue
        objs = {o.findtext("name") for o in ET.parse(xml).getroot().iter("object")}
        if objs & src["positive"]:
            target = "sprouted"
        elif objs and objs <= src["negative"]:
            target = "empty"
        else:
            continue
        # photos of the same plug (Plug_7-1, Plug_7-2 ...) stay in one split
        group = img_path.stem.rsplit("-", 1)[0]
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            yield dict(split=hash_split(group), cls=target,
                       orig_class="+".join(sorted(objs)),
                       orig_image=img_path.name, idx=0,
                       box=(0, 0, *im.size), image=im.copy())


READERS = {"yolo_cells": crops_yolo_cells, "voc_whole": crops_voc_whole}


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(DATA / "cells"), help="output folder")
    ap.add_argument("--size", type=int, default=128, help="crop side in pixels")
    ap.add_argument("--pad", type=float, default=0.5,
                    help="border added around each cell on every side, as a fraction of the cell "
                         "size (0.5 = half a cell: the crop is 2 cells wide, the cell in the centre)")
    ap.add_argument("--min-px", type=int, default=9,
                    help="skip cells smaller than this (pixels, longest side) in the source image")
    ap.add_argument("--only", nargs="*", help="use only these source names")
    ap.add_argument("--include-noncommercial", action="store_true",
                    help="also use sources with a non-commercial licence")
    ap.add_argument("--no-review", action="store_true",
                    help="ignore tray_groups.csv and label_review.csv (original labels and splits)")
    ap.add_argument("--keep", action="store_true",
                    help="do not delete an existing output folder first")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists() and not args.keep:
        if not (out / "manifest.csv").exists():
            sys.exit(f"{out} exists and is not a previous output; choose another --out")
        shutil.rmtree(out)
    for sp in ("train", "val", "test"):
        for c in CLASSES:
            (out / sp / c).mkdir(parents=True, exist_ok=True)

    trays = {} if args.no_review else read_tray_groups()
    review = {} if args.no_review else read_label_review()
    counts = Counter()
    used = []
    with open(out / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["file", "split", "class", "source", "license",
                     "orig_image", "orig_class", "x0", "y0", "x1", "y1",
                     "tray_group", "reviewed"])
        for src in SOURCES:
            name = src["name"]
            if args.only and name not in args.only:
                continue
            if not src.get("enabled", True):
                continue
            if src["noncommercial"] and not args.include_noncommercial:
                print(f"- {name}: skipped (non-commercial licence, add --include-noncommercial)")
                continue
            if not (DATA / name).exists():
                if not src.get("optional"):
                    print(f"- {name}: folder not found, skipped")
                continue
            print(f"- {name} ...", flush=True)
            n = 0
            for c in READERS[src["kind"]](src, args):
                group, split = trays.get((name, c["orig_image"]), ("", c["split"]))
                if split == "drop":
                    continue
                c["split"] = split
                checked = review.get((name, c["orig_image"], c["idx"]))
                if checked:
                    if checked[0] != c["orig_class"]:
                        sys.exit(f"label_review.csv does not match {c['orig_image']} box {c['idx']}: "
                                 "the source dataset has changed")
                    if checked[1] == "skip":
                        continue
                    c["cls"] = checked[1]
                fname = f"{name}__{Path(c['orig_image']).stem[:40]}__{c['idx']}.jpg"
                if c["cls"] == "unsure":
                    (out / "holdout_unsure").mkdir(exist_ok=True)
                    rel = Path("holdout_unsure") / fname
                else:
                    rel = Path(c["split"]) / c["cls"] / fname
                c["image"].resize((args.size, args.size), Image.BICUBIC).save(
                    out / rel, quality=92)
                wr.writerow([rel.as_posix(), c["split"], c["cls"], name, src["license"],
                             c["orig_image"], c["orig_class"], *c["box"],
                             group, "yes" if checked else ""])
                counts[(c["split"], c["cls"], name)] += 1
                n += 1
            print(f"    {n} crops")
            used.append(name)

    # training tools treat every folder as a class: drop empty ones
    for sp in ("train", "val", "test"):
        for c in CLASSES:
            d = out / sp / c
            if not any(d.iterdir()):
                d.rmdir()

    summary = {sp: {c: sum(v for (s, k, _), v in counts.items() if s == sp and k == c)
                    for c in CLASSES} for sp in ("train", "val", "test")}
    by_source = {}
    for (s, k, n), v in counts.items():
        by_source.setdefault(n, Counter())[k] += v
    (out / "summary.json").write_text(json.dumps(
        {"size": args.size, "pad": args.pad, "sources": used,
         "per_split": summary, "per_source": {k: dict(v) for k, v in by_source.items()}},
        indent=2), encoding="utf-8")

    print("\n            empty  sprouted")
    for sp in ("train", "val", "test"):
        r = summary[sp]
        print(f"  {sp:<6} {r['empty']:>8} {r['sprouted']:>9}")
    unsure = sum(v for (s, k, _), v in counts.items() if k == "unsure")
    if unsure:
        print(f"  holdout_unsure: {unsure} cells (threshold setting only)")
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
