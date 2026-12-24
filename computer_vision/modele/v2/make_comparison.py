"""Automatic chain (V2 + V3, no click) against the hand-placed grids + V3, on the same 12 trays.

    python computer_vision/modele/v2/make_comparison.py

Writes exemples/comparison/*.jpg and comparison.md. Both columns use the same V3 model, so the only
difference is who placed the grid. Only cells with a known answer that are not cut by the photo are scored.
"""
import csv
import json

import numpy as np
from PIL import Image

from count_auto import HERE, auto, picture
from count_trays import count
from lattice import project
from make_before_after import jobs, sheet
from make_steps_v3 import DATA, panel_grid, panel_result, tally, truth_and_offsets

PART = "photo3"        # the same tray as extra_IMG_1799, a smaller part of it: shown, not added to the total
OUT = HERE / "exemples" / "comparison"


def cells_of(hand, done, keys, move):
    """For each hand cell: state and score in the automatic grid (or not counted), and distance in cells."""
    pts = project(np.linalg.inv(hand.to_grid), np.array([(k + .5, r + .5) for r, k in keys]))
    pts = move(pts)                                # the automatic grid may lie in the straightened photo
    st, sc, off, used = {}, {}, [], []
    for n, (t, _, s, state) in enumerate(done):
        for rk, (x, y) in zip(keys, project(t.to_grid, pts)):
            a = int(np.floor(y)), int(np.floor(x))
            if rk not in st and state.get(a, "cut") != "cut":
                st[rk], sc[rk] = state[a], s[a]
                off.append(float(np.hypot(x - a[1] - .5, y - a[0] - .5)))
                used.append((n, a))
    return st, sc, off, len(used) - len(set(used)), sorted({n for n, _ in used})


def line(name, c):
    return (f"| {name} | {c['right']} of {c['cells']} | {c['sprouted_ok']} of {c['sprouted']} | {c['empty_ok']} of {c['empty']}"
            f" | {c['false_alarm']} | {c['missed']} | {c['unsure']} | {c['not_counted']} |")


HEAD = ["| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |",
        "|---|---|---|---|---|---|---|---|"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = list(csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")))
    body, short, total, rows, cache, seen = [], [], {}, [], {}, {}
    for key, title, n, path, args in jobs(manifest):
        if n == 7:
            continue                                  # loose cubes, no tray: no longer used
        img = Image.open(path).convert("RGB")
        tray = dict(corners=args[0], rows=args[1], cols=args[2], cut_lines=args[3] if len(args) > 3 else (0, 0, 0, 0))
        t, _, sc, st = count(img, tray)
        truth, _, _ = truth_and_offsets(n, t, path, manifest)
        keys = [rk for rk in st if st[rk] != "cut"]
        cut = {rk for rk in st if st[rk] == "cut"}
        if path not in cache:
            cache[path] = auto(img)
        used_img, done, refused = cache[path]
        ast, asc, off, double, used = cells_of(t, done, keys, used_img.move)
        none = {rk: "not counted" for rk in keys}
        a, b = tally(st, truth, keys), tally({**none, **ast}, truth, keys)
        known = [rk for rk in keys if truth.get(rk) in ("empty", "sprouted")]
        a["not_counted"], b["not_counted"] = 0, sum(rk not in ast for rk in known)
        same = sum(st[rk] == ast.get(rk) for rk in keys)
        size = ", ".join(f"{done[i][0].rows} × {done[i][0].cols}" for i in used) or "refused"
        flip = [(truth[rk], st[rk], ast[rk]) for rk in known if rk in ast and (st[rk] == truth[rk]) != (ast[rk] == truth[rk])]
        gained, lost = sum(x[0] == x[2] for x in flip), sum(x[0] == x[1] for x in flip)
        seen.setdefault(path, []).append((key, t, known))
        for name, c in (("By hand", a), ("Automatic", b)) if key != PART else ():
            g = total.setdefault(name, dict.fromkeys(c, 0))
            for k, v in c.items():
                g[k] += v
            if used:
                g = total.setdefault(name + ", counted trays", dict.fromkeys(c, 0))
                for k, v in c.items():
                    g[k] += v
        hidden = {rk for rk in keys if rk not in ast}
        sheet(title, [("True answer (dots), grid by hand", panel_grid(t, truth, cut)),
                      (f"Grid by hand + V3: {a['right']} of {a['cells']} right", panel_result(t, sc, st, truth, cut)),
                      (f"Automatic, same cells: {b['right']} of {b['cells']} right",
                       panel_result(t, {**sc, **asc}, {**st, **ast}, truth, cut | hidden)),
                      ("Automatic, what the program draws", picture(used_img, done, refused, 1000))]).save(OUT / f"{key}.jpg", quality=84)
        short.append(f"| {title} | {t.rows} × {t.cols} | {size} | {a['right']} of {a['cells']} | {b['right']} of {b['cells']} |")
        body.append("\n".join([f"### {title}", "", f"![{title}](exemples/comparison/{key}.jpg)", "", *HEAD,
                               line("By hand", a), line("Automatic", b), ""]))
        rows.append(dict(key=key, photo=path.name, hand=[t.rows, t.cols], auto=size, by_hand=a, automatic=b, cells=len(keys),
                         covered=len(ast), only_auto_right=gained, only_hand_right=lost, same_answer=same, two_cells_in_one=double,
                         centre_error=round(float(np.median(off)), 3) if off else None))
        print(key, path.name[:22], f"{t.rows}x{t.cols} -> {size}", a["right"], b["right"], "of", a["cells"], rows[-1]["covered"],
              "of", len(keys), "same", same, "double", double, "err", rows[-1]["centre_error"],
              "|", [r["reason"] for r in refused], flush=True)
    for p, T in seen.items():                      # is a tray scored twice?
        for i, (ka, ta, na) in enumerate(T):
            for kb, tb, nb in T[i + 1:]:
                g = project(tb.to_grid, project(np.linalg.inv(ta.to_grid), np.array([(k + .5, r + .5) for r, k in na])))
                print("cells of", ka, "also in", kb, ":", sum((int(np.floor(y)), int(np.floor(x))) in set(nb) for x, y in g), "of", len(na))
    for k, v in total.items():
        print(k, v)
    print("only automatic right / only hand right:", [sum(r[k] for r in rows if r["key"] != PART) for k in ("only_auto_right", "only_hand_right")])
    (HERE / "resultats").mkdir(exist_ok=True)
    (HERE / "resultats" / "comparison.json").write_text(json.dumps(dict(total=total, trays=rows), indent=1), encoding="utf-8")
    intro = (HERE / "comparison_intro.md").read_text(encoding="utf-8") if (HERE / "comparison_intro.md").exists() else ""
    page = [intro.rstrip(), "", "## Total", "", *HEAD, *[line(k, v) for k, v in total.items()], "", "## Tray by tray", "",
            "| Tray | Grid by hand | Automatic grid | Right, by hand | Right, automatic |", "|---|---|---|---|---|", *short, "",
            "## Pictures", "", *body]
    (HERE / "comparison.md").write_text("\n".join(page), encoding="utf-8")


if __name__ == "__main__":
    main()
