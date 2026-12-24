"""Before/after page: the first and the second training of V3 on the same photos.

    python computer_vision/modele/v3/make_before_after.py

Writes exemples/before_after/*.jpg and before_after.md. Needs weights/v3_cells_first.pt and v3_cells.pt.
"""
import csv

import numpy as np
from PIL import Image, ImageDraw

from count_trays import parse_tray
from evaluate_v3 import scores
from examples import EXAMPLES
from make_multi_tray import PHOTOS
from make_steps_v3 import DATA, HERE, fit, panel_grid, panel_result, tally, truth_and_offsets
from tray_v0 import COLORS, font
from tray_v3 import WEIGHTS, Tray, state

OUT = HERE / "exemples" / "before_after"
MODELS = [("First training", HERE / "weights" / "v3_cells_first.pt"), ("Second training", WEIGHTS)]


def jobs(manifest):
    """The 10 example photos, then the other labelled trays of make_multi_tray.py."""
    test = {m["orig_image"] for m in manifest if m["split"] == "test"}
    for n, ex in enumerate(EXAMPLES, 1):
        files = sorted((DATA / ex["src"]).glob(f"*/images/{ex['photo']}*"))
        path = next((p for p in files if p.name in test and n != 8), files[0])
        yield f"photo{n}", f"Photo {n}: {ex['title']}", n, path, (ex["corners"], ex["rows"], ex["cols"])
    for (src, name, trays), i, title in ((PHOTOS[0], 1, "Tray next to photo 1, almost no sprouts"),
                                         (PHOTOS[1], 1, "Tray next to photo 2, small seedlings"),
                                         (PHOTOS[3], 0, "Tray cut on three sides")):
        t = parse_tray(trays[i])
        yield f"extra_{name}", title, 0, sorted((DATA / src).glob(f"*/images/{name}*"))[0], \
            (t["corners"], t["rows"], t["cols"], t["cut_lines"])


def sheet(title, panels):
    """Panels next to each other, all with the same size, under one title."""
    ims = [(name, fit(im)) for name, im in panels]
    w, h = max(i.width for _, i in ims), max(i.height for _, i in ims)
    out = Image.new("RGB", (len(ims) * (w + 16) + 16, h + 82), "white")
    d = ImageDraw.Draw(out)
    d.text((16, 8), title, font=font(22), fill=(20, 20, 20))
    for i, (name, im) in enumerate(ims):
        x = 16 + i * (w + 16)
        size = 17
        while d.textlength(name, font=font(size)) > w and size > 10:
            size -= 1
        d.text((x, 46), name, font=font(size), fill=(50, 50, 50))
        out.paste(im, (x, 72))
    return out


def table(rows):
    """Markdown table: first -> second training."""
    lines = ["| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |", "|---|---|---|---|---|---|---|"]
    for name, c in rows:
        lines.append(f"| {name} | {c['right']} of {c['cells']} | {c['sprouted_ok']} of {c['sprouted']} | {c['empty_ok']} of {c['empty']}"
                     f" | {c['false_alarm']} | {c['missed']} | {c['unsure']} |")
    return "\n".join(lines)


def training_figure():
    """The same cells as the first and the second training saw them."""
    rows = [r for r in csv.DictReader(open(DATA / "cells_grid" / "manifest.csv", encoding="utf-8")) if r["split"] == "train"]
    rd = np.random.default_rng(4)
    out = Image.new("RGB", (6 * 150 + 190, 4 * 150 + 10), "white")
    d = ImageDraw.Draw(out)
    names = [r for r in rows if r["source"] == "rf_cabai_v3" and r["file"].endswith("__g0.jpg")]
    pick = [names[i] for i in rd.choice(len(names), 6, replace=False)]
    for y, txt in enumerate(("Cut on the label\n(first training)", "Like a grid, 1", "Like a grid, 2", "Like a grid, 3")):
        d.multiline_text((8, y * 150 + 55), txt, font=font(17), fill=(30, 30, 30))
        for x, r in enumerate(pick):
            f = DATA / "cells_grid" / r["file"].replace("__g0", f"__g{y - 1}") if y else DATA / "cells" / r["file"].replace("__g0", "")
            im = Image.open(f).convert("RGB").resize((144, 144), Image.LANCZOS)
            ImageDraw.Draw(im).rectangle((36, 36, 108, 108), outline=COLORS[r["class"]], width=2)
            out.paste(im, (190 + x * 150, 5 + y * 150))
    out.save(OUT / "training_cells.jpg", quality=88)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    training_figure()
    manifest = list(csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")))
    body, total = [], {}
    for key, title, n, path, args in jobs(manifest):
        t = Tray(Image.open(path), *args)
        truth, _, _ = truth_and_offsets(n, t, path, manifest)
        allk = [(r, k) for r in range(t.rows) for k in range(t.cols)]
        cut = {rk for rk in allk if t.cut(*rk)}
        keys = [rk for rk in allk if rk not in cut]
        x = np.stack([np.asarray(t.crop(*rk)) for rk in keys])
        panels, rows = [("True answer (dots)", panel_grid(t, truth, cut))], []
        for name, w in MODELS:
            sc = dict(zip(keys, map(float, scores(w, x))))
            st = {rk: state(v) for rk, v in sc.items()}
            c = tally(st, truth, keys)
            panels.append((f"{name}: {c['right']} of {c['cells']} right", panel_result(t, sc, st, truth, cut)))
            rows.append((name, c))
            g = total.setdefault("The 10 photos" if n else "The 3 other trays", {}).setdefault(name, dict.fromkeys(c, 0))
            for k, v in c.items():
                g[k] += v
        sheet(title, panels).save(OUT / f"{key}.jpg", quality=86)
        a, b = rows[0][1]["right"], rows[1][1]["right"]
        word = "Better" if b > a else "Worse" if b < a else "Same"
        body.append(f"### {title}\n\n![{title}](exemples/before_after/{key}.jpg)\n\n{table(rows)}\n\n**{word}**: {a} → {b} right.\n")
    head = ["# V3 before and after the second training", "",
            "The same photos, the same grid, two models. **First training**: cells cut perfectly around their label. "
            "**Second training**: the same cells, also cut like a real grid does.", "",
            "**How to read the pictures.** Green = sprouted, orange = unsure, red = empty, grey = cut by the photo. The dots in the first picture are "
            "the true answer; an orange dot means nobody can judge that cell, so it is not counted. A white X is a wrong answer.", "",
            "## Total", ""]
    for g, m in total.items():
        head += [f"**{g}**", "", table(list(m.items())), ""]
    head += ["## What changed in the training", "",
             "Each column is one training cell. The square is the cell to judge (green = sprouted, red = empty). The first training saw only the top row. "
             "The second one saw all four rows: wider, off-centre, sometimes with one side hidden.", "",
             "![Training cells](exemples/before_after/training_cells.jpg)", "", "## Photo by photo", ""]
    (HERE / "before_after.md").write_text("\n".join(head + body), encoding="utf-8")
    for g, m in total.items():
        print(g, m)


if __name__ == "__main__":
    main()
