"""Measure the V0 green score on the labelled public cells (computer_vision/donnees/cells).

This is the baseline the AI score (V3) must beat. It also tunes the one
V0 parameter that matters, `full_green` (share of green pixels that gives a
score of 1.0), on the val split, then reports on the test split.

    python computer_vision/modele/v0/evaluate_v0.py
    python computer_vision/modele/v0/evaluate_v0.py --full-green 0.04     # no tuning, fixed value

Writes computer_vision/modele/v0/resultats/evaluation_v0.json.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from tray_v0 import DEFAULTS, green_fraction, state_of

HERE = Path(__file__).resolve().parent
CELLS = HERE.parent.parent / "donnees" / "cells"


def load(split, inner, exg_min):
    # the crops show the cell in the centre plus a border (pad); score only the cell's centre
    pad = json.loads((CELLS / "summary.json").read_text(encoding="utf-8")).get("pad", 0.15)
    inner = inner / (1 + 2 * pad)
    rows = []
    for cls in ("empty", "sprouted"):
        for p in sorted((CELLS / split / cls).glob("*.jpg")):
            a = np.asarray(Image.open(p).convert("RGB"))
            h, w = a.shape[:2]
            m = int(round(min(h, w) * (1 - inner) / 2))
            rows.append((p.name.split("__")[0], cls, green_fraction(a[m:h - m, m:w - m], exg_min)))
    return rows


def auc(rows):
    """Chance that a random sprouted cell scores higher than a random empty one."""
    pos = np.array([f for _, c, f in rows if c == "sprouted"])
    neg = np.array([f for _, c, f in rows if c == "empty"])
    if len(pos) == 0 or len(neg) == 0:
        return None
    allv = np.concatenate([pos, neg])
    ranks = allv.argsort().argsort() + 1.0
    # average ranks for ties
    _, inv, cnt = np.unique(allv, return_inverse=True, return_counts=True)
    sums = np.bincount(inv, weights=ranks)
    ranks = (sums / cnt)[inv]
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def metrics(rows, full_green, t_empty, t_sprouted):
    n = defaultdict(int)
    for _, cls, f in rows:
        st = state_of(min(1.0, f / full_green), t_empty, t_sprouted)
        n[(cls, st)] += 1
    ne = sum(v for (c, _), v in n.items() if c == "empty")
    ns = sum(v for (c, _), v in n.items() if c == "sprouted")
    out = {
        "cells": len(rows), "empty": ne, "sprouted": ns,
        "recall_empty": round(n[("empty", "empty")] / ne, 3) if ne else None,
        "recall_sprouted": round(n[("sprouted", "sprouted")] / ns, 3) if ns else None,
        "unsure_rate": round((n[("empty", "unsure")] + n[("sprouted", "unsure")]) / len(rows), 3),
        "wrong_rate": round((n[("empty", "sprouted")] + n[("sprouted", "empty")]) / len(rows), 3),
        "auc": None if auc(rows) is None else round(auc(rows), 3),
    }
    return out


def balanced(m):
    vals = [v for v in (m["recall_empty"], m["recall_sprouted"]) if v is not None]
    return sum(vals) / len(vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full-green", type=float, help="fixed value instead of tuning on val")
    ap.add_argument("--inner", type=float, default=DEFAULTS["inner"])
    ap.add_argument("--exg-min", type=float, default=DEFAULTS["exg_min"])
    ap.add_argument("--t-empty", type=float, default=DEFAULTS["t_empty"])
    ap.add_argument("--t-sprouted", type=float, default=DEFAULTS["t_sprouted"])
    a = ap.parse_args()

    print("Scoring val and test cells ...")
    val = load("val", a.inner, a.exg_min)
    test = load("test", a.inner, a.exg_min)

    if a.full_green:
        best = a.full_green
    else:
        grid = [0.002, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.07, 0.1, 0.15]
        best = max(grid, key=lambda g: balanced(metrics(val, g, a.t_empty, a.t_sprouted)))
        print(f"Best full_green on val: {best}")

    report = {"full_green": best, "inner": a.inner, "exg_min": a.exg_min,
              "thresholds": [a.t_empty, a.t_sprouted], "val": {}, "test": {}}
    for name, rows in (("val", val), ("test", test)):
        report[name]["all"] = metrics(rows, best, a.t_empty, a.t_sprouted)
        for src in sorted({s for s, _, _ in rows}):
            report[name][src] = metrics([r for r in rows if r[0] == src], best, a.t_empty, a.t_sprouted)

    print(f"\nTest split, full_green={best}, thresholds {a.t_empty}/{a.t_sprouted}")
    print(f"  {'source':<26}{'cells':>6}{'rec.empty':>10}{'rec.sprout':>11}{'unsure':>8}{'wrong':>7}{'AUC':>7}")
    for src, m in report["test"].items():
        f = lambda v: "  -" if v is None else f"{v:.2f}"
        print(f"  {src:<26}{m['cells']:>6}{f(m['recall_empty']):>10}{f(m['recall_sprouted']):>11}"
              f"{f(m['unsure_rate']):>8}{f(m['wrong_rate']):>7}{f(m['auc']):>7}")

    out = HERE / "resultats"
    out.mkdir(exist_ok=True)
    (out / "evaluation_v0.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nWritten to {out / 'evaluation_v0.json'}")


if __name__ == "__main__":
    main()
