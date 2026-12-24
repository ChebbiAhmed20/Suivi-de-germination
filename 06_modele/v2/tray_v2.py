"""V2: find the trays of a photo and their grid, with no click and nothing to type.

Three ways, compared by evaluate_v2.py:
  cells  a detector finds every cell; regular grids are fitted through the cells (lattice.py).
         Gives the trays, their corners and rows x columns in one go.
  both   the same, but the cells are first shared between the trays with the outlines of the second
         model: trays that touch have almost the same step between them as between two cells.
  trays  a model draws the outline of the tray; its 4 corners go to V1 (grid_v1.py).

Every tray comes back as dict(rows, cols, corners, lens, ok, reason, ...). ok = False means "do not
count this one without a person". lens = 0 for a normal photo. For a fisheye photo the corners are
those of the STRAIGHT photo (lens.py), because no straight grid fits the curved one.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v1"))
from grid_v1 import find_grid                                 # noqa: E402
from lattice import corners, fit_grids, project               # noqa: E402
from lens import curve, straighten                            # noqa: E402

WEIGHTS = {"cells": HERE / "weights" / "v2_cells.pt", "trays": HERE / "weights" / "v2_trays.pt"}
CONF = .45
MIN_FILLED, MAX_ERROR = .80, .12          # a grid with more holes, or less regular, is not trusted
LOWER = (.40, .25)                        # inside an outline without a clear grid, look again with these
WEAK = .10                                # sure enough for a row that a good grid already announces
MIN_LINE = .60                            # share of the cells of that row that must be seen
RIM = .75                                 # more room than this between grid and outline (in cells): row missing?
LENSES = (0, -.1, -.2, -.3, -.4)
MAX_LOST = .20                            # cells around the grid that fit no grid, for one cell in it
_models = {}


def model(what, weights=None):
    from ultralytics import YOLO
    w = str(weights or WEIGHTS[what])
    if w not in _models:
        _models[w] = YOLO(w)
    return _models[w]


def trim(g):
    """Remove the outer rows and columns where the detector saw less than half of the cells."""
    keys = set(g["cells"])
    r0, r1, k0, k1 = 0, g["rows"] - 1, 0, g["cols"] - 1
    while r1 > r0 and k1 > k0:
        row = lambda r: sum((r, k) in keys for k in range(k0, k1 + 1)) / (k1 - k0 + 1)
        col = lambda k: sum((r, k) in keys for r in range(r0, r1 + 1)) / (r1 - r0 + 1)
        side = min((row(r0), 0), (row(r1), 1), (col(k0), 2), (col(k1), 3))
        if side[0] >= .5:
            break
        if side[1] == 0: r0 += 1
        elif side[1] == 1: r1 -= 1
        elif side[1] == 2: k0 += 1
        else: k1 -= 1
    cells = {(r - r0, k - k0): i for (r, k), i in g["cells"].items() if r0 <= r <= r1 and k0 <= k <= k1}
    H = g["H"] @ np.array([[1, 0, k0], [0, 1, r0], [0, 0, 1.]])
    rows, cols = r1 - r0 + 1, k1 - k0 + 1
    return dict(g, H=H / H[2, 2], rows=rows, cols=cols, cells=cells, filled=len(cells) / rows / cols)


def outlines(img, weights=None, conf=.5):
    """Tray outlines (polygons in photo pixels), surest first."""
    res = model("trays", weights).predict(img, imgsz=640, conf=conf, verbose=False)[0]
    return [np.float32(p) for p in (res.masks.xy if res.masks is not None else []) if len(p) >= 4]


def by_both(img, lens=None):
    polys = outlines(img)
    found = by_cells(img, split=polys, lens=lens)
    # An outline without a clear grid of cells: V1 proposes one, but it is not counted without a person.
    # Tried on train and val photos: accepted by itself, it was wrong for 1 fisheye tray in 4 and
    # brought almost nothing on the other photos.
    for poly in polys:
        middle = [curve(f["corners"].mean(0), f["lens"], img.size) for f in found]
        if not any(cv2.pointPolygonTest(poly, tuple(map(float, m)), False) >= 0 for m in middle):
            found.append(dict(from_outline(img, poly), ok=False, reason="only the outline is clear"))
    return found


def by_cells(img, weights=None, conf=CONF, split=(), lens=None):
    """lens: the known number of a fixed camera (0 = normal lens), or None to look for it."""
    res = model("cells", weights).predict(img, imgsz=640, conf=min(WEAK, conf), iou=.5, max_det=800, verbose=False)[0]
    b, sure = res.boxes.xywh.cpu().numpy()[:, :2], res.boxes.conf.cpu().numpy()
    weak = b
    levels = []
    for c in (conf, *[x for x in LOWER if x < conf and split]):
        b = weak[sure >= c]
        left, parts, polys = np.arange(len(b)), [], []
        for poly in split:
            inside = np.array([cv2.pointPolygonTest(poly, tuple(map(float, b[i])), False) >= 0 for i in left], bool)
            if inside.sum() >= 12:
                parts.append(left[inside]); polys.append(poly)
                left = left[~inside]
        k, grids = _lens(b, parts, left, img.size) if lens is None else (lens, _grids(straighten(b, lens, img.size), parts, left))
        levels.append(dict(b=b, parts=parts, left=left, polys=polys, lens=k, grids=grids,
                           good=sum(len(g["cells"]) for g in grids if g["why"] is None)))
    # the lens belongs to the camera: one value for the photo, from the level that explains most cells
    lens = max(levels, key=lambda v: v["good"])["lens"]
    grids, polys = None, []
    for v in levels:
        new = v["grids"] if v["lens"] == lens else _grids(straighten(v["b"], lens, img.size), v["parts"], v["left"])
        new = [dict(g, poly=v["polys"][g["part"]] if g["part"] < len(v["polys"]) else None) for g in new]
        if grids is None:
            grids = new
            continue
        for poly in split:                        # an outline still without a good grid takes the one of this level
            if any(g["poly"] is poly and g["why"] is None for g in grids):
                continue
            better = [g for g in new if g["poly"] is poly and g["why"] is None]
            if better:
                grids = [g for g in grids if g["poly"] is not poly] + better
    out = []
    pts = straighten(weak, lens, img.size)
    for g in grids:
        if g["why"] is None:
            others = [h for h in grids if h is not g and h["why"] is None]
            poly = None if g["poly"] is None else straighten(g["poly"], lens, img.size)
            g = complete(g, pts, sure >= conf, others, poly, lens, img.size)
        out.append(dict(rows=g["rows"], cols=g["cols"], corners=corners(g), lens=round(float(lens), 3), ok=g["why"] is None,
                        reason=g["why"], added=g.get("added", 0), filled=round(g["filled"], 2), error=round(g["error"], 3)))
    return out


def _lens(b, parts, left, size):
    """The lens that puts the cells best in line. A normal lens unless a curved one puts clearly more
    cells in good grids, or the same cells clearly better in line."""
    tried = [(k, _grids(straighten(b, k, size), parts, left)) for k in LENSES]
    lens, grids = max(tried, key=lambda t: _value(t[1]))
    if lens and _value(grids) < _value(tried[0][1]) + .02:
        return tried[0]
    if lens:
        fine = [(k, _grids(straighten(b, k, size), parts, left)) for k in lens + np.linspace(-.075, .075, 7)]
        return max(fine, key=lambda t: _value(t[1]))
    return lens, grids


def _value(grids):
    """How good a set of grids is: cells in good grids, less for cells out of line."""
    good = [g for g in grids if g["why"] is None]
    total = sum(len(g["cells"]) for g in grids) or 1
    return sum(len(g["cells"]) * (1 - 2 * g["error"]) for g in good) / total + len(good) * 1e-6


def _grids(b, parts, left):
    """Regular grids through the cells, one or more per part; "why" says what is wrong with one."""
    grids = []
    for n, ids in enumerate(parts + [left]):
        for g in fit_grids(b[ids], min_cells=6) if len(ids) >= 6 else []:
            g = trim(g)
            g["cells"] = {rk: int(ids[i]) for rk, i in g["cells"].items()}
            # inside an outline only the cells of that outline can contradict the grid
            g["around"] = set(ids.tolist()) if n < len(parts) else set(range(len(b)))
            g["part"] = n
            grids.append(g)
    grids = [g for g in grids if len(g["cells"]) >= 6 and min(g["rows"], g["cols"]) >= 2]
    for g in grids:
        g["why"] = ("grid with holes" if g["filled"] < MIN_FILLED else
                    "cells not aligned" if g["error"] > MAX_ERROR else None)
    # cells just around or inside a grid that fit no good grid: loose cubes, or a grid seen wrong.
    # A grid refused here can make its neighbour doubtful too, so look again until nothing changes
    while True:
        placed = {i for g in grids if not g["why"] for i in g["cells"].values()}
        bad = []
        for g in grids:
            lost = b[sorted(g["around"] - placed)]
            if g["why"] or not len(lost):
                continue
            q = project(np.linalg.inv(g["H"]), lost)
            n = ((q > -1.6) & (q < np.array([g["cols"], g["rows"]]) + .6)).all(1).sum()
            if n > MAX_LOST * len(g["cells"]):
                bad.append(g)
        if not bad:
            return grids
        for g in bad:
            g["why"] = "cells around do not fit"


SIDES = {"top": (1, -1), "bottom": (1, 1), "left": (0, -1), "right": (0, 1)}


def complete(g, weak, sure, others, poly, lens, size):
    """Look for a row or column that was missed at the edge of a good grid.
    1. A line of cells just outside is added when most of its cells were seen. Weakly seen cells count
       only inside the outline of the tray (a rack beside the tray looks a little like cells); surely
       seen cells also count outside it, because the outline sometimes stops one row too early.
    2. If the outline of the tray still leaves room for a line, the tray is not counted: ask a person."""
    g = dict(g, added=0)
    taken = [project(np.linalg.inv(h["H"]), weak) for h in others]
    free = np.ones(len(weak), bool)
    for h, q in zip(others, taken):
        free &= ~((q > -.5) & (q < np.array([h["cols"], h["rows"]]) - .5)).all(1)
    weak, sure = weak[free], sure[free]

    def seen_in(cells, pts):
        """Which cells of a line have a detection on them, and how far off the line they lie."""
        if not len(pts):
            return np.zeros(len(cells), bool), np.zeros((len(cells), 2))
        d = project(np.linalg.inv(g["H"]), pts)[None] - cells[:, None]
        d = d[np.arange(len(cells)), np.hypot(*np.moveaxis(d, 2, 0)).argmin(1)]
        return np.hypot(*d.T) < .3, d

    for name, (ax, way) in SIDES.items():
        for _ in range(3):
            n = np.array([g["cols"], g["rows"]])
            line = n[ax] if way > 0 else -1
            cells = np.array([(line, i) if ax == 0 else (i, line) for i in range(n[1 - ax])], float)
            at = curve(project(g["H"], cells), lens, size)
            seen = ((at > 0) & (at < np.array(size))).all(1)
            if seen.mean() < .8:
                break
            inside = poly is None or np.mean([cv2.pointPolygonTest(np.float32(poly), tuple(map(float, q)), False) >= 0
                                              for q in project(g["H"], cells)]) >= .8
            hit, d = seen_in(cells, weak if inside else weak[sure])
            hit &= seen
            # a line of the next tray is a little further away than a line of this one
            if hit.sum() < max(2, MIN_LINE * seen.sum()) or abs(np.median(d[hit, ax])) > .13:
                break
            if way < 0:
                move = np.eye(3); move[ax, 2] = -1
                g["H"] = g["H"] @ move
                g["H"] = g["H"] / g["H"][2, 2]
            g["cols" if ax == 0 else "rows"] += 1
            g["added"] += 1
    if poly is not None:
        n = np.array([g["cols"], g["rows"]])
        rim = dense(poly)
        q = project(np.linalg.inv(g["H"]), rim) + .5                    # 0 .. cols, 0 .. rows inside the grid
        at = curve(rim, lens, size)
        cut = ((at < .02 * np.array(size)) | (at > .98 * np.array(size))).any(1)      # the photo ends here, not the tray
        for name, (ax, way) in SIDES.items():
            mid = (q[:, 1 - ax] > .2 * n[1 - ax]) & (q[:, 1 - ax] < .8 * n[1 - ax]) & ((q[:, ax] > n[ax] / 2) == (way > 0))
            if mid.sum() < 3:
                continue
            room = np.median(q[mid, ax] - n[ax] if way > 0 else -q[mid, ax])
            k = n[ax] - 1 if way > 0 else 0
            edge = np.array([(k, i) if ax == 0 else (i, k) for i in range(n[1 - ax])], float)
            if room < -.4 and cut[mid].mean() < .3 and seen_in(edge, weak[sure])[0].mean() < MIN_LINE:
                g["why"] = "grid larger than the tray"
            if room > RIM:
                g["why"] = f"a {'row' if ax else 'column'} may be missing, {name}"
    return g


def dense(poly):
    return np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / 8)))[:, None]
                           for a, b in zip(poly, np.roll(poly, -1, 0))])


def from_outline(img, poly):
    sys.path.insert(0, str(HERE.parents[1] / "05_scripts"))
    from build_tray_grids import quad
    c = quad(poly)
    r, k, info = find_grid(img, c)
    return dict(lens=0, rows=info["rows"], cols=info["cols"], corners=c, ok=r is not None,
                reason=None if r else "grid not found", **{x: round(info[x], 3) for x in ("score", "lead")})


def by_trays(img, weights=None, conf=.5):
    return [from_outline(img, p) for p in outlines(img, weights, conf)]


def centres(t, size):
    """Centre of every cell of a tray on the photo itself, rows x cols x 2."""
    r, k = t["rows"], t["cols"]
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [k, 0], [k, r], [0, r]]), np.float32(t["corners"]))
    x, y = np.meshgrid(np.arange(k) + .5, np.arange(r) + .5)
    return curve(project(H, np.c_[x.ravel(), y.ravel()]), t.get("lens") or 0, size).reshape(r, k, 2)
