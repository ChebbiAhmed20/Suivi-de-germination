"""Cut the reviewed cells again the way a real grid cuts them: wider, and not exactly centred.

The crops in cells/ are cut on the label box. In use, the cell comes from the grid of the tray, which
is often wider than the label box (1.35 times on the usual Cabai photo) and 0.05 to 0.2 cell off.
So the distance between two cells is measured in each photo, and each cell is cut again from its
original photo at that size, a bit too small or too large, shifted and, sometimes, with one side
hidden like a cell cut by the photo. Labels, trays and splits come from cells/manifest.csv and do
not change.

    python computer_vision/scripts/build_grid_crops.py       # after build_cell_dataset.py

Writes computer_vision/donnees/cells_grid/<split>/<class>/ : 3 versions of each train cell, 1 of each val and
test cell (always the same ones: fixed seed). The Kaggle plugs are photos of a single plug without
neighbours, so they cannot be cut wider and are left out here.
"""
import csv
import random
import shutil
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path(__file__).resolve().parent.parent / "donnees"
OUT = DATA / "cells_grid"
SIZE, VERSIONS = 128, {"train": 3, "val": 1, "test": 1}
ERROR = (0.90, 1.20)             # size error of the grid, around the measured cell distance
WIDEST = 2.2                     # cells far apart (foam board): not wider than 2.2 label boxes
USUAL = {"rf_cabai_v3": 1.35, "rf_plug_tray_v9": 1.3, "rf_broccoli_seedling_v1": 1.0}   # photos with too few cells
SHIFT = 0.20                     # of a cell, in x and in y
P_CUT, CUT = 0.10, 0.20          # one side hidden, up to 20 % of the cell


def cell_distance(src, cells):
    """Distance between neighbouring cells / label box, for one photo."""
    b = np.array([[float(r[k]) for k in ("x0", "y0", "x1", "y1")] for r in cells])
    c, w = (b[:, :2] + b[:, 2:]) / 2, float(np.median(b[:, 2] - b[:, 0])) / 2          # cells/ is 2 boxes wide
    dx, dy = (np.abs(c[:, None, i] - c[None, :, i]) for i in (0, 1))
    right = np.where((dx > .5 * w) & (dy < .4 * w), dx, np.inf).min(1)
    down = np.where((dy > .5 * w) & (dx < .4 * w), dy, np.inf).min(1)
    d = np.maximum(right, down)
    d = d[np.isfinite(d)]
    # lower quarter: where a neighbour has no label, the distance found is 2 or 3 cells
    return min(float(np.percentile(d, 25)) / w, WIDEST) if len(d) >= 5 else USUAL.get(src, 1.2)


def cut_photo(job):
    """Every version of every cell of one photo. Returns the manifest lines."""
    (src, name), cells, out = job
    lines, distance = [], cell_distance(src, cells)
    im = Image.open(next((DATA / src).glob(f"*/images/{glob_safe(name)}"))).convert("RGB")
    for r in cells:
        if r["class"] not in ("empty", "sprouted"):
            continue
        x0, y0, x1, y1 = (float(r[k]) for k in ("x0", "y0", "x1", "y1"))
        cx, cy, box = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2              # cells/ is 2 boxes wide
        for v in range(VERSIONS[r["split"]]):
            rd = random.Random(f"{r['file']}|{v}")
            zoom = distance * rd.uniform(*ERROR)
            sx, sy = rd.uniform(-SHIFT, SHIFT), rd.uniform(-SHIFT, SHIFT)
            c = box * zoom                                                     # one cell, in photo pixels
            x, y = cx + sx * c, cy + sy * c
            crop = im.transform((SIZE * 2, SIZE * 2), Image.AFFINE, (c / SIZE, 0, x - c, 0, c / SIZE, y - c),
                                Image.BICUBIC).resize((SIZE, SIZE), Image.LANCZOS)
            hidden = rd.uniform(.03, CUT) if rd.random() < P_CUT else 0
            if hidden:                                                         # centre cell = pixels 32 to 96
                w = 32 + round(64 * hidden)
                crop.paste((0, 0, 0), [(0, 0, w, SIZE), (SIZE - w, 0, SIZE, SIZE),
                                       (0, 0, SIZE, w), (0, SIZE - w, SIZE, SIZE)][rd.randrange(4)])
            rel = Path(r["split"]) / r["class"] / f"{Path(r['file']).stem}__g{v}.jpg"
            crop.save(out / rel, quality=92)
            lines.append({**r, "file": rel.as_posix(), "zoom": round(zoom, 2), "shift_x": round(sx, 2),
                          "shift_y": round(sy, 2), "hidden": round(hidden, 2)})
    return lines


def main():
    if OUT.exists():
        if not (OUT / "manifest.csv").exists():
            sys.exit(f"{OUT} exists and is not a previous output")
        shutil.rmtree(OUT)
    rows = [r for r in csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8"))
            if r["source"] != "kaggle_logiqs_plugs"]
    photos = defaultdict(list)
    for r in rows:
        photos[r["source"], r["orig_image"]].append(r)
        if r["class"] in ("empty", "sprouted"):
            (OUT / r["split"] / r["class"]).mkdir(parents=True, exist_ok=True)
    count = defaultdict(int)
    with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as fh, Pool(3) as pool:
        wr = csv.DictWriter(fh, [*rows[0], "zoom", "shift_x", "shift_y", "hidden"])
        wr.writeheader()
        for lines in pool.imap(cut_photo, [(k, v, OUT) for k, v in photos.items()], chunksize=8):
            wr.writerows(lines)
            for l in lines:
                count[l["split"], l["class"]] += 1
    for k, n in sorted(count.items()):
        print(*k, n)


def glob_safe(name):
    return name.replace("[", "[[]")


if __name__ == "__main__":
    main()
