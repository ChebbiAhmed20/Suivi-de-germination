"""True trays and grids of the public photos, to test V1 (grid) and to train and test V2 (tray).

    python computer_vision/scripts/build_tray_grids.py

Writes computer_vision/donnees/tray_grids.csv, one line per tray: photo, split, the 4 corners of the cell area,
rows x columns, and how it was obtained:
  cabai  a regular grid fitted through the reviewed cell boxes. Kept only when at least 80 % of its
         cells have a box and the boxes lie on the grid; loose cubes in a bowl are not a grid.
         The authors left whole rows without boxes in about one photo in seven. The grid is
         therefore extended while the next line of cells looks like the cells of the grid, and the
         pieces of one tray are joined (whole_tray). The column "added" counts these lines.
  plug   the outline drawn by the authors around the whole tray. 12 x 6 cells, or 10 x 5 for four
         photos; checked by eye on every tray.
  plant  fisheye camera, 5 x 8 cells, upright photos only. The authors drew the outer rim, so: the
         outline is straightened (lens.py, LENS), and the cells are placed inside the rim (INSIDE).
         Both numbers were measured on training photos only. Their corners are given in the STRAIGHT
         photo; the column "lens" holds the number needed to go back to the real photo.
Photos marked "no_tray" in tray_groups.csv (cubes loose in a bowl) are left out.
Splits: tray_groups.csv; for plant, trays T1 to T4 train, T5 val, T6 test, photos without a tray name train.
"""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "donnees"
sys.path.insert(0, str(ROOT / "modele" / "v1"))
from lattice import corners, fit_grids, project                # noqa: E402
from lens import straighten                                   # noqa: E402


BAD_GRID = ("IMG_1796", "IMG_1819", "IMG_1861", "IMG_1862", "IMG_1897", "IMG_2293")   # still wrong after whole_tray
LENS = -.33                            # makes the sides of the trays straight
INSIDE = (.034, .045, .970, .932)      # left, top, right, bottom of the cells, in shares of the outer rim
PLUG_10x5 = ('100801', '101909', '101919', '101923')         # time in the photo name


def labels(path):
    f = path.parent.parent / "labels" / (path.stem + ".txt")
    return [list(map(float, l.split())) for l in f.read_text().splitlines() if l.strip()]


def quad(poly):
    """The 4-sided shape that best covers a drawn outline (its corners may be rounded)."""
    hull = cv2.convexHull(np.float32(poly))
    area = cv2.contourArea(hull)
    best = None
    for eps in np.linspace(.01, .12, 40):
        q = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
        if len(q) == 4:
            best = q[:, 0]
            break
    if best is None:
        best = cv2.boxPoints(cv2.minAreaRect(hull))
    # rounded corners make the 4 points sit inside: grow the shape to the area of the outline
    c = best.mean(0)
    k = np.sqrt(area / max(cv2.contourArea(np.float32(best)), 1))
    p = c + (best - c) * min(max(k, 1), 1.1)
    a = np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])
    p = p[np.argsort(a)]
    return np.roll(p, -int(np.argmin(p.sum(1))), axis=0)


def dense(poly):
    """The same outline with a point every 8 pixels."""
    return np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / 8)))[:, None]
                           for a, b in zip(poly, np.roll(poly, -1, 0))])


def whole_tray(g, a, pts):
    """Extend a grid to the lines of cells that have no boxes. a = photo, pts = all box centres."""
    h, w = a.shape[:2]
    g = dict(g, added=0)

    def look(idx, H, out=(0, 0)):
        """Mean colour in the middle of each cell; cells less than 80 % inside the photo are left out."""
        far = project(H, np.array(idx, float) + np.array(out) * .3)
        q = project(H, np.array(idx, float))
        ok = ((np.minimum(q, far) > 4) & (np.maximum(q, far) < [w - 5, h - 5])).all(1)
        return np.array([a[y - 3:y + 4, x - 3:x + 4].mean((0, 1)) for x, y in q[ok].astype(int)]).reshape(-1, 3)

    grown = True
    while grown and g["added"] < 25:
        grown = False
        ref = np.median(look([(c, r) for r in range(g["rows"]) for c in range(g["cols"])], g["H"]), 0)
        for ax, way in ((1, -1), (1, 1), (0, -1), (0, 1)):
            n = (g["cols"], g["rows"])
            k = n[ax] if way > 0 else -1
            line = [(i, k) if ax else (k, i) for i in range(n[1 - ax])]
            v = look(line, g["H"], (0, way) if ax else (way, 0))
            if len(v) < .8 * len(line) or np.median(np.abs(v - ref).max(1)) > min(45, .3 * ref.max()):
                continue
            if way < 0:
                m = np.eye(3); m[ax, 2] = -1
                g["H"] = g["H"] @ m
            g["rows" if ax else "cols"] += 1
            g["added"] += 1
            grown = True
            # the boxes further away now also hold the grid in place
            q = project(np.linalg.inv(g["H"]), pts)
            near = np.rint(q)
            ok = (np.hypot(*(q - near).T) < .25) & (near >= 0).all(1) & (near < [g["cols"], g["rows"]]).all(1)
            if ok.sum() >= 9:
                H, _ = cv2.findHomography(near[ok].astype(np.float32), pts[ok].astype(np.float32), cv2.LMEDS)
                g["H"] = H if H is not None else g["H"]
    return g


def main():
    rows = []
    add = lambda src, p, split, c, r, k, **x: rows.append(dict(
        source=src, photo=p.relative_to(DATA).as_posix(), split=split, rows=r, cols=k,
        corners=" ".join(f"{a:.1f},{b:.1f}" for a, b in c), **x))
    groups = [g for g in csv.DictReader(open(DATA / "tray_groups.csv", encoding="utf-8"))]
    for g in groups:
        if g["split"] == "drop" and g["source"] != "rf_plug_tray_v9":
            continue
        if g["orig_image"].startswith(BAD_GRID):
            continue
        if g["source"] == "rf_cabai_v3":
            p = next((DATA / g["source"]).glob(f"*/images/{g['orig_image']}"))
            W, H = Image.open(p).size
            box = [b for b in labels(p) if len(b) == 5]
            pts = np.array([[b[1] * W, b[2] * H] for b in box])
            good, a = [], np.asarray(Image.open(p).convert("RGB")).astype(float)
            for t in fit_grids(pts) if len(pts) >= 6 else []:
                # class 1 = open leaves: the box follows the leaves, its centre is not the cell's
                cube = {rk: i for rk, i in t["cells"].items() if box[i][0] != 1}
                if len(cube) >= 9 and len({r for r, _ in cube}) > 2 and len({k for _, k in cube}) > 2:
                    H2, _ = cv2.findHomography(np.float32([(k, r) for r, k in cube]),
                                               np.float32(pts[list(cube.values())]), cv2.LMEDS)
                    t["H"] = H2 if H2 is not None else t["H"]
                if t["filled"] >= .8 and t["error"] < .12 and len(t["cells"]) >= 6:
                    good.append(whole_tray(t, a, pts[[b[0] != 1 for b in box]]))
            done = []
            for t in sorted(good, key=lambda t: -t["rows"] * t["cols"]):
                m = project(t["H"], [((t["cols"] - 1) / 2, (t["rows"] - 1) / 2)])
                if any(cv2.pointPolygonTest(np.float32(corners(d)), tuple(map(float, m[0])), False) >= 0 for d in done):
                    continue                          # a piece of a tray we already have
                done.append(t)
                add("cabai", p, g["split"], corners(t), t["rows"], t["cols"],
                    cells=len(t["cells"]), filled=round(t["filled"], 2), added=t["added"])
        elif g["source"] == "rf_plug_tray_v9" and g["split"] != "drop":
            p = next((DATA / g["source"]).glob(f"*/images/{g['orig_image']}"))
            W, H = Image.open(p).size
            for b in labels(p):
                if b[0] == 0 and len(b) > 9:
                    c = quad(np.reshape(b[1:], (-1, 2)) * [W, H])
                    tall = np.hypot(*(c[3] - c[0])) > np.hypot(*(c[1] - c[0]))
                    big, small = (10, 5) if p.name.split("_")[2] in PLUG_10x5 else (12, 6)
                    add("plug", p, g["split"], c, big if tall else small, small if tall else big)
    seen = set()
    for p in sorted((DATA / "rf_plant_trays_v1").glob("*/images/*")):
        name = p.name.split("_jpg.rf")[0]
        im = np.asarray(Image.open(p).convert("L"))
        if name in seen or (im[:, :60] < 30).mean() > .8 and (im[:, -60:] < 30).mean() > .8:
            continue                                  # copy of a photo, or turned copy with black sides
        seen.add(name)
        b = labels(p)[0]
        c = quad(straighten(dense(np.reshape(b[1:], (-1, 2)) * im.shape[::-1]), LENS, im.shape[::-1]))
        x0, y0, x1, y1 = INSIDE
        to_rim = cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), np.float32(c))
        c = project(to_rim, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        t = name.split("_")[0]
        add("plant", p, {"T5": "val", "T6": "test"}.get(t, "train"), c, 5, 8, lens=LENS)
    with open(DATA / "tray_grids.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["source", "photo", "split", "rows", "cols", "cells", "filled", "added", "lens", "corners"], restval="")
        w.writeheader()
        w.writerows(rows)
    n = {}
    for r in rows:
        n[r["source"], r["split"]] = n.get((r["source"], r["split"]), 0) + 1
    print(n)


if __name__ == "__main__":
    main()
