"""Does the automatic grid cost V3 accuracy? Same labelled cells, true grid against V2's grid.

    python computer_vision/modele/v2/evaluate_chain.py [val|test]

Cells: the reviewed Cabai cells (empty or sprouted) of the photos of that split. "True grid" is the one
fitted through the hand-drawn boxes (tray_grids.csv), "automatic" is V2. A cell V2 did not cover, or
that belongs to a tray V2 refused, is "not counted". Only cells inside a true grid are used.
"""
import csv
import json
import sys
from collections import defaultdict

import numpy as np
from PIL import Image

from count_auto import HERE, auto, count
from evaluate_v2 import DATA, truth
from lattice import project


def states(done, pts, move=lambda p: p):
    """State given to each labelled cell (its box centre), or None."""
    out = [None] * len(pts)
    for t, share, sc, st in done:
        g = project(t.to_grid, move(pts))
        for i, (x, y) in enumerate(g):
            rk = (int(np.floor(y)), int(np.floor(x)))
            if out[i] is None and rk in st and st[rk] != "cut":
                out[i] = st[rk]
    return out


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else "val"
    way = sys.argv[2] if len(sys.argv) > 2 else "both"
    cells = defaultdict(list)
    for m in csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")):
        if m["source"] == "rf_cabai_v3" and m["class"] in ("empty", "sprouted"):
            cells[m["orig_image"]].append(m)
    tot = {k: defaultdict(int) for k in ("true grid", "automatic")}
    trays = []
    for photo, T in truth(split).items():
        C = cells.get(photo.split("/")[-1])
        if T[0]["source"] != "cabai" or not C:
            continue
        img = Image.open(DATA / photo).convert("RGB")
        pts = np.array([[(float(m["x0"]) + float(m["x1"])) / 2, (float(m["y0"]) + float(m["y1"])) / 2] for m in C])
        base = states([count(img, dict(t, cut_lines=(0, 0, 0, 0))) for t in T], pts)
        use = [i for i, s in enumerate(base) if s]
        used, done, _ = auto(img, way)
        got = states(done, pts, used.move)
        rec = dict(photo=photo)
        for name, S in (("true grid", base), ("automatic", got)):
            for i in use:
                lab, s = C[i]["class"], S[i] or "not counted"
                tot[name][lab, s] += 1
                rec[name + " right"] = rec.get(name + " right", 0) + (lab == s)
        rec["cells"] = len(use)
        trays.append(rec)
    print(f"{split}, {way}: {len(trays)} photos, {sum(t['cells'] for t in trays)} cells")
    for name, n in tot.items():
        for lab in ("empty", "sprouted"):
            N = sum(v for (l, _), v in n.items() if l == lab)
            print(f"  {name:10} {lab:9} {N:5}: " + ", ".join(f"{s} {n[lab, s]} ({n[lab, s] / max(N, 1):.0%})" for s in ("empty", "unsure", "sprouted", "not counted")))
    (HERE / "resultats" / f"chain_{split}_{way}.json").write_text(json.dumps(trays, indent=1))


if __name__ == "__main__":
    main()
