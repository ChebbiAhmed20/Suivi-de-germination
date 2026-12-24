"""Test V1 on every tray whose true grid is known (computer_vision/donnees/tray_grids.csv).

    python computer_vision/modele/v1/evaluate_v1.py            # corners exactly right
    python computer_vision/modele/v1/evaluate_v1.py --shift 2  # each corner moved by 2 % of the tray, like a hand click
    python computer_vision/modele/v1/evaluate_v1.py --split test

Fisheye photos are straightened first (lens.py), as V2 does.
"""
import argparse
import csv
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import cv2

import grid_v1
from lens import straight_photo

cv2.setNumThreads(1)              # the trays are already shared between processes

DATA = Path(__file__).resolve().parents[2] / "donnees"


def one(job):
    i, t, shift = job
    c = np.array([list(map(float, p.split(","))) for p in t["corners"].split()])
    if shift:
        size = np.sqrt(np.hypot(*(c[1] - c[0])) * np.hypot(*(c[3] - c[0])))
        c = c + np.random.default_rng(i).normal(0, shift / 100, (4, 2)) * size
    img = Image.open(DATA / t["photo"]).convert("RGB")
    if t["lens"]:
        a, zoom = straight_photo(img, float(t["lens"]))
        mid = np.array(img.size) / 2
        img, c = Image.fromarray(a), (c - mid) * zoom + mid
    r, k, info = grid_v1.find_grid(img, c)
    true = int(t["rows"]), int(t["cols"])
    return dict(source=t["source"], split=t["split"], photo=t["photo"], true=true, info=info,
                best=(info["rows"], info["cols"]) == true,
                result="not found" if r is None else "right" if (r, k) == true else "wrong")


def run(shift=0, split=None):
    T = list(csv.DictReader(open(DATA / "tray_grids.csv", encoding="utf-8")))
    T = [t for t in T if split in (None, t["split"])]
    with ProcessPoolExecutor(3) as ex:
        return list(ex.map(one, [(i, t, shift) for i, t in enumerate(T)], chunksize=8))


def table(res):
    n = defaultdict(lambda: defaultdict(int))
    for r in res:
        n[r["source"], r["split"]][r["result"]] += 1
        n[r["source"], r["split"]]["best"] += r["best"]
    print(f"{'trays':16}{'n':>5}{'right':>8}{'not found':>11}{'wrong':>7}{'best guess right':>18}")
    for (s, sp), v in sorted(n.items()):
        N = v["right"] + v["wrong"] + v["not found"]
        print(f"{s + ' ' + sp:16}{N:5}{v['right']:8}{v['not found']:11}{v['wrong']:7}{v['best']:18}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shift", type=float, default=0)
    ap.add_argument("--split", choices=("train", "val", "test"))
    a = ap.parse_args()
    res = run(a.shift, a.split)
    table(res)
    out = Path(__file__).resolve().parent / "resultats"
    out.mkdir(exist_ok=True)
    (out / f"evaluation_shift{a.shift:g}.json").write_text(json.dumps(res, indent=1))
