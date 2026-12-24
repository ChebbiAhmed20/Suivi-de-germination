"""Count every tray of a photo with V3.

Click the trays one after the other (4 corners, Enter; Esc when there is no tray left).
V1 then proposes the rows x columns, to accept or correct:
    python computer_vision/modele/v3/count_trays.py photo.jpg

Or give them on the command line, one --tray per tray:
    python computer_vision/modele/v3/count_trays.py photo.jpg --tray "15x7 35,27 176,27 178,402 38,402"
    python computer_vision/modele/v3/count_trays.py photo.jpg --tray "auto 35,27 176,27 178,402 38,402"   # V1 finds the grid
    python computer_vision/modele/v3/count_trays.py photo.jpg --tray "7x5 56,22 386,22 388,374 57,374 cut=0,1,1,1"

Mark the corners of the COMPLETE cells only. Lines cut by the edge of the photo are given apart, as
cut=top,right,bottom,left (number of lines on each side). They are added with the spacing of the
complete cells. A cell is scored when at most 20 % of it is outside the photo.

Writes in --out: <photo>_trays.jpg (all trays) and <photo>_tray<N>.json (one result per tray).
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from evaluate_v3 import scores
from tray_v3 import DEFAULTS, HERE, WEIGHTS, Tray, apply_h, state
from tray_v0 import COLORS, click_corners, font, order_corners

sys.path.insert(0, str(HERE.parent / "v1"))
from grid_v1 import find_grid                                 # noqa: E402


def count(img, tray):
    """Score one tray given as dict(rows, cols, corners, cut_lines)."""
    t = Tray(img, tray["corners"], tray["rows"], tray["cols"], tray.get("cut_lines", (0, 0, 0, 0)), tray.get("seen"))
    share = {(r, k): t.cut_share(r, k) for r in range(t.rows) for k in range(t.cols)}
    keys = [rk for rk, s in share.items() if s <= DEFAULTS["max_cut"]]
    sc = dict(zip(keys, map(float, scores(WEIGHTS, np.stack([np.asarray(t.crop(*rk)) for rk in keys]))))) if keys else {}
    st = {rk: state(sc[rk]) if rk in sc else "cut" for rk in share}
    return t, share, sc, st


def result(photo, number, t, share, sc, st):
    """Same fields as the cahier des charges 8.1, plus tray_number and partly_cut_cells."""
    n = {s: sum(v == s for v in st.values()) for s in COLORS}
    seen = len(sc)
    return {
        "scan_id": f"{datetime.now():%Y-%m-%dT%H-%M-%S}_{photo.stem}_tray{number}", "order_id": None,
        "tray_id": None, "tray_number": number, "image": str(photo),
        "tray_corners": [[round(x, 1), round(y, 1)] for x, y in t.corners],
        "grid": {"rows": t.rows, "cols": t.cols, "auto": False},
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": n["sprouted"], "empty_cells": n["empty"], "unsure_cells": n["unsure"], "cut_cells": n["cut"],
        "partly_cut_cells": sum(.03 < share[rk] for rk in sc), "visible_cells": seen,
        "emergence_rate": round(n["sprouted"] / seen, 3) if seen else None,
        "expected_count": round(sum(sc.values()), 1),
        "thresholds": {"empty": DEFAULTS["t_empty"], "sprouted": DEFAULTS["t_sprouted"]},
        "cells": [{"row": r + 1, "col": k + 1, "score": round(sc[r, k], 3) if (r, k) in sc else None,
                   "state": s, "cut_share": round(share[r, k], 2)} for (r, k), s in st.items()],
        "flagged": n["cut"] > 0, "flag_reason": "tray_incomplete" if n["cut"] else None,
        "model_version": "v3-yolo26n", "device_id": "pc",
    }


def draw(img, done, width=1300):
    """The photo with every tray drawn on it; a white dot marks a scored cell that is partly cut."""
    z = max(1, width / img.width)
    out = img.convert("RGB").resize((round(img.width * z), round(img.height * z)), Image.LANCZOS)
    d = ImageDraw.Draw(out, "RGBA")
    f = font(26)
    for i, (t, share, sc, st) in enumerate(done, 1):
        g = .05
        for (r, k), s in st.items():
            q = [apply_h(t.to_photo, x, y) for x, y in ((k + g, r + g), (k + 1 - g, r + g), (k + 1 - g, r + 1 - g), (k + g, r + 1 - g))]
            q = [(x * z, y * z) for x, y in q]
            d.polygon(q, fill=(90, 90, 90, 190) if s == "cut" else None)
            d.line(q + [q[0]], fill=COLORS[s] + (255,), width=max(2, round(min(t.cw, t.ch) * z * .07)))
            if s != "cut" and share[r, k] > .03:
                x, y = apply_h(t.to_photo, k + .5, r + .16)
                x, y = min(max(x * z, 8), out.width - 8), min(max(y * z, 8), out.height - 8)
                d.ellipse((x - 6, y - 6, x + 6, y + 6), fill="white", outline="black", width=2)
        c = [(x * z, y * z) for x, y in t.corners]
        d.line(c + [c[0]], fill=(255, 255, 255, 255), width=3)
        n = sum(v == "sprouted" for v in st.values())
        text = f"Tray {i}: {n} sprouted / {len(sc)}" if sc else f"Tray {i}: too cut, not counted"
        w = d.textlength(text, font=f)
        x, y = min(max(4, c[0][0]), out.width - w - 16), min(max(4, c[0][1] - 36), out.height - 36)
        d.rectangle((x, y, x + w + 12, y + 33), fill=(20, 20, 20, 235))
        d.text((x + 6, y + 2), text, font=f, fill="white")
    return out


def parse_tray(text, img=None):
    grid, *rest = text.split()
    cut = next((tuple(map(int, p[4:].split(","))) for p in rest if p.startswith("cut=")), (0, 0, 0, 0))
    pts = [tuple(map(float, p.split(","))) for p in rest if not p.startswith("cut=")]
    if len(pts) != 4 or len(cut) != 4:
        raise SystemExit(f'--tray needs "ROWSxCOLS x,y x,y x,y x,y [cut=top,right,bottom,left]", got: {text}')
    if grid == "auto":
        rows, cols, info = find_grid(img, order_corners(pts))
        if rows is None:
            raise SystemExit(f"V1: grid not found (best guess {info['rows']}x{info['cols']}, not sure). Give ROWSxCOLS.")
        print(f"V1 found {rows} x {cols}")
    else:
        rows, cols = map(int, grid.lower().split("x"))
    return dict(rows=rows, cols=cols, corners=pts, cut_lines=cut)


def ask_trays(img, name):
    trays = []
    while True:
        c = click_corners(img, f"{name}, tray {len(trays) + 1} (Esc = no more trays)")
        if c is None:
            return trays
        rows, cols, _ = find_grid(img, c)                     # V1 proposes, the person decides
        if rows:
            typed = input(f"Tray {len(trays) + 1}: V1 found {rows}x{cols} (Enter = yes, or type e.g. 12x6): ").strip()
        else:
            typed = input(f"Tray {len(trays) + 1}: V1 is not sure. Complete rows x cols, e.g. 12x6: ").strip()
        if typed or not rows:
            rows, cols = map(int, typed.lower().split("x"))
        cut = input("Lines cut by the photo: top,right,bottom,left (Enter = none): ").strip()
        trays.append(dict(rows=rows, cols=cols, corners=c, cut_lines=tuple(map(int, cut.split(","))) if cut else (0, 0, 0, 0)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("photo", type=Path)
    ap.add_argument("--tray", action="append", help='"ROWSxCOLS x,y x,y x,y x,y [cut=top,right,bottom,left]"')
    ap.add_argument("--out", type=Path, default=HERE / "resultats" / "trays")
    a = ap.parse_args()
    img = Image.open(a.photo).convert("RGB")
    trays = [parse_tray(t, img) for t in a.tray] if a.tray else ask_trays(img, a.photo.name)
    a.out.mkdir(parents=True, exist_ok=True)
    done, total, seen = [], 0, 0
    for i, tr in enumerate(trays, 1):
        done.append(count(img, tr))
        r = result(a.photo, i, *done[-1])
        (a.out / f"{a.photo.stem}_tray{i}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        total, seen = total + r["count"], seen + r["visible_cells"]
        print(f"Tray {i}: {r['count']} sprouted, {r['unsure_cells']} unsure, {r['empty_cells']} empty of {r['visible_cells']} cells"
              f" ({r['partly_cut_cells']} partly cut but scored, {r['cut_cells']} too cut)")
    if done:
        print(f"All trays: {total} sprouted of {seen} cells")
        draw(img, done).save(a.out / f"{a.photo.stem}_trays.jpg", quality=88)


if __name__ == "__main__":
    main()
