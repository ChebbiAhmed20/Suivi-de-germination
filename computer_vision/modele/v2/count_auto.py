"""The whole chain with no click: photo -> trays and grids (V2) -> score of every cell (V3).

    python computer_vision/modele/v2/count_auto.py photo.jpg [more photos] [--out folder]

Writes <photo>_auto.jpg and one <photo>_tray<N>.json per tray, in the format of count_trays.py.
A fisheye photo is straightened first (v1/lens.py): the picture and the corners in the JSON are those
of the straight photo, and "lens" holds the number needed to go back.
A tray whose grid is not sure is drawn in grey and is NOT counted: mark it by hand with
computer_vision/modele/v3/count_trays.py.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tray_v2 import HERE, by_both, by_cells, by_trays

sys.path.insert(0, str(HERE.parent / "v3"))
from lens import straight_photo, straighten                                # noqa: E402
from count_trays import count, draw, result                   # noqa: E402
from tray_v0 import font                                      # noqa: E402

WAYS = {"cells": by_cells, "trays": by_trays, "both": by_both}


def auto(img, way="both", lens=None):
    """Returns (photo used, counted trays as in count_trays.count, refused trays). The photo used is
    `img` itself, or the straight one when the lens is a fisheye; every corner refers to it."""
    found = WAYS[way](img) if way == "trays" else WAYS[way](img, lens=lens)
    img, seen, found = flat(img, found)
    return img, [count(img, dict(t, seen=seen)) for t in found if t["ok"]], [t for t in found if not t["ok"]]


def flat(img, found):
    """Straight photo, mask of what the camera really saw, and the trays with their corners in it."""
    lens = next((t["lens"] for t in found if t["lens"]), 0)
    if not lens:
        img.lens, img.move = 0, lambda p: p
        return img, None, found
    a, zoom = straight_photo(img, lens)
    seen, _ = straight_photo(Image.new("L", img.size, 255), lens)
    c = np.array(img.size) / 2
    for t in found:
        p = t["corners"] if t["lens"] else straighten(t["corners"], lens, img.size)
        t.update(corners=(p - c) * zoom + c, lens=lens)
    out = Image.fromarray(a)
    out.lens, out.move = lens, lambda p: (straighten(p, lens, img.size) - c) * zoom + c      # photo -> straight photo
    return out, Image.fromarray(seen), found


def picture(img, done, refused, width=1300):
    out = draw(img, done, width)
    z, d, f = out.width / img.width, ImageDraw.Draw(out), font(24)
    for t in refused:
        c = [(x * z, y * z) for x, y in t["corners"]]
        d.line(c + [c[0]], fill=(150, 150, 150), width=6)
        text = f"Not sure, not counted: {t['reason']}"
        x, y = min(max(6, c[0][0]), out.width - 20 - d.textlength(text, font=f)), min(max(6, c[0][1]), out.height - 40)
        d.rectangle((x, y, x + d.textlength(text, font=f) + 12, y + 32), fill=(90, 90, 90))
        d.text((x + 6, y + 2), text, font=f, fill="white")
    if not done and not refused:
        d.rectangle((0, 0, 330, 34), fill=(90, 90, 90))
        d.text((6, 2), "No tray found", font=f, fill="white")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("photos", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "resultats" / "auto")
    ap.add_argument("--way", choices=WAYS, default="both")
    ap.add_argument("--lens", type=float, help="number of a fixed camera: 0 = normal lens (default: found in each photo)")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for p in a.photos:
        img = Image.open(p).convert("RGB")
        img, done, refused = auto(img, a.way, a.lens)
        for i, x in enumerate(done, 1):
            r = result(p, i, *x)
            r["grid"]["auto"] = True
            r["lens"] = img.lens
            r["model_version"] = "v2-auto+" + r["model_version"]
            (a.out / f"{p.stem}_tray{i}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
            print(f"{p.name} tray {i}: {r['grid']['rows']} x {r['grid']['cols']}, {r['count']} sprouted, "
                  f"{r['unsure_cells']} unsure, {r['empty_cells']} empty")
        for t in refused:
            print(f"{p.name}: a tray was seen but not counted ({t['reason']})")
        if not done and not refused:
            print(f"{p.name}: no tray found")
        picture(img, done, refused).save(a.out / f"{p.stem}_auto.jpg", quality=88)


if __name__ == "__main__":
    main()
