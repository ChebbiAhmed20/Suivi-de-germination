"""Score V3 (trained classifier) and V0 (green score) on the same test cells.

    python computer_vision/modele/v3/evaluate_v3.py              # every run in resultats/
    python computer_vision/modele/v3/evaluate_v3.py seed0 seed1   # only these runs

Every run is scored on the test cells cut on their label box (cells/) and on the same cells cut like
a real grid does (cells_grid/). For each run, the best epoch is chosen on the validation trays only
(AUC on Cabai, the only source there with many empty AND sprouted cells; mean of the two cuts). The test trays are used once, for the report.
"""
import csv
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from ultralytics import YOLO

HERE = Path(__file__).resolve().parent
CELLS = HERE.parent.parent / "donnees" / "cells"
GRID = CELLS.parent / "cells_grid"
sys.path.insert(0, str(HERE.parent / "v0"))
from evaluate_v0 import auc as auc_rows                       # noqa: E402
from tray_v0 import DEFAULTS, green_fraction                  # noqa: E402

T_EMPTY, T_SPROUTED = 0.30, 0.70
DEV = "cuda" if torch.cuda.is_available() else "cpu"


def load(split, folder=CELLS):
    rows = [r for r in csv.DictReader(open(folder / "manifest.csv", encoding="utf-8"))
            if r["split"] == split and r["class"] in ("empty", "sprouted")]
    with ThreadPoolExecutor(8) as pool:
        x = np.stack(list(pool.map(lambda r: np.asarray(Image.open(folder / r["file"]).convert("RGB")), rows)))
    return rows, x


def scores(weights, x):
    """Probability of 'sprouted' for each crop (same input as model.predict: RGB, 0 to 1)."""
    y = YOLO(str(weights))
    sid = next(k for k, v in y.names.items() if v == "sprouted")
    net, out = y.model.to(DEV).float().eval(), []
    with torch.no_grad():
        for i in range(0, len(x), 512):
            p = net(torch.from_numpy(x[i:i + 512]).to(DEV).permute(0, 3, 1, 2).float() / 255)
            out.append((p[0] if isinstance(p, (tuple, list)) else p)[:, sid].cpu().numpy())
    return np.concatenate(out)


def v0_scores(x, full_green=0.15):
    m = int(round(x.shape[1] * (1 - DEFAULTS["inner"] / 2) / 2))
    return np.array([green_fraction(a[m:-m, m:-m], DEFAULTS["exg_min"]) / full_green for a in x])


def auc(rows, s):
    return auc_rows([(None, r["class"], v) for r, v in zip(rows, s)])


def groups(rows):
    g = defaultdict(list)
    for i, r in enumerate(rows):
        g["all"].append(i)
        g[r["source"]].append(i)
        if r["orig_class"] == "Berkecambah" and r["class"] == "sprouted":
            g["  small shoots/roots only"].append(i)
    return g


def metrics(rows, s, idx):
    c, v = np.array([rows[i]["class"] for i in idx]), s[idx]
    e, p = v[c == "empty"], v[c == "sprouted"]
    f = lambda a, t: round(float(t.mean()), 3) if len(a) else None
    a = auc([rows[i] for i in idx], v)
    return {"cells": len(idx), "empty_found": f(e, e < T_EMPTY), "sprouted_found": f(p, p > T_SPROUTED),
            "unsure": round(float(((v >= T_EMPTY) & (v <= T_SPROUTED)).mean()), 3),
            "wrong": round(float(((e > T_SPROUTED).sum() + (p < T_EMPTY).sum()) / len(idx)), 3),
            "auc": None if a is None else round(a, 3)}


def main():
    val_sets, report = [], {}
    for folder in (CELLS, GRID):
        vr, vx = load("val", folder)
        ci = [i for i, r in enumerate(vr) if r["source"] == "rf_cabai_v3"]
        val_sets.append(([vr[i] for i in ci], vx[ci]))
    tests = {"": load("test"), " | grid cut": load("test", GRID)}
    runs = {"V0 green score" + k: (r, v0_scores(x)) for k, (r, x) in tests.items()}
    for d in sorted(p for p in (HERE / "resultats").iterdir() if (p / "weights").is_dir()
                    and (len(sys.argv) < 2 or p.name in sys.argv[1:])):
        chosen = d / "chosen.json"
        if not chosen.exists():
            val = {w.name: float(np.mean([auc(r, scores(w, x)) for r, x in val_sets])) for w in (d / "weights").glob("epoch*.pt")}
            b = max(val, key=val.get)
            chosen.write_text(json.dumps({"epoch": b, "val_auc_cabai": val}, indent=1), encoding="utf-8")
        b = json.loads(chosen.read_text(encoding="utf-8"))
        print(f"{d.name}: best {b['epoch']}, AUC on Cabai validation trays {b['val_auc_cabai'][b['epoch']]:.3f}")
        for k, (r, x) in tests.items():
            runs[d.name + k] = (r, scores(d / "weights" / b["epoch"], x))
    show = lambda v: "   -" if v is None else f"{v:.2f}"
    for name, (tr, s) in runs.items():
        report[name] = {g: metrics(tr, s, np.array(i)) for g, i in groups(tr).items()}
        print(f"\n{name:<28}{'cells':>6}{'empty ok':>10}{'sprout ok':>10}{'unsure':>8}{'wrong':>7}{'AUC':>6}")
        for g, m in report[name].items():
            print(f"  {g:<26}{m['cells']:>6}{show(m['empty_found']):>10}{show(m['sprouted_found']):>10}"
                  f"{show(m['unsure']):>8}{show(m['wrong']):>7}{show(m['auc']):>6}")
    (HERE / "resultats" / "evaluation_v3.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    np.savez(HERE / "resultats" / "test_scores.npz", files=[r["file"] for r in tests[""][0]],
             **{k.replace(" ", "_"): v for k, (_, v) in runs.items() if "|" not in k})


if __name__ == "__main__":
    main()
