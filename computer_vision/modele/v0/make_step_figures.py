"""Show every step of V0 on 5 different photos, one row of pictures per photo.

    python computer_vision/modele/v0/make_step_figures.py

Writes computer_vision/modele/v0/exemples/steps/photo<N>_steps.jpg (one per photo) and
steps_overview.jpg (all 5). The corners and rows x columns below are what a
person clicks and types in V0.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tray_v0 import (DEFAULTS, COLORS, apply_h, draw_tray, font, homography, order_corners,
                     outside_mask, score_cells, straighten)

HERE = Path(__file__).resolve().parent
DATA = HERE.parent.parent / "donnees"
OUT = HERE / "exemples" / "steps"

EXAMPLES = [
    dict(title="Rockwool tray, top row cut by the photo",
         path="rf_cabai_v3/train/images/IMG_1775_JPG.rf.e68aabb6cc64b9fc9ba33ed83a3e4a5d.jpg",
         corners=[(0, -14), (410, -14), (410, 400), (0, 400)], rows=11, cols=8),
    dict(title="Another rockwool tray, bottom row slightly cut",
         path="rf_cabai_v3/test/images/IMG_1771_JPG.rf.12eda57b252ecbdc6abe0a7a67ce79e5.jpg",
         corners=[(18, 38), (410, 38), (410, 420), (18, 420)], rows=11, cols=8),
    dict(title="Plug tray between other trays",
         path="rf_plug_tray_v9/test/images/MVIMG_20250308_100801_jpg.rf.03e20bc5a48a2b8f6dcd021da5bd547c.jpg",
         corners=[(165, 100), (466, 100), (472, 548), (170, 548)], rows=10, cols=5),
    dict(title="Fisheye camera, seedlings with leaves",
         path="rf_plant_trays_v1/test/images/0630_020724_jpg.rf.0030ddb71a7ee3eb458669339f6f43d1.jpg",
         corners=[(115, 88), (743, 92), (732, 480), (128, 477)], rows=5, cols=8),
    dict(title="Photo taken at an angle (simulated, about 40 degrees)",
         path="rf_cabai_v3/train/images/IMG_1775_JPG.rf.e68aabb6cc64b9fc9ba33ed83a3e4a5d.jpg",
         corners=[(0, -14), (410, -14), (410, 400), (0, 400)], rows=11, cols=8,
         tilt=[(420, 140), (1010, 230), (1300, 1020), (110, 900)]),
]

PANEL_H = 300
STEP_NAMES = ["1. Photo", "2. Click the 4 corners", "3. Straighten",
              "4. Grid (grey = cut)", "5. Each cell + border", "6. Score per cell"]


def tilted(img, dst, corners):
    """Simulate a camera at an angle: the photo's corners go to `dst`."""
    W, H = img.size
    src = [(0, 0), (W, 0), (W, H), (0, H)]
    back = homography(dst, src)
    out = img.transform((1400, 1100), Image.PERSPECTIVE,
                        data=tuple((back / back[2, 2]).flatten()[:8]),
                        resample=Image.BICUBIC, fillcolor=(235, 235, 235))
    fwd = homography(src, dst)
    return out, [apply_h(fwd, x, y) for x, y in corners]


def fit(im, h=PANEL_H):
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def corners_panel(img, corners):
    pad = round(0.06 * max(img.size))                 # show corners outside the photo too
    out = Image.new("RGB", (img.width + 2 * pad, img.height + 2 * pad), (85, 85, 85))
    out.paste(img, (pad, pad))
    d = ImageDraw.Draw(out)
    pts = [(x + pad, y + pad) for x, y in corners]
    lw = max(2, round(max(out.size) / 200))
    d.line(pts + [pts[0]], fill=(255, 60, 60), width=lw)
    r = lw * 3
    for i, (x, y) in enumerate(pts):
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 60, 60), outline="white", width=max(1, lw // 2))
        d.text((x + r + 2, y - 3 * r), str(i + 1), font=font(max(14, lw * 7)), fill=(255, 230, 0))
    return out


def grid_panel(warped, rows, cols, cells, c):
    g = warped.convert("RGBA")
    o = Image.new("RGBA", g.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    for cell in cells:
        if cell["state"] == "cut":
            x0, y0 = (cell["col"] - 1) * c, (cell["row"] - 1) * c
            d.rectangle((x0, y0, x0 + c, y0 + c), fill=(70, 70, 70, 190))
    for k in range(1, cols):
        d.line([(k * c, 0), (k * c, rows * c)], fill=(255, 210, 0, 255), width=3)
    for r in range(1, rows):
        d.line([(0, r * c), (cols * c, r * c)], fill=(255, 210, 0, 255), width=3)
    return Image.alpha_composite(g, o).convert("RGB")


def border_crops(img, corners, rows, cols, cells, c=128):
    """3 cells cut with half a cell of border, as the model will see them (V3)."""
    H = homography([(0, 0), (cols, 0), (cols, rows), (0, rows)], corners)   # grid units -> photo
    scored = [x for x in cells if x["state"] != "cut"]
    pick = []
    for want in ("sprouted", "empty", "unsure"):
        cand = [x for x in scored if x["state"] == want]
        if cand:
            pick.append(cand[len(cand) // 2])
    for x in scored:
        if len(pick) >= 3:
            break
        if x not in pick:
            pick.append(x)
    tiles = []
    for cell in pick[:3]:
        r0, k0 = cell["row"] - 1.5, cell["col"] - 1.5                    # half a cell of border
        rect = [(0, 0), (2 * c, 0), (2 * c, 2 * c), (0, 2 * c)]
        src = [apply_h(H, k0, r0), apply_h(H, k0 + 2, r0), apply_h(H, k0 + 2, r0 + 2), apply_h(H, k0, r0 + 2)]
        back = homography(rect, src)
        t = img.transform((2 * c, 2 * c), Image.PERSPECTIVE, data=tuple((back / back[2, 2]).flatten()[:8]),
                          resample=Image.BICUBIC).resize((c, c), Image.LANCZOS)
        d = ImageDraw.Draw(t)
        d.rectangle((c // 4, c // 4, 3 * c // 4, 3 * c // 4), outline=(255, 210, 0), width=2)
        d.rectangle((0, c - 18, c, c), fill=COLORS[cell["state"]])
        d.text((4, c - 17), f"r{cell['row']} c{cell['col']}  {cell['score']:.2f}", font=font(13), fill="white")
        tiles.append(t)
    out = Image.new("RGB", (c, 3 * c + 8), "white")
    for i, t in enumerate(tiles):
        out.paste(t, (0, i * (c + 4)))
    return out


def one_example(ex, n):
    img = Image.open(DATA / ex["path"]).convert("RGB")
    corners = order_corners(ex["corners"])
    if "tilt" in ex:
        img, corners = tilted(img, ex["tilt"], corners)
        corners = order_corners(corners)
    rows, cols, c = ex["rows"], ex["cols"], DEFAULTS["cell_px"]
    p = dict(DEFAULTS)
    warped, _ = straighten(img, corners, rows, cols, c)
    outside = outside_mask(img, corners, rows, cols, c)
    if "tilt" in ex:                        # the grey fill is "outside the real photo" too
        a = np.asarray(warped).astype(int)
        outside = outside | (np.abs(a - 235).sum(axis=2) < 12)
    cells = score_cells(warped, rows, cols, p, outside)
    n_state = {s: sum(x["state"] == s for x in cells) for s in COLORS}

    panels = [img, corners_panel(img, corners), warped,
              grid_panel(warped, rows, cols, cells, c),
              border_crops(img, corners, rows, cols, cells),
              draw_tray(img, corners, rows, cols, cells, cell_px=72)]
    panels = [fit(q) for q in panels]
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    widths = [max(q.width, round(probe.textlength(t, font=font(16))) + 6) for t, q in zip(STEP_NAMES, panels)]

    gap, head = 12, 34
    W = sum(widths) + gap * (len(panels) + 1)
    sheet = Image.new("RGB", (W, PANEL_H + 2 * head + 8), "white")
    d = ImageDraw.Draw(sheet)
    summary = (f"Photo {n}: {ex['title']}  |  {rows} x {cols} = {rows * cols} cells  |  "
               f"sprouted {n_state['sprouted']}, unsure {n_state['unsure']}, empty {n_state['empty']}, "
               f"cut {n_state['cut']} (not counted)")
    d.text((gap, 6), summary, font=font(20), fill=(20, 20, 20))
    x = gap
    for name, q, w in zip(STEP_NAMES, panels, widths):
        d.text((x, head + 2), name, font=font(16), fill=(60, 60, 60))
        sheet.paste(q, (x + (w - q.width) // 2, 2 * head))
        x += w + gap
    return sheet, n_state


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sheets = []
    for n, ex in enumerate(EXAMPLES, 1):
        s, st = one_example(ex, n)
        s.save(OUT / f"photo{n}_steps.jpg", quality=86)
        sheets.append(s)
        print(f"photo {n}: {ex['title']}: {st}")
    W = max(s.width for s in sheets)
    ov = Image.new("RGB", (W, sum(s.height + 10 for s in sheets)), (235, 235, 235))
    y = 0
    for s in sheets:
        ov.paste(s, (0, y)); y += s.height + 10
    ov.save(OUT / "steps_overview.jpg", quality=82)
    print("Written to", OUT)


if __name__ == "__main__":
    main()
