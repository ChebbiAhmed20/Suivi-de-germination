"""Training images for the two candidates of V2 (YOLO format), from computer_vision/donnees/tray_grids.csv.

    python computer_vision/modele/v2/build_v2_data.py

Writes computer_vision/donnees/v2_trays/ : the outline of the tray          (candidate A, segmentation)
       computer_vision/donnees/v2_cells/ : a box on every cell of the tray  (candidate B, detection)
The fisheye trays are in both sets, with cell boxes that follow the curved grid. All fisheye photos
come from one kind of camera and one kind of tray, so one normal training photo in three is also
added curved on purpose (bend), with a random lens: the model must learn the lens, not that tray.
Train and val trays only: the test trays are never copied here.
"""
import csv
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "donnees"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "modele" / "v1"))
from build_tray_grids import labels                           # noqa: E402
from lattice import project                                   # noqa: E402
from lens import curve, straighten                            # noqa: E402


# Parts of the plug-tray TRAINING photos that show only the ground: time in the photo name, box in pixels
GROUND = [("100801", (0, 64, 125, 640)), ("103856", (0, 0, 100, 640)), ("105755", (0, 40, 100, 640)),
          ("105938", (0, 594, 640, 640)), ("100553", (0, 528, 640, 640)), ("101648", (0, 588, 640, 640)),
          ("102143", (492, 60, 640, 640)), ("102152", (0, 562, 640, 640)), ("102608", (0, 578, 640, 640)),
          ("105826", (0, 0, 92, 640)), ("105523", (70, 0, 640, 55)), ("101909", (0, 0, 640, 36))]


def ground(size, photos):
    """A picture of bare ground: one of the pieces above, enlarged and repeated with mirrors."""
    name, box = random.choice(GROUND)
    p = next(q for q in photos if f"MVIMG_20250308_{name}" in q)
    g = Image.open(DATA / p).convert("RGB").crop(box)
    k = random.uniform(1, 2.5)
    a = np.asarray(g.resize((int(g.width * k), int(g.height * k))))
    a = np.concatenate([a, a[:, ::-1]], 1)
    a = np.concatenate([a, a[::-1]], 0)
    a = np.tile(a, (size[1] // a.shape[0] + 2, size[0] // a.shape[1] + 2, 1))
    y, x = random.randrange(a.shape[0] - size[1]), random.randrange(a.shape[1] - size[0])
    return Image.fromarray(a[y:y + size[1], x:x + size[0]])


def cell_centres(c, rows, cols):
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [cols, 0], [cols, rows], [0, rows]]), np.float32(c))
    k, r = np.meshgrid(np.arange(cols) + .5, np.arange(rows) + .5)
    return project(H, np.c_[k.ravel(), r.ravel()])


def bend(img, k):
    """A normal photo as a fisheye lens would show it, and the function that moves its points."""
    a = np.asarray(img)
    h, w = a.shape[:2]
    c, z = np.array([w, h]) / 2, 1 + k                          # the corners of the photo stay in place
    x, y = np.meshgrid(np.arange(w, dtype=float), np.arange(h, dtype=float))
    m = ((straighten(np.stack([x, y], -1), k, (w, h)) - c) * z + c).astype(np.float32)
    out = Image.fromarray(cv2.remap(a, m[..., 0], m[..., 1], cv2.INTER_LINEAR))
    return out, lambda p: curve((np.asarray(p, float) - c) / z + c, k, (w, h))


def bend_boxes(lines, move, W, H):
    out = []
    for l in lines:
        x, y, w, h = [float(v) for v in l.split()[1:]]
        q = move(np.array([(x + a * w / 2, y + b * h / 2) for a, b in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))]) * [W, H])
        a, b = np.clip(q.min(0), 0, [W, H]), np.clip(q.max(0), 0, [W, H])
        if (b - a).min() > 3:
            (cx, cy), (bw, bh) = (a + b) / 2 / [W, H], (b - a) / [W, H]
            out.append(f"0 {cx:.5f} {cy:.5f} {bw:.5f} {bh:.5f}")
    return out


def along(q):
    return np.concatenate([a + (b - a) * np.linspace(0, 1, 12, endpoint=False)[:, None] for a, b in zip(q, np.roll(q, -1, 0))])


def main():
    random.seed(0)
    for d in ("v2_trays", "v2_cells"):
        shutil.rmtree(DATA / d, ignore_errors=True)
        for s in ("train", "val"):
            for k in ("images", "labels"):
                (DATA / d / k / s).mkdir(parents=True)
        (DATA / d / "data.yaml").write_text(
            f"path: {(DATA / d).as_posix()}\ntrain: images/train\nval: images/val\nnames: [{d[3:-1]}]\n")
    photos = defaultdict(list)
    for t in csv.DictReader(open(DATA / "tray_grids.csv", encoding="utf-8")):
        t["c"] = np.array([list(map(float, p.split(","))) for p in t["corners"].split()])
        photos[t["photo"]].append(t)
    n = defaultdict(int)

    def save(d, split, name, img, lines):
        img.save(DATA / d / "images" / split / f"{name}.jpg", quality=93)
        (DATA / d / "labels" / split / f"{name}.txt").write_text("\n".join(lines))
        n[d, split] += 1

    for photo, trays in photos.items():
        src, split = trays[0]["source"], trays[0]["split"]
        if split == "test":
            continue
        p = DATA / photo
        img = Image.open(p).convert("RGB")
        W, H = img.size
        name = f"{src}_{p.stem}"
        # A. outline of the tray. Close-ups of a part of a tray are left out: they show no outline
        if src == "cabai":
            whole = [t for t in trays if int(t["rows"]) * int(t["cols"]) >= 56]
            poly = [t["c"] / [W, H] for t in whole]
        else:
            poly = [np.reshape(b[1:], (-1, 2)) for b in labels(p) if b[0] == 0 and len(b) > 9]
        if poly:
            save("v2_trays", split, name, img,
                 ["0 " + " ".join(f"{v:.5f}" for v in np.clip(q, 0, 1).ravel()) for q in poly])
            if src != "plant" and split == "train" and n["bent", src] * 3 < n["seen", src]:
                n["bent", src] += 1
                b, move = bend(img, random.uniform(-.42, -.15))
                save("v2_trays", split, name + "_bent", b,
                     ["0 " + " ".join(f"{v:.5f}" for v in np.clip(move(along(q * [W, H])) / [W, H], 0, 1).ravel()) for q in poly])
            n["seen", src] += 1
        # B. one box per cell
        lines = []
        if src == "plant":
            # the basil covers the grid after a while; keep the photos where the cells can still be seen
            a = np.asarray(img).astype(float)
            t, k = trays[0], float(trays[0]["lens"])
            rim = np.float32(poly[0] * [W, H])
            m = Image.new("L", img.size, 0)
            ImageDraw.Draw(m).polygon([tuple(q) for q in rim.mean(0) + (rim - rim.mean(0)) * 1.01], fill=255)
            green = (a[..., 1] > 1.12 * np.maximum(a[..., 0], a[..., 2]))[np.asarray(m) > 0].mean()
            n["plant seen"] += 1
            if green > .30 or (split == "train" and n["plant seen"] % 2):
                continue
            G = cv2.getPerspectiveTransform(np.float32([[0, 0], [8, 0], [8, 5], [0, 5]]), np.float32(t["c"]))
            for r in range(5):
                for c in range(8):
                    q = curve(project(G, [(c + u, r + v) for u, v in ((.07, .07), (.5, .07), (.93, .07), (.93, .5), (.93, .93), (.5, .93), (.07, .93), (.07, .5))]), k, (W, H))
                    (x0, y0), (x1, y1) = q.min(0), q.max(0)
                    lines.append(f"0 {(x0 + x1) / 2 / W:.5f} {(y0 + y1) / 2 / H:.5f} {(x1 - x0) / W:.5f} {(y1 - y0) / H:.5f}")
            save("v2_cells", split, name, Image.composite(img, ground(img.size, photos), m), lines)
            continue
        if src == "cabai":
            box = np.array([b[1:] for b in labels(p) if len(b) == 5 and b[0] != 1])
            if len(box) < 4:
                continue
            bw, bh = np.median(box[:, 2] * W), np.median(box[:, 3] * H)
        for t in trays:
            r, k = int(t["rows"]), int(t["cols"])
            ctr = cell_centres(t["c"], r, k)
            if src == "plug":
                bw = .85 * np.hypot(*(t["c"][1] - t["c"][0])) / k
                bh = .85 * np.hypot(*(t["c"][3] - t["c"][0])) / r
            for x, y in ctr:
                x0, y0, x1, y1 = max(x - bw / 2, 0), max(y - bh / 2, 0), min(x + bw / 2, W), min(y + bh / 2, H)
                if x1 - x0 > .4 * bw and y1 - y0 > .4 * bh:
                    lines.append(f"0 {(x0 + x1) / 2 / W:.5f} {(y0 + y1) / 2 / H:.5f} {(x1 - x0) / W:.5f} {(y1 - y0) / H:.5f}")
        if src == "plug":
            # the neighbouring trays have no labels: replace them with real ground
            m = Image.new("L", img.size, 0)
            c = trays[0]["c"]
            ImageDraw.Draw(m).polygon([tuple(q) for q in c.mean(0) + (c - c.mean(0)) * 1.02], fill=255)
            for v in range(2 if split == "train" else 1):
                save("v2_cells", split, f"{name}_{v}", Image.composite(img, ground(img.size, photos), m), lines)
                if v == 1 and n["bent cells", src] * 3 < n["seen cells", src]:
                    n["bent cells", src] += 1
                    b, move = bend(Image.composite(img, ground(img.size, photos), m), random.uniform(-.42, -.15))
                    save("v2_cells", split, f"{name}_bent", b, bend_boxes(lines, move, W, H))
            n["seen cells", src] += 1
            continue
        save("v2_cells", split, name, img, lines)
        if split == "train" and n["bent cells", src] * 3 < n["seen cells", src]:
            n["bent cells", src] += 1
            b, move = bend(img, random.uniform(-.42, -.15))
            save("v2_cells", split, name + "_bent", b, bend_boxes(lines, move, W, H))
        n["seen cells", src] += 1
    print(dict(n))


if __name__ == "__main__":
    main()
