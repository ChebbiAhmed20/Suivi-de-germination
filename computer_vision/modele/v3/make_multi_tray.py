"""The pictures and scores of the "several trays" part of step_by_step.md (exemples/multi/)."""
import csv
from pathlib import Path

from PIL import Image

from count_trays import count, draw, parse_tray
from make_steps_v3 import DATA, HERE, tally, truth_and_offsets

PHOTOS = [
    ("rf_cabai_v3", "IMG_1607", ["15x7 35,27 176,27 178,402 38,402", "16x8 206,28 347,28 343,400 207,400"]),
    ("rf_cabai_v3", "IMG_1725", ["8x16 22,56 395,58 397,198 19,197", "7x15 21,226 396,223 400,363 20,367"]),
    ("rf_plug_tray_v9", "MVIMG_20250308_102424", [
        "12x6 143,107 455,108 455,587 138,588", "12x3 484,99 641,99 637,571 479,571",
        "1x6 135,616 456,618 456,658 133,656", "1x3 475,590 634,590 633,631 474,631 cut=0,0,1,0"]),
    ("rf_cabai_v3", "IMG_1799", ["7x5 56,22 386,22 388,374 57,374 cut=0,1,1,1"]),
]


def main():
    out = HERE / "exemples" / "multi"
    out.mkdir(parents=True, exist_ok=True)
    manifest = list(csv.DictReader(open(DATA / "cells" / "manifest.csv", encoding="utf-8")))
    for src, name, trays in PHOTOS:
        path = sorted((DATA / src).glob(f"*/images/{name}*"))[0]
        img = Image.open(path).convert("RGB")
        done = [count(img, parse_tray(t)) for t in trays]
        draw(img, done).save(out / f"{name}.jpg", quality=85)
        for i, (t, share, sc, st) in enumerate(done, 1):
            n = {s: sum(v == s for v in st.values()) for s in ("sprouted", "unsure", "empty", "cut")}
            truth, _, off = truth_and_offsets(0, t, path, manifest)
            part = [rk for rk in sc if share[rk] > .03]
            print(name, "tray", i, f"{t.rows}x{t.cols}", n, "partly cut scored", len(part), "grid error", round(sum(off) / len(off), 3) if off else None)
            if truth:
                print("    all   ", tally(st, truth, list(sc)))
                print("    partly", tally(st, truth, part))


if __name__ == "__main__":
    main()
