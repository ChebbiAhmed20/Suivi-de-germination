"""Compare the three ways of V2 on trays whose true grid is known.

    python computer_vision/modele/v2/evaluate_v2.py val          # to choose
    python computer_vision/modele/v2/evaluate_v2.py test         # the final score, used once

A true cell is "placed" when a grid cell of an accepted tray has its centre less than 0.25 cell away
(0.35 for the fisheye trays: their reference comes from an outline drawn by hand, exact to about 0.15 cell).
right: same rows x columns (or more, when the photo shows extra cells the labels left out) and at least
95 % of the cells placed. flagged: V2 says "not sure" or finds nothing. wrong: accepted but not right.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from tray_v2 import HERE, by_both, by_cells, by_trays, centres

DATA = HERE.parents[1] / "donnees"


def truth(split):
    photos = defaultdict(list)
    for t in csv.DictReader(open(DATA / "tray_grids.csv", encoding="utf-8")):
        if t["split"] == split:
            photos[t["photo"]].append(dict(source=t["source"], rows=int(t["rows"]), cols=int(t["cols"]), lens=float(t["lens"] or 0),
                                           corners=np.array([list(map(float, p.split(","))) for p in t["corners"].split()])))
    return photos


def compare(t, found, size):
    """One true tray against the trays found in the photo. Distances are measured on the photo itself."""
    a = centres(t, size)
    step = min(np.median(np.hypot(*np.moveaxis(np.diff(a, axis=ax), 2, 0))) for ax in (0, 1))
    best = dict(result="flagged", placed=0., size=None)
    for f in found:
        c = centres(f, size).reshape(-1, 2)
        d = np.hypot(*np.moveaxis(a.reshape(-1, 1, 2) - c[None], 2, 0)).min(1) / step
        same = (f["rows"], f["cols"]) == (t["rows"], t["cols"])
        near = (d < .5).mean()                       # is it this tray at all?
        placed = float((d < (.35 if t["source"] == "plant" else .25)).mean())
        if near < .3:
            continue
        more = f["rows"] >= t["rows"] and f["cols"] >= t["cols"] and t["source"] == "cabai"
        r = "flagged" if not f["ok"] else "right" if placed >= .95 and (same or more) else "wrong"
        if placed >= best["placed"]:
            best = dict(result=r, placed=placed if f["ok"] else 0., size=f"{f['rows']}x{f['cols']}",
                        same=same, reason=f["reason"], error=float(np.median(d)))
    return best


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else "val"
    T = truth(split)
    out = {}
    for way, fn in (("cells", by_cells), ("trays", by_trays), ("both", by_both)):
        n, rows = defaultdict(lambda: defaultdict(float)), []
        for photo, trays in T.items():
            img = Image.open(DATA / photo).convert("RGB")
            found = fn(img)
            for t in trays:
                r = compare(t, found, img.size)
                k = t["source"] + (" whole" if t["source"] != "cabai" or t["rows"] * t["cols"] >= 56 else " close-up")
                n[k]["n"] += 1; n[k][r["result"]] += 1; n[k]["placed"] += r["placed"]
                rows.append(dict(photo=photo, true=f"{t['rows']}x{t['cols']}", kind=k, **r))
        print(f"\n{way} ({split})\n{'':18}{'trays':>6}{'right':>7}{'flagged':>9}{'wrong':>7}{'cells placed':>14}")
        for k, v in sorted(n.items()):
            print(f"{k:18}{v['n']:6.0f}{v['right']:7.0f}{v['flagged']:9.0f}{v['wrong']:7.0f}{v['placed'] / v['n']:13.0%}")
        out[way] = rows
    (HERE / "resultats").mkdir(exist_ok=True)
    (HERE / "resultats" / f"evaluation_{split}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
