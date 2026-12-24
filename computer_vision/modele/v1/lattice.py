"""Fit regular grids (one per tray) through a set of cell centres.

Used twice: on the hand-drawn boxes of the public datasets, to get the TRUE grid of each tray, and by
V2 on the cells found by the detector. No image is read here, only points.
"""
import cv2
import numpy as np


def _steps(P):
    """Typical step to the right and typical step down between neighbouring cells, or None."""
    D = P[None] - P[:, None]                                # D[i, j] = from i to j
    dist = np.hypot(D[..., 0], D[..., 1])
    np.fill_diagonal(dist, np.inf)
    out = []
    for main, other in ((0, 1), (1, 0)):
        ok = (D[..., main] > 0) & (np.abs(D[..., other]) < .5 * D[..., main])
        d = np.where(ok, dist, np.inf)
        j = d.argmin(1)
        has = np.isfinite(d.min(1))
        if not has.any():
            return None
        v = D[np.arange(len(P)), j][has]
        out.append(np.median(v, axis=0))
    return out


def _homography(idx, pts, tol):
    """Grid index -> photo. Needs 2 rows and 2 columns; affine when there are too few cells."""
    idx, pts = np.float32(idx), np.float32(pts)
    if np.ptp(idx[:, 0]) < 1 or np.ptp(idx[:, 1]) < 1:
        return None
    if len(idx) >= 9 and np.ptp(idx[:, 0]) >= 2 and np.ptp(idx[:, 1]) >= 2:
        H, _ = cv2.findHomography(idx, pts, cv2.RANSAC, tol)
        return H
    if len(idx) < 3:
        return None
    A, _ = cv2.estimateAffine2D(idx, pts, method=cv2.RANSAC, ransacReprojThreshold=tol)
    return None if A is None else np.vstack([A, [0, 0, 1]])


def project(H, q):
    q = np.atleast_2d(np.asarray(q, float))
    r = np.c_[q, np.ones(len(q))] @ H.T
    return r[:, :2] / r[:, 2:]


def _one_tray(at, P, gap=1.15):
    """Cut a grid where two trays touch: the step across the two rims is longer than the steps on both
    sides of it. Returns the largest piece."""
    for axis in (0, 1):
        while True:
            jump = {}
            for n, i in at.items():
                m = (n[0] + 1, n[1]) if axis == 0 else (n[0], n[1] + 1)
                if m in at:
                    jump.setdefault(n[axis], []).append(np.hypot(*(P[at[m]] - P[i])))
            ks = sorted(jump)
            med = {k: np.median(jump[k]) for k in ks}
            cut = None
            for k in ks:
                near = [med[j] for j in (k - 1, k + 1) if j in med]
                if near and len(jump[k]) >= 2 and med[k] > gap * max(near) and (len(near) == 2 or len(ks) > 2):
                    cut = k if cut is None or med[k] > med[cut] else cut
            if cut is None:
                break
            a = {n: i for n, i in at.items() if n[axis] <= cut}
            b = {n: i for n, i in at.items() if n[axis] > cut}
            at = a if len(a) >= len(b) else b
    return at


def fit_grids(points, min_cells=4, tol=.30):
    """points: N x 2 cell centres. Returns a list of dicts, largest tray first:
    H (index (col, row) of a cell centre -> photo), rows, cols, cells {(row, col): point number},
    error (median distance to the grid, in cells), filled (share of the grid that has a cell)."""
    P = np.asarray(points, float).reshape(-1, 2)
    left, grids = set(range(len(P))), []
    while len(left) >= min_cells:
        ids = np.array(sorted(left))
        st = _steps(P[ids])
        if st is None:
            break
        best = None
        # start from a few cells near the middle and grow the grid cell by cell
        mid = np.median(P[ids], axis=0)
        starts = ids[np.argsort(np.hypot(*(P[ids] - mid).T))]
        for s0 in starts[np.linspace(0, len(starts) - 1, min(6, len(starts))).astype(int)]:
            at, step = {(0, 0): s0}, {(0, 0): st}
            queue, used = [(0, 0)], {s0}
            while queue:
                c, r = queue.pop(0)
                right, down = step[c, r]
                for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (c + dc, r + dr)
                    if n in at:
                        continue
                    v = right * dc + down * dr
                    d = np.hypot(*(P[ids] - (P[at[c, r]] + v)).T)
                    j = int(d.argmin())
                    if d[j] < tol * min(np.hypot(*right), np.hypot(*down)) and ids[j] not in used:
                        at[n] = ids[j]; used.add(ids[j]); queue.append(n)
                        new = (P[ids[j]] - P[at[c, r]]) * (dc + dr)       # the step may change slowly
                        step[n] = (.7 * right + .3 * new, down) if dc else (right, .7 * down + .3 * new)
            if best is None or len(at) > len(best):
                best = at
        if len(best) < min_cells:
            left -= set(best.values()) or {ids[0]}
            continue
        best = _one_tray(best, P)
        size = min(np.hypot(*st[0]), np.hypot(*st[1]))
        idx = np.array(list(best)); pts = P[list(best.values())]
        H = _homography(idx, pts, .25 * size)
        if H is None:
            left -= set(best.values())
            continue
        # give every remaining point its place in the fitted grid, then fit once more
        for _ in range(2):
            try:
                g = project(np.linalg.inv(H), P[ids])
            except np.linalg.LinAlgError:
                break
            near = np.rint(g)
            off = np.hypot(*(g - near).T)
            lo, hi = idx.min(0), idx.max(0)
            ok = (off < tol) & (near >= lo).all(1) & (near <= hi).all(1)
            place = {}
            for i in np.flatnonzero(ok):
                k = tuple(near[i].astype(int))
                if k not in place or off[i] < off[place[k]]:
                    place[k] = i
            if len(place) < min_cells:
                break
            idx = np.array(list(place)); sel = np.array(list(place.values()))
            H2 = _homography(idx, P[ids[sel]], .25 * size)
            if H2 is None:
                break
            H = H2
        if len(place) < min_cells:
            left -= set(best.values())
            continue
        lo, hi = idx.min(0), idx.max(0)
        H = H @ np.array([[1, 0, lo[0]], [0, 1, lo[1]], [0, 0, 1.]])
        cols, rows = (hi - lo + 1).tolist()
        g = project(np.linalg.inv(H), P[ids[sel]])
        cells = {(int(r - lo[1]), int(c - lo[0])): int(ids[i]) for (c, r), i in place.items()}
        grids.append(dict(H=H / H[2, 2], rows=rows, cols=cols, cells=cells,
                          error=float(np.median(np.hypot(*(g - np.rint(g)).T))),
                          filled=len(cells) / rows / cols))
        # points inside this tray are done, whether or not they fitted
        g = project(np.linalg.inv(H), P[ids])
        inside = (g > -.75).all(1) & (g < np.array([cols, rows]) - .25).all(1)
        left -= set(ids[inside].tolist()) | set(cells.values())
    return sorted(grids, key=lambda t: -len(t["cells"]))


def corners(g):
    """Outer corners of the complete cells: top-left, top-right, bottom-right, bottom-left."""
    a, b = g["cols"] - .5, g["rows"] - .5
    return project(g["H"], [(-.5, -.5), (a, -.5), (a, b), (-.5, b)])
