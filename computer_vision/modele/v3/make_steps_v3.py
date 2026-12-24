"""Run 10 photos through every step, with V0 and V3, and score each step.

    python computer_vision/modele/v3/make_steps_v3.py

Writes exemples/steps/photo<N>.jpg, resultats/steps_v3.json and prints the tables of
step_by_step.md. The truth of a cell is the reviewed label of the box nearest to its centre
(photos 1 to 7 and 9). Photos 8 and 10 have no cell labels: judged by eye before any score was seen.
"""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from evaluate_v3 import scores
from examples import EXAMPLES
from tray_v3 import DEFAULTS, HERE, WEIGHTS, Tray, apply_h, state
from tray_v0 import COLORS, font, green_fraction

DATA = HERE.parent.parent / "donnees"
OUT = HERE / "exemples" / "steps"
FULL_GREEN = 0.15          # V0's best value on the validation trays (computer_vision/modele/v0/README.md)
BOX = 430                  # size of one picture in the figures
# photo 10: real centre of each cell, read on the photo (pixels), to measure the grid error
FISHEYE_X = [[220, 385, 598, 790, 1003, 1195, 1385, 1550], [195, 365, 570, 780, 1000, 1200, 1400, 1570],
             [165, 345, 560, 768, 998, 1200, 1405, 1575], [150, 330, 545, 757, 990, 1195, 1405, 1580],
             [148, 325, 535, 748, 980, 1180, 1395, 1575]]
FISHEYE_Y = [[200, 195, 190, 192, 200, 215, 235, 250], [378, 378, 380, 385, 395, 400, 415, 435],
             [572, 578, 590, 597, 600, 605, 615, 625], [770, 780, 800, 815, 825, 825, 825, 825],
             [970, 985, 1010, 1030, 1035, 1035, 1030, 1025]]


def truth_and_offsets(n, t, path, manifest):
    """truth[(row, col)] = class, label-made crop of the same cell, and grid error in cell widths."""
    truth, crops, off = {}, {}, []
    if n == 8:
        truth = {(r, k): "sprouted" for r in range(12) for k in range(6)}
        truth[2, 2] = "empty"
        return truth, crops, off
    if n == 10:
        truth = {(r, k): "sprouted" for r in range(5) for k in range(8)}
        truth[1, 1] = truth[2, 7] = "unsure"
        for r in range(5):
            for k in range(8):
                x, y = apply_h(t.to_grid, FISHEYE_X[r][k] / 2.5 + 150, FISHEYE_Y[r][k] / 2.5 + 20)
                off.append(np.hypot(x - k - .5, y - r - .5))
        return truth, crops, off
    best = {}
    for m in manifest:
        if m["orig_image"] != path.name:
            continue
        assert m["split"] == "test", "example photo is not a test photo"
        x, y = apply_h(t.to_grid, (float(m["x0"]) + float(m["x1"])) / 2, (float(m["y0"]) + float(m["y1"])) / 2)
        r, k = int(np.floor(y)), int(np.floor(x))
        if 0 <= r < t.rows and 0 <= k < t.cols:
            d = float(np.hypot(x - k - .5, y - r - .5))
            if (r, k) not in best or d < best[r, k][0]:
                best[r, k] = (d, m)
    for rk, (d, m) in best.items():
        truth[rk], crops[rk] = m["class"], DATA / "cells" / m["file"]
        off.append(d)
    return truth, crops, off


def tally(st, truth, keys):
    c = dict(cells=0, right=0, unsure=0, missed=0, false_alarm=0, empty=0, sprouted=0, empty_ok=0, sprouted_ok=0)
    for rk in keys:
        t, s = truth.get(rk), st[rk]
        if t not in ("empty", "sprouted"):
            continue
        c["cells"] += 1
        c[t] += 1
        c["unsure"] += s == "unsure"
        c["right"] += s == t
        c[t + "_ok"] += s == t
        c["missed"] += t == "sprouted" and s == "empty"
        c["false_alarm"] += t == "empty" and s == "sprouted"
    return c


def fit(im):
    s = min(BOX / im.width, BOX / im.height)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def view(t, big=1100):
    s = min(big / (t.cw * t.cols), big / (t.ch * t.rows))
    w, h = round(t.cw * t.cols * s), round(t.ch * t.rows * s)
    return t.warp(0, 0, t.cols, t.rows, w, h), w / t.cols, h / t.rows


def panel_corners(t):
    im, pad = t.img, round(.06 * max(t.img.size))
    xs, ys = [c[0] for c in t.corners], [c[1] for c in t.corners]
    l, u = max(pad, int(-min(xs)) + 15), max(pad, int(-min(ys)) + 15)
    r, b = max(pad, int(max(xs) - im.width) + 15), max(pad, int(max(ys) - im.height) + 15)
    out = Image.new("RGB", (im.width + l + r, im.height + u + b), (85, 85, 85))
    out.paste(im, (l, u))
    d, p = ImageDraw.Draw(out), [(x + l, y + u) for x, y in t.corners]
    lw = max(2, round(max(out.size) / 180))
    d.line(p + [p[0]], fill=(255, 40, 40), width=lw)
    for x, y in p:
        d.ellipse((x - 3 * lw, y - 3 * lw, x + 3 * lw, y + 3 * lw), fill=(255, 40, 40), outline="white", width=lw // 2 or 1)
    return out


def panel_grid(t, truth, cut):
    im, w, h = view(t)
    d = ImageDraw.Draw(im)
    for k in range(t.cols + 1):
        d.line([(k * w, 0), (k * w, im.height)], fill=(255, 210, 0), width=4)
    for r in range(t.rows + 1):
        d.line([(0, r * h), (im.width, r * h)], fill=(255, 210, 0), width=4)
    q = min(w, h) * .13
    for r in range(t.rows):
        for k in range(t.cols):
            if (r, k) in cut:
                d.rectangle((k * w + 4, r * h + 4, k * w + w - 4, r * h + h - 4), fill=(95, 95, 95))
            elif (r, k) in truth:
                x, y = k * w + w * .17, r * h + h * .2
                d.ellipse((x - q, y - q, x + q, y + q), fill=COLORS[truth[r, k]], outline="white", width=3)
    return im


def panel_result(t, sc, st, truth, cut):
    im, w, h = view(t)
    d, f = ImageDraw.Draw(im), font(max(14, int(min(w, h) * .24)))
    lw = max(4, int(min(w, h) * .06))
    for r in range(t.rows):
        for k in range(t.cols):
            x0, y0, x1, y1 = k * w + 2, r * h + 2, k * w + w - 2, r * h + h - 2
            if (r, k) in cut:
                d.rectangle((x0, y0, x1, y1), fill=(95, 95, 95))
                continue
            s, tr = st[r, k], truth.get((r, k))
            d.rectangle((x0, y0, x1, y1), outline=COLORS[s], width=lw)
            if t.rows * t.cols <= 72:
                txt = f"{min(1, sc[r, k]):.2f}"
                d.rectangle((x0, y0, x0 + d.textlength(txt, font=f) + 8, y0 + f.size + 6), fill=COLORS[s])
                d.text((x0 + 4, y0 + 1), txt, font=f, fill="white")
            if tr in ("empty", "sprouted") and s != tr and s != "unsure":        # wrong answer
                a, b = (w * .3, h * .3)
                for col, wd in (("black", lw + 5), ("white", lw)):
                    d.line((x0 + a, y0 + b, x1 - a, y1 - b), fill=col, width=wd)
                    d.line((x0 + a, y1 - b, x1 - a, y0 + b), fill=col, width=wd)
    return im


def panel_crops(t, sc, st, truth, pick):
    out = Image.new("RGB", (430, 430), "white")
    f = font(14)
    for i, (r, k) in enumerate(pick):
        c = t.crop(r, k).resize((210, 210), Image.LANCZOS)
        d = ImageDraw.Draw(c)
        a, b = 52 * t.cw / max(t.cw, t.ch), 52 * t.ch / max(t.cw, t.ch)
        d.rectangle((105 - a, 105 - b, 105 + a, 105 + b), outline=(255, 210, 0), width=2)
        d.rectangle((0, 188, 210, 210), fill=COLORS[st[1][r, k]])
        d.text((4, 191), f"V0 {min(1, sc[0][r, k]):.2f}  V3 {sc[1][r, k]:.2f}  true: {truth.get((r, k), '?')}", font=f, fill="white")
        out.paste(c, (i % 2 * 220, i // 2 * 220))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = list(csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")))
    report = []
    for n, ex in enumerate(EXAMPLES, 1):
        files = sorted((DATA / ex["src"]).glob(f"*/images/{ex['photo']}*"))
        test = {m["orig_image"] for m in manifest if m["split"] == "test"}
        path = next((p for p in files if p.name in test and n != 8), files[0])
        t = Tray(Image.open(path), ex["corners"], ex["rows"], ex["cols"])
        truth, label_crops, off = truth_and_offsets(n, t, path, manifest)
        keys = [(r, k) for r in range(t.rows) for k in range(t.cols)]
        cut = {rk for rk in keys if t.cut(*rk)}
        keys = [rk for rk in keys if rk not in cut]
        v0 = {rk: green_fraction(np.asarray(t.core(*rk)), DEFAULTS["exg_min"]) / FULL_GREEN for rk in keys}
        v3 = dict(zip(keys, map(float, scores(WEIGHTS, np.stack([np.asarray(t.crop(*rk)) for rk in keys])))))
        st = [{rk: state(s[rk]) for rk in keys} for s in (v0, v3)]
        lab = [rk for rk in keys if rk in label_crops]
        v3l = dict(zip(lab, map(float, scores(WEIGHTS, np.stack([np.asarray(Image.open(label_crops[rk]).convert("RGB")) for rk in lab]))))) if lab else {}
        res = dict(photo=n, title=ex["title"], file=path.name, grid=[t.rows, t.cols], cut=len(cut),
                   cell_px=[round(t.cw), round(t.ch)],
                   grid_error=round(float(np.mean(off)), 3) if off else None,
                   grid_good=round(float(np.mean(np.array(off) < .25)), 3) if off else None,
                   unjudged=sum(truth.get(rk) not in ("empty", "sprouted") for rk in keys),
                   V0=tally(st[0], truth, keys), V3=tally(st[1], truth, keys),
                   V3_label_crops=tally({rk: state(v) for rk, v in v3l.items()}, truth, lab) if lab else None)
        report.append(res)
        # 4 crops: V3 mistakes first, then where V0 and V3 differ, then one of each class
        known = [rk for rk in keys if truth.get(rk) in ("empty", "sprouted")]
        order = [rk for rk in known if st[1][rk] != truth[rk]][:2] + [rk for rk in known if st[0][rk] != st[1][rk]][:2] \
            + [rk for rk in known if truth[rk] == "sprouted"][:2] + [rk for rk in known if truth[rk] == "empty"][:2] + known + keys
        pick = list(dict.fromkeys(order))[:4]
        flat, _, _ = view(t)
        a, b = res["V0"], res["V3"]
        panels = [("1. Photo", t.img), ("2. Tray corners (by hand)", panel_corners(t)), ("3. Straightened", flat),
                  ("4. Grid (by hand) + true answer (dots)", panel_grid(t, truth, cut)),
                  ("5. Cell + border, as V3 sees it", panel_crops(t, (v0, v3), st, truth, pick)),
                  (f"6a. V0 green score: {a['right']}/{a['cells']} right", panel_result(t, v0, st[0], truth, cut)),
                  (f"6b. V3 trained model: {b['right']}/{b['cells']} right", panel_result(t, v3, st[1], truth, cut))]
        W, H = 4 * (BOX + 14) + 14, 2 * (BOX + 34) + 44
        sheet = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(sheet)
        d.text((14, 8), f"Photo {n}: {ex['title']}  ({t.rows} x {t.cols} cells)", font=font(24), fill=(20, 20, 20))
        for i, (name, im) in enumerate(panels):
            x, y = 14 + i % 4 * (BOX + 14), 44 + i // 4 * (BOX + 34)
            d.text((x, y), name, font=font(18), fill=(50, 50, 50))
            sheet.paste(fit(im), (x, y + 26))
        x, y = 14 + 3 * (BOX + 14), 44 + BOX + 34 + 40
        for col, txt in ((COLORS["sprouted"], "sprouted (score above 0.70)"), (COLORS["unsure"], "unsure (0.30 to 0.70)"),
                         (COLORS["empty"], "empty (score below 0.30)"), (COLORS["cut"], "cut by the photo: not scored")):
            d.rectangle((x, y, x + 24, y + 24), fill=col)
            d.text((x + 34, y + 2), txt, font=font(18), fill=(30, 30, 30))
            y += 36
        d.text((x, y + 2), "X = wrong answer", font=font(18), fill=(30, 30, 30))
        d.text((x, y + 34), "Orange dot = nobody can judge it, not counted", font=font(17), fill=(30, 30, 30))
        sheet.save(OUT / f"photo{n}.jpg", quality=85)
    (HERE / "resultats").mkdir(exist_ok=True)
    (HERE / "resultats" / "steps_v3.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    for r in report:
        print(r["photo"], r["title"], r["grid"], "cell", r["cell_px"], "cut", r["cut"], "grid err", r["grid_error"], r["grid_good"], "unjudged", r["unjudged"])
        for v in ("V0", "V3", "V3_label_crops"):
            if r[v]:
                print("    ", v, r[v])
    for v in ("V0", "V3", "V3_label_crops"):
        print(v, {k: sum(r[v][k] for r in report if r[v]) for k in report[0]["V0"]})


if __name__ == "__main__":
    main()
