"""Make the figures used in computer_vision/documentation/*.md from the real dataset images.

    python computer_vision/scripts/make_doc_figures.py

Writes PNG/JPG files to computer_vision/documentation/img/. Needs Pillow. Run build_cell_dataset.py first
(the contact sheet reads computer_vision/donnees/cells/manifest.csv).
"""
import csv
import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "donnees"
OUT = ROOT / "documentation" / "img"
OUT.mkdir(parents=True, exist_ok=True)

GREEN, RED, BLUE, YEL = (47, 158, 68), (217, 72, 28), (30, 110, 220), (250, 200, 0)
try:
    F = lambda s: ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", s)
    F(10)
except OSError:
    F = lambda s: ImageFont.load_default()


def yolo(label_file):
    for line in Path(label_file).read_text().split("\n"):
        p = line.split()
        if len(p) >= 5:
            yield int(p[0]), list(map(float, p[1:]))


def to_px(nums, W, H):
    if len(nums) == 4:
        cx, cy, w, h = nums
        return (cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H
    xs, ys = nums[0::2], nums[1::2]
    return min(xs) * W, min(ys) * H, max(xs) * W, max(ys) * H


def label(img, text, size=22, fill=(255, 255, 255), bg=(20, 30, 24)):
    d = ImageDraw.Draw(img)
    f = F(size)
    w = d.textlength(text, font=f)
    d.rectangle((0, 0, w + 20, size + 14), fill=bg)
    d.text((10, 6), text, font=f, fill=fill)
    return img


def clusters(vals, gap):
    vals = sorted(vals)
    groups = [[vals[0]]]
    for v in vals[1:]:
        (groups[-1].append(v) if v - groups[-1][-1] < gap else groups.append([v]))
    return [sum(g) / len(g) for g in groups]


def save(img, name, q=88):
    p = OUT / name
    img.convert("RGB").save(p, quality=q)
    print("  ", p.relative_to(ROOT))


# ------------------------------------------------ 1. pipeline on a real tray
def pipeline():
    stem = "IMG_1775_JPG.rf.e68aabb6cc64b9fc9ba33ed83a3e4a5d"
    base = DATA / "rf_cabai_v3" / "train"
    im = Image.open(base / "images" / f"{stem}.jpg").convert("RGB")
    W, H = im.size
    S = 2                                           # upscale for readability
    big = im.resize((W * S, H * S), Image.LANCZOS)
    cells = []
    for cid, nums in yolo(base / "labels" / f"{stem}.txt"):
        x0, y0, x1, y1 = to_px(nums, W, H)
        cells.append(dict(cls="empty" if cid == 2 else "sprouted",
                          box=(x0, y0, x1, y1), cx=(x0 + x1) / 2, cy=(y0 + y1) / 2))

    save(label(big.copy(), "1. Video frame (whole tray)"), "pipe_1_frame.jpg")

    # tray outline = envelope of all cells
    tx0 = min(c["box"][0] for c in cells); ty0 = min(c["box"][1] for c in cells)
    tx1 = max(c["box"][2] for c in cells); ty1 = max(c["box"][3] for c in cells)
    a = big.copy(); d = ImageDraw.Draw(a)
    d.rectangle([v * S for v in (tx0, ty0, tx1, ty1)], outline=YEL, width=6)
    save(label(a, "2. Tray found"), "pipe_2_tray.jpg")

    # grid from cell centres
    bw = sum(c["box"][2] - c["box"][0] for c in cells) / len(cells)
    bh = sum(c["box"][3] - c["box"][1] for c in cells) / len(cells)
    cols = clusters([c["cx"] for c in cells], bw * 0.5)
    rows = clusters([c["cy"] for c in cells], bh * 0.5)
    tray = big.crop([round(v * S) for v in (tx0, ty0, tx1, ty1)])
    g = tray.copy(); d = ImageDraw.Draw(g)
    for xs in [(cols[i] + cols[i + 1]) / 2 for i in range(len(cols) - 1)]:
        d.line([((xs - tx0) * S, 0), ((xs - tx0) * S, g.height)], fill=YEL, width=2)
    for ys in [(rows[i] + rows[i + 1]) / 2 for i in range(len(rows) - 1)]:
        d.line([(0, (ys - ty0) * S), (g.width, (ys - ty0) * S)], fill=YEL, width=2)
    save(label(g, f"3. Grid: {len(rows)} rows x {len(cols)} columns"), "pipe_3_grid.jpg")

    # cells montage
    random.seed(3)
    pick = random.sample([c for c in cells if c["cls"] == "empty"], 6) + \
           random.sample([c for c in cells if c["cls"] == "sprouted"], 6)
    T = 120
    m = Image.new("RGB", (6 * (T + 8) + 8, 2 * (T + 36) + 8), "white")
    dm = ImageDraw.Draw(m)
    for i, c in enumerate(pick):
        x0, y0, x1, y1 = c["box"]
        side = max(x1 - x0, y1 - y0) * 1.3
        cx, cy = c["cx"], c["cy"]
        crop = im.crop((cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)).resize((T, T), Image.LANCZOS)
        X, Y = 8 + (i % 6) * (T + 8), 8 + (i // 6) * (T + 36)
        m.paste(crop, (X, Y))
        col = RED if c["cls"] == "empty" else GREEN
        dm.rectangle((X, Y + T + 2, X + T, Y + T + 28), fill=col)
        dm.text((X + 8, Y + T + 6), c["cls"], font=F(16), fill="white")
    save(m, "pipe_4_cells.jpg")

    # result overlay
    r = big.copy(); d = ImageDraw.Draw(r, "RGBA")
    n = {"empty": 0, "sprouted": 0}
    for c in cells:
        n[c["cls"]] += 1
        x0, y0, x1, y1 = [v * S for v in c["box"]]
        col = (*(RED if c["cls"] == "empty" else GREEN), 110)
        d.rectangle((x0 + 2, y0 + 2, x1 - 2, y1 - 2), fill=col)
    label(r, f"5. Result: {n['sprouted']} sprouted / {len(cells)} cells "
             f"({100 * n['sprouted'] / len(cells):.0f}%)")
    save(r, "pipe_5_result.jpg")
    return dict(rows=len(rows), cols=len(cols), cells=len(cells), **n)


# ------------------------------------ 2. tray outline + straightening (real)
def tray_warp():
    base = DATA / "rf_plant_trays_v1" / "train"
    # an early-stage photo whose outline is not already axis-aligned
    cands = sorted(base.glob("images/*.jpg"))
    random.seed(7)
    for p in random.sample(cands, len(cands)):
        lab = base / "labels" / (p.stem + ".txt")
        polys = [n for _, n in yolo(lab) if len(n) > 8]
        if not polys:
            continue
        im = Image.open(p).convert("RGB"); W, H = im.size
        pts = [(polys[0][i] * W, polys[0][i + 1] * H) for i in range(0, len(polys[0]), 2)]
        ul = min(pts, key=lambda q: q[0] + q[1]); lr = max(pts, key=lambda q: q[0] + q[1])
        ur = max(pts, key=lambda q: q[0] - q[1]); ll = min(pts, key=lambda q: q[0] - q[1])
        if abs(ul[1] - ur[1]) < 8:          # want a visibly tilted tray
            continue
        a = im.copy(); d = ImageDraw.Draw(a)
        d.line(pts + [pts[0]], fill=YEL, width=4)
        for q in (ul, ur, lr, ll):
            d.ellipse((q[0] - 9, q[1] - 9, q[0] + 9, q[1] + 9), fill=RED)
        save(label(a, "Tray outline found by the model (label)"), "tray_outline.jpg")
        w = Image.open(p).convert("RGB").transform(
            (720, 540), Image.QUAD, data=(*ul, *ll, *lr, *ur), resample=Image.BICUBIC)
        save(label(w, "Straightened tray"), "tray_straight.jpg")
        return p.name
    return None


# ----------------------------------------- 3. one sample per source, labelled
def source_samples():
    specs = [
        ("rf_broccoli_seedling_v1", "train", None,
         {0: ("askew", GREEN), 1: ("noseedling", RED), 2: ("processed", BLUE),
          3: ("seedling", GREEN), 4: ("twoseedling", GREEN), 5: ("weak", GREEN)}),
        ("rf_cabai_v3", "test", "IMG_1771",
         {0: ("Berkecambah", GREEN), 1: ("Daun_Kotiledon", GREEN), 2: ("Tidak Berkecambah", RED)}),
        ("rf_plug_tray_v9", "train", None, {0: ("plug", BLUE), 1: ("seedling", GREEN)}),
        ("rf_plant_trays_v1", "train", None, {0: ("tray", YEL)}),
    ]
    random.seed(11)
    for name, split, want, cmap in specs:
        base = DATA / name / split
        imgs = sorted(base.glob("images/*.jpg"))
        if want:
            imgs = [p for p in imgs if p.name.startswith(want)] or imgs
            p = imgs[0]
        else:
            # pick an image that has a non-trivial number of labels
            scored = [(len(list(yolo(base / "labels" / (q.stem + ".txt")))), q) for q in imgs]
            if name == "rf_broccoli_seedling_v1":
                scored = [s for s in scored if any(c == 1 for c, _ in yolo(base / "labels" / (s[1].stem + ".txt")))]
            p = random.choice([q for n, q in scored if n >= (2 if name != "rf_plant_trays_v1" else 1)])
        im = Image.open(p).convert("RGB"); W, H = im.size
        S = 2 if W < 600 else 1
        im = im.resize((W * S, H * S), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        for cid, nums in yolo(base / "labels" / (p.stem + ".txt")):
            nm, col = cmap.get(cid, (str(cid), BLUE))
            if len(nums) > 4:
                pts = [(nums[i] * W * S, nums[i + 1] * H * S) for i in range(0, len(nums), 2)]
                d.line(pts + [pts[0]], fill=col, width=4)
            else:
                d.rectangle([v * S for v in to_px(nums, W, H)], outline=col, width=2 if S == 2 else 3)
        save(label(im, name), f"src_{name}.jpg")

    # kaggle VOC
    base = DATA / "kaggle_logiqs_plugs"
    p = sorted((base / "Keria_1904").rglob("*.jpg"))[40]
    im = Image.open(p).convert("RGB").resize((502, 502), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    root = ET.parse(base / "Keria1904xml" / (p.stem + ".xml")).getroot()
    for o in root.iter("object"):
        b = o.find("bndbox")
        x0, y0, x1, y1 = (float(b.findtext(k)) * 2 for k in ("xmin", "ymin", "xmax", "ymax"))
        d.rectangle((x0, y0, x1, y1), outline=GREEN if o.findtext("name") == "Basil" else RED, width=3)
    save(label(im, "kaggle_logiqs_plugs", 18), "src_kaggle_logiqs_plugs.jpg")


# ---------------------------------------------- 4. how one crop is cut out
def crop_steps():
    stem = "00692_jpeg.rf.130b769d31287be11e447401952dc6a1"
    base = DATA / "rf_broccoli_seedling_v1" / "train"
    im = Image.open(base / "images" / f"{stem}.jpg").convert("RGB"); W, H = im.size
    cid, nums = [b for b in yolo(base / "labels" / f"{stem}.txt") if b[0] == 3][0]
    x0, y0, x1, y1 = to_px(nums, W, H)
    side = max(x1 - x0, y1 - y0) * 2.0          # half a cell of border on each side (--pad 0.5)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    sq = (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
    a = im.copy(); d = ImageDraw.Draw(a)
    d.rectangle((x0, y0, x1, y1), outline=YEL, width=3)
    d.rectangle(sq, outline=RED, width=4)
    crop = im.crop(tuple(round(v) for v in sq)).resize((128, 128), Image.BICUBIC).resize((288, 288), Image.NEAREST)
    canvas = Image.new("RGB", (W + 40 + 288, max(H, 288)), "white")
    canvas.paste(a, (0, 0)); canvas.paste(crop, (W + 40, (H - 288) // 2))
    d = ImageDraw.Draw(canvas)
    d.text((W + 40, (H - 288) // 2 - 30), "128 x 128 crop (cell + border), sprouted", font=F(18), fill=(20, 30, 24))
    save(canvas, "crop_steps.jpg")


# ------------------------------------------------ 5. contact sheet of output
def contact_sheet():
    rows = list(csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")))
    groups = {}
    for r in rows:
        groups.setdefault((r["source"], r["class"]), []).append(r)
    random.seed(1)
    keys = sorted(groups); T, N, LW = 80, 9, 270
    sheet = Image.new("RGB", (LW + N * (T + 4), len(keys) * (T + 8) + 6), "white")
    d = ImageDraw.Draw(sheet)
    for i, k in enumerate(keys):
        y = 6 + i * (T + 8)
        col = RED if k[1] == "empty" else GREEN
        d.rectangle((0, y, 8, y + T), fill=col)
        d.text((16, y + 18), k[0], font=F(15), fill=(20, 30, 24))
        d.text((16, y + 42), f"{k[1]}  ({len(groups[k])})", font=F(15), fill=col)
        for j, r in enumerate(random.sample(groups[k], min(N, len(groups[k])))):
            sheet.paste(Image.open(DATA / "cells" / r["file"]).resize((T, T)), (LW + j * (T + 4), y))
    save(sheet, "cells_sheet.jpg")


# ----------------------------------------------------- 6. counts bar chart
def counts_chart():
    s = json.loads((DATA / "cells" / "summary.json").read_text())
    per = s["per_source"]
    names = list(per)
    mx = max(sum(v.values()) for v in per.values())
    Wc, LW, BH = 900, 250, 34
    img = Image.new("RGB", (Wc, 60 + len(names) * (BH + 16) + 40), "white")
    d = ImageDraw.Draw(img)
    d.text((10, 12), "Cell crops per source", font=F(20), fill=(20, 30, 24))
    for i, n in enumerate(names):
        y = 60 + i * (BH + 16)
        e, sp = per[n].get("empty", 0), per[n].get("sprouted", 0)
        k = (Wc - LW - 120) / mx
        d.text((10, y + 8), n, font=F(15), fill=(20, 30, 24))
        d.rectangle((LW, y, LW + e * k, y + BH), fill=RED)
        d.rectangle((LW + e * k, y, LW + (e + sp) * k, y + BH), fill=GREEN)
        d.text((LW + (e + sp) * k + 8, y + 8), f"{e} / {sp}", font=F(15), fill=(20, 30, 24))
    y = 60 + len(names) * (BH + 16) + 6
    d.rectangle((LW, y, LW + 18, y + 18), fill=RED); d.text((LW + 26, y), "empty", font=F(15), fill=(20, 30, 24))
    d.rectangle((LW + 110, y, LW + 128, y + 18), fill=GREEN); d.text((LW + 136, y), "sprouted", font=F(15), fill=(20, 30, 24))
    save(img, "counts_chart.png")


if __name__ == "__main__":
    print("pipeline:", pipeline())
    print("tray warp:", tray_warp())
    source_samples()
    crop_steps()
    contact_sheet()
    counts_chart()
