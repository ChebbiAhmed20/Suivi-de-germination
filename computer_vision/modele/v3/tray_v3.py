"""Shared steps of the V3 pipeline: photo + corners + rows x columns -> one score per cell.

The geometry (corners, straightening, cut cells) is V0's. What is new: each cell is cut as a square
two cells wide with the cell in the centre, like the training crops, and scored by the classifier.
Corners and grid come from a person (count_trays.py) or from V2 (count_auto.py).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v0"))
from tray_v0 import DEFAULTS, apply_h, homography, order_corners, state_of   # noqa: E402

WEIGHTS = HERE / "weights" / "v3_cells.pt"
CROP = 128


class Tray:
    """One tray. `corners`, `rows` and `cols` describe the COMPLETE cells only. `cut_lines` =
    (top, right, bottom, left) is the number of extra lines cut by the photo on each side: they are
    added outwards with the spacing of the complete cells, so a cut line can never bend the grid."""

    def __init__(self, img, corners, rows, cols, cut_lines=(0, 0, 0, 0), seen=None):
        self.seen = seen or Image.new("L", img.size, 255)       # white where the photo exists
        c = order_corners(corners)
        top, right, bottom, left = cut_lines
        if any(cut_lines):
            h = homography([(0, 0), (cols, 0), (cols, rows), (0, rows)], c)
            x0, y0, x1, y1 = -left, -top, cols + right, rows + bottom
            c = [apply_h(h, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            rows, cols = rows + top + bottom, cols + left + right
        self.img, self.rows, self.cols, self.corners = img.convert("RGB"), rows, cols, c
        # grid units (column, row) <-> photo pixels
        self.to_photo = homography([(0, 0), (cols, 0), (cols, rows), (0, rows)], c)
        self.to_grid = np.linalg.inv(self.to_photo)
        side = lambda a, b: float(np.hypot(c[a][0] - c[b][0], c[a][1] - c[b][1]))
        self.cw = (side(0, 1) + side(3, 2)) / 2 / cols       # mean cell size in the photo, pixels
        self.ch = (side(0, 3) + side(1, 2)) / 2 / rows

    def warp(self, x0, y0, x1, y1, w, h, img=None):
        """Straightened view of a rectangle given in grid units (may go outside the tray)."""
        q = [apply_h(self.to_photo, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        # work at up to 4x and shrink, so that large cells are not sampled too coarsely
        k = max(1, min(4, round(2 * max(self.cw, self.ch) / CROP)))
        H = homography([(0, 0), (w * k, 0), (w * k, h * k), (0, h * k)], q)
        out = (img or self.img).transform((w * k, h * k), Image.PERSPECTIVE,
                                          data=tuple((H / H[2, 2]).flatten()[:8]), resample=Image.BICUBIC)
        return out.resize((w, h), Image.LANCZOS) if k > 1 else out

    def crop(self, r, k):
        """Square crop, two cells wide, cell (r, k) in the centre, proportions kept."""
        s = max(self.cw, self.ch)
        a, b = s / self.cw, s / self.ch
        return self.warp(k + .5 - a, r + .5 - b, k + .5 + a, r + .5 + b, CROP, CROP)

    def cut_share(self, r, k):
        """Share of the cell that lies outside the photo, 0 to 1."""
        m = self.warp(k, r, k + 1, r + 1, 40, 40, self.seen)
        return float((np.asarray(m) < 128).mean())

    def cut(self, r, k):
        """True when too much of the cell is outside the photo to score it (more than 20 %)."""
        return self.cut_share(r, k) > DEFAULTS["max_cut"]

    def core(self, r, k):
        """The central 70 % of the cell: what V0's green score looks at."""
        m = (1 - DEFAULTS["inner"]) / 2
        return self.warp(k + m, r + m, k + 1 - m, r + 1 - m, 45, 45)


def state(score):
    return state_of(score, DEFAULTS["t_empty"], DEFAULTS["t_sprouted"])
