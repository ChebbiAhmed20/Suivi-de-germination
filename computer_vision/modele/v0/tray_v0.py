"""V0 — the skeleton: photo -> tray -> grid -> score per cell. No AI.

    1. You click the 4 corners of the tray (or pass them with --corners).
    2. The tray is straightened (perspective transform).
    3. You give rows x columns; the tray is cut into cells.
    4. Each cell gets a "green score" from 0 to 1: the share of green
       pixels (ExG colour index) in the centre of the cell.
    5. Two thresholds turn the score into empty / unsure / sprouted.

Outputs, in --out (default computer_vision/modele/v0/resultats/):
    <photo>_photo.jpg   the photo with the tray outline and the grid
    <photo>_tray.jpg    the straightened tray, cells coloured by state
    <photo>.json        the result, in the format of the cahier des charges 8.1
    <photo>_cells.csv   one line per cell: row, col, score, state

Usage (from the project folder):
    python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20
    python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 6 --cols 8 --corners "62,50 505,40 500,330 70,335"
    python computer_vision/modele/v0/tray_v0.py photos/*.jpg --rows 11 --cols 20      # one click session per photo

In the click window: click the 4 corners (any order), Backspace = undo,
Enter = accept, Esc = skip the photo. If the tray is cut by the edge of the
photo, click its real corner in the grey margin around the photo: cells that
fall more than 20 % outside the photo are marked "cut", are never scored or counted,
and the result is flagged "tray_incomplete". If the corners were saved before in
<photo>.json, use --reuse to skip clicking.

Needs Pillow and numpy. The click window uses tkinter (included with Python).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

VERSION = "v0-green"
HERE = Path(__file__).resolve().parent

# ------------------------------------------------------------- parameters
DEFAULTS = dict(
    cell_px=64,        # size of one cell after straightening (for scoring)
    inner=0.70,        # only the central 70 % of each cell is scored (walls and neighbours ignored)
    exg_min=0.10,      # a pixel is "green" when ExG = (2G-R-B)/(R+G+B) is above this
    full_green=0.04,   # share of green pixels that gives a score of 1.0 (tuned on public val cells)
    t_empty=0.30,      # score < t_empty  -> empty
    t_sprouted=0.70,   # score > t_sprouted -> sprouted; in between -> unsure
    max_cut=0.20,      # a cell with more than 20 % of its area outside the photo is "cut": not scored
)


# ------------------------------------------------------------- geometry
def order_corners(pts):
    """Return the 4 points as top-left, top-right, bottom-right, bottom-left."""
    p = np.asarray(pts, dtype=float)
    c = p.mean(axis=0)
    ang = np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])
    p = p[np.argsort(ang)]                       # clockwise in image coordinates (y down)
    start = int(np.argmin(p.sum(axis=1)))        # top-left = smallest x + y
    return [tuple(map(float, q)) for q in np.roll(p, -start, axis=0)]


def homography(src, dst):
    """3x3 matrix H with dst ~ H @ src, from 4 point pairs."""
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(h, 1.0).reshape(3, 3)


def apply_h(H, x, y):
    u, v, w = H @ np.array([x, y, 1.0])
    return u / w, v / w


def straighten(img, corners, rows, cols, cell_px):
    """Warp the tray to a rectangle of cols*cell_px x rows*cell_px pixels."""
    W, Hh = cols * cell_px, rows * cell_px
    rect = [(0, 0), (W, 0), (W, Hh), (0, Hh)]
    H_rect_to_img = homography(rect, corners)
    coeffs = (H_rect_to_img / H_rect_to_img[2, 2]).flatten()[:8]
    warped = img.transform((W, Hh), Image.PERSPECTIVE, data=tuple(coeffs), resample=Image.BICUBIC)
    return warped, H_rect_to_img


# ------------------------------------------------------------- scoring
def green_fraction(rgb: np.ndarray, exg_min: float = DEFAULTS["exg_min"]) -> float:
    """Share of green pixels in an RGB array (H x W x 3, uint8)."""
    a = rgb.astype(np.float32)
    s = a.sum(axis=2) + 1e-6
    exg = (2 * a[..., 1] - a[..., 0] - a[..., 2]) / s
    green = (exg > exg_min) & (a[..., 1] > 40)   # ignore very dark pixels
    return float(green.mean())


def score_from_fraction(frac: float, full_green: float = DEFAULTS["full_green"]) -> float:
    return float(min(1.0, frac / full_green))


def state_of(score, t_empty, t_sprouted):
    if score < t_empty:
        return "empty"
    if score > t_sprouted:
        return "sprouted"
    return "unsure"


def outside_mask(img, corners, rows, cols, cell_px):
    """Straightened mask: True where the pixel lies outside the photo."""
    white = Image.new("L", img.size, 255)
    m, _ = straighten(white, corners, rows, cols, cell_px)    # outside the photo -> 0
    return np.asarray(m) < 128


def score_cells(warped, rows, cols, p, outside=None):
    arr = np.asarray(warped.convert("RGB"))
    c = p["cell_px"]
    m = int(round(c * (1 - p["inner"]) / 2))
    cells = []
    for r in range(rows):
        for k in range(cols):
            if outside is not None:
                cut = float(outside[r * c:(r + 1) * c, k * c:(k + 1) * c].mean())
                if cut > p["max_cut"]:
                    # part of the cell is not in the photo: never score it
                    cells.append(dict(row=r + 1, col=k + 1, score=None, state="cut",
                                      green_fraction=None))
                    continue
            block = arr[r * c + m:(r + 1) * c - m, k * c + m:(k + 1) * c - m]
            frac = green_fraction(block, p["exg_min"])
            sc = score_from_fraction(frac, p["full_green"])
            cells.append(dict(row=r + 1, col=k + 1, score=round(sc, 3),
                              state=state_of(sc, p["t_empty"], p["t_sprouted"]),
                              green_fraction=round(frac, 4)))
    return cells


# ------------------------------------------------------------- drawing
COLORS = {"empty": (220, 50, 47), "unsure": (245, 166, 35), "sprouted": (40, 167, 69),
          "cut": (120, 120, 120)}


def font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def draw_tray(img, corners, rows, cols, cells, cell_px=96):
    warped, _ = straighten(img, corners, rows, cols, cell_px)
    over = Image.new("RGBA", warped.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    f = font(max(11, cell_px // 5))
    for c in cells:
        x0, y0 = (c["col"] - 1) * cell_px, (c["row"] - 1) * cell_px
        if c["state"] == "cut":
            d.rectangle((x0, y0, x0 + cell_px, y0 + cell_px), fill=(90, 90, 90, 170))
            for t in range(-cell_px, cell_px, 14):                       # hatching
                d.line([(x0 + max(0, t), y0 + max(0, -t)),
                        (x0 + min(cell_px, cell_px + t), y0 + min(cell_px, cell_px - t))],
                       fill=(200, 200, 200, 160), width=2)
            d.text((x0 + 6, y0 + 5), "cut", font=f, fill="white")
            continue
        d.rectangle((x0 + 3, y0 + 3, x0 + cell_px - 3, y0 + cell_px - 3),
                    outline=COLORS[c["state"]] + (255,), width=4)
        tw = d.textlength(f"{c['score']:.2f}", font=f)
        d.rectangle((x0 + 3, y0 + 3, x0 + 10 + tw, y0 + f.size + 9), fill=COLORS[c["state"]] + (210,))
        d.text((x0 + 6, y0 + 5), f"{c['score']:.2f}", font=f, fill="white")
    return Image.alpha_composite(warped.convert("RGBA"), over).convert("RGB")


def draw_photo(img, corners, rows, cols, H_rect_to_img, cell_px, cells=()):
    out = img.convert("RGBA").copy()
    shade = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(shade)
    for c in cells:
        if c["state"] == "cut":
            x0, y0 = (c["col"] - 1) * cell_px, (c["row"] - 1) * cell_px
            poly = [apply_h(H_rect_to_img, x, y) for x, y in
                    ((x0, y0), (x0 + cell_px, y0), (x0 + cell_px, y0 + cell_px), (x0, y0 + cell_px))]
            ds.polygon(poly, fill=(60, 60, 60, 150))
    out = Image.alpha_composite(out, shade).convert("RGB")
    d = ImageDraw.Draw(out)
    lw = max(2, round(max(out.size) / 400))
    W, Hh = cols * cell_px, rows * cell_px
    for k in range(1, cols):
        d.line([apply_h(H_rect_to_img, k * cell_px, 0), apply_h(H_rect_to_img, k * cell_px, Hh)],
               fill=(255, 210, 0), width=lw)
    for r in range(1, rows):
        d.line([apply_h(H_rect_to_img, 0, r * cell_px), apply_h(H_rect_to_img, W, r * cell_px)],
               fill=(255, 210, 0), width=lw)
    d.line(corners + [corners[0]], fill=(255, 60, 60), width=lw + 2)
    return out


def summary_banner(img, text):
    size = max(14, img.width // 45)
    f = font(size)
    probe = ImageDraw.Draw(img)
    while size > 9 and probe.textlength(text, font=f) > img.width - 16:
        size -= 1
        f = font(size)
    bar = Image.new("RGB", (img.width, f.size + 16), (30, 30, 30))
    ImageDraw.Draw(bar).text((8, 7), text, font=f, fill="white")
    out = Image.new("RGB", (img.width, img.height + bar.height), "white")
    out.paste(bar, (0, 0)); out.paste(img, (0, bar.height))
    return out


# ------------------------------------------------------------- click window
def click_corners(img, title):
    import tkinter as tk
    from PIL import ImageTk

    root = tk.Tk()
    root.title(f"{title} — click the 4 tray corners · Backspace undo · Enter accept · Esc skip")
    sw, sh = root.winfo_screenwidth() - 80, root.winfo_screenheight() - 160
    M = 0.15                      # grey margin around the photo (share of its size), to click
                                  # corners of a tray that continues outside the picture
    scale = min(sw / (img.width * (1 + 2 * M)), sh / (img.height * (1 + 2 * M)),
                1.0 if max(img.size) > 900 else 2.0)
    disp = img.convert("RGB").resize((int(img.width * scale), int(img.height * scale)))
    ox, oy = int(disp.width * M), int(disp.height * M)
    tkimg = ImageTk.PhotoImage(disp)
    cv = tk.Canvas(root, width=disp.width + 2 * ox, height=disp.height + 2 * oy,
                   cursor="crosshair", bg="#555555", highlightthickness=0)
    cv.pack()
    cv.create_image(ox, oy, image=tkimg, anchor="nw")
    cv.create_text(ox, oy - 8, anchor="sw", fill="white", font=("Arial", 11),
                   text="Tray cut by the photo edge? Click its corner in the grey margin.")
    pts, result = [], {"ok": False}

    def redraw():
        cv.delete("m")
        for i, (x, y) in enumerate(pts):
            cv.create_oval(x - 6, y - 6, x + 6, y + 6, outline="red", width=3, tags="m")
            cv.create_text(x + 12, y - 12, text=str(i + 1), fill="red", font=("Arial", 14, "bold"), tags="m")
        if len(pts) == 4:
            o = order_corners(pts)
            cv.create_polygon(*[v for q in o for v in q], outline="yellow", fill="", width=3, tags="m")

    def click(e):
        if len(pts) < 4:
            pts.append((e.x, e.y)); redraw()

    def undo(_):
        if pts:
            pts.pop(); redraw()

    def accept(_):
        if len(pts) == 4:
            result["ok"] = True; root.destroy()

    cv.bind("<Button-1>", click)
    root.bind("<BackSpace>", undo)
    root.bind("<Return>", accept)
    root.bind("<Escape>", lambda _: root.destroy())
    root.mainloop()
    if not result["ok"]:
        return None
    return order_corners([((x - ox) / scale, (y - oy) / scale) for x, y in pts])


# ------------------------------------------------------------- main
def process(path: Path, args, p):
    img = Image.open(path).convert("RGB")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    json_path = out_dir / f"{stem}.json"

    if args.corners:
        pts = [tuple(map(float, q.split(","))) for q in args.corners.split()]
        corners = order_corners(pts)
    elif args.reuse and json_path.exists():
        corners = [tuple(q) for q in json.loads(json_path.read_text(encoding="utf-8"))["tray_corners"]]
    else:
        corners = click_corners(img, path.name)
        if corners is None:
            print(f"  skipped {path.name}")
            return None

    warped, H = straighten(img, corners, args.rows, args.cols, p["cell_px"])
    outside = outside_mask(img, corners, args.rows, args.cols, p["cell_px"])
    cells = score_cells(warped, args.rows, args.cols, p, outside)
    n = {s: sum(c["state"] == s for c in cells) for s in COLORS}
    total = len(cells)
    visible = total - n["cut"]
    expected = round(sum(c["score"] for c in cells if c["score"] is not None), 1)

    result = {
        "scan_id": f"{datetime.now():%Y-%m-%dT%H-%M-%S}_{stem}",
        "order_id": None,
        "tray_id": None,
        "image": str(path),
        "tray_corners": [[round(x, 1), round(y, 1)] for x, y in corners],
        "grid": {"rows": args.rows, "cols": args.cols, "auto": False},
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": n["sprouted"],
        "empty_cells": n["empty"],
        "unsure_cells": n["unsure"],
        "cut_cells": n["cut"],
        "visible_cells": visible,
        "emergence_rate": round(n["sprouted"] / visible, 3) if visible else None,
        "expected_count": expected,
        "thresholds": {"empty": p["t_empty"], "sprouted": p["t_sprouted"]},
        "cells": [{k: c[k] for k in ("row", "col", "score", "state")} for c in cells],
        "flagged": n["cut"] > 0,
        "flag_reason": "tray_incomplete" if n["cut"] else None,
        "model_version": VERSION,
        "params": {k: p[k] for k in ("cell_px", "inner", "exg_min", "full_green", "max_cut")},
        "device_id": "pc",
    }
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    with open(out_dir / f"{stem}_cells.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["row", "col", "score", "state", "green_fraction"])
        w.writeheader(); w.writerows(cells)

    text = (f"{args.rows} x {args.cols} = {total} cells | sprouted {n['sprouted']} | "
            f"unsure {n['unsure']} | empty {n['empty']} | sum of scores {expected}")
    if n["cut"]:
        text += f" | cut {n['cut']} (not counted)"
    summary_banner(draw_photo(img, corners, args.rows, args.cols, H, p["cell_px"], cells), text) \
        .save(out_dir / f"{stem}_photo.jpg", quality=90)
    summary_banner(draw_tray(img, corners, args.rows, args.cols, cells), text) \
        .save(out_dir / f"{stem}_tray.jpg", quality=90)
    print(f"  {path.name}: {text}")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("photos", nargs="+", help="photo file(s); wildcards allowed")
    ap.add_argument("--rows", type=int, required=True)
    ap.add_argument("--cols", type=int, required=True)
    ap.add_argument("--corners", help='4 corners "x,y x,y x,y x,y" in photo pixels, may be outside the '
                    'photo (write --corners="..." if the first value is negative); one photo only')
    ap.add_argument("--reuse", action="store_true", help="reuse corners saved in an earlier <photo>.json")
    ap.add_argument("--out", default=str(HERE / "resultats"))
    for k, v in DEFAULTS.items():
        ap.add_argument("--" + k.replace("_", "-"), type=type(v), default=v)
    args = ap.parse_args(argv)
    p = {k: getattr(args, k) for k in DEFAULTS}

    paths = [Path(q) for pat in args.photos for q in (glob.glob(pat) or [pat])]
    if args.corners and len(paths) != 1:
        sys.exit("--corners works with one photo only")
    for path in paths:
        if not path.exists():
            print(f"  not found: {path}"); continue
        process(path, args, p)
    print(f"Results in {args.out}")


if __name__ == "__main__":
    main()
