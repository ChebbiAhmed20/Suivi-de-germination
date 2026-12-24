"""V1: find rows x columns by itself, from the 4 corners of the tray.

The tray is straightened, then the program looks for the distance at which the picture repeats, from
left to right and from top to bottom. For N columns the picture must look the same one cell further
(width / N) and different half a cell further. No training, no crop or tray size to choose.
When no N is clearly better than the others the answer is None: "grid not found".
"""
import cv2
import numpy as np

SIDE = 640
MAX_LINES = 32
REACH = 2                  # compare a cell with its 2 next neighbours only: farther, small errors add up
MIN_SCORE, MIN_LEAD = .14, .05          # below: "grid not found" (set on train and val trays)


def straight(img, corners):
    c = np.float32(corners)
    w = (np.hypot(*(c[1] - c[0])) + np.hypot(*(c[2] - c[3]))) / 2
    h = (np.hypot(*(c[3] - c[0])) + np.hypot(*(c[2] - c[1]))) / 2
    k = SIDE / max(w, h)
    W, H = max(int(w * k), 32), max(int(h * k), 32)
    M = cv2.getPerspectiveTransform(c, np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
    a = np.asarray(img.convert("RGB"))
    out = cv2.warpPerspective(a, M, (W, H), flags=cv2.INTER_LINEAR)
    seen = cv2.warpPerspective(np.full(a.shape[:2], 255, np.uint8), M, (W, H)) > 127
    return out, seen


def slow(a, s=SIDE / 6, k=8):
    """Very wide blur, done on a picture 8 times smaller: same result, much faster."""
    small = cv2.resize(a, (max(a.shape[1] // k, 1), max(a.shape[0] // k, 1)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(small, (0, 0), s / k), (a.shape[1], a.shape[0]))


def features(rgb, seen):
    """Lightness and colour, without the slow changes of light, each with the same weight."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    m = seen.astype(np.float32)
    out = []
    for i, weight in enumerate((1, 1, 1)):
        a = cv2.GaussianBlur(lab[..., i], (0, 0), 3)
        mean = slow(a * m) / (slow(m) + 1e-3)
        a = (a - mean) * m
        out.append(np.clip(a / (np.sqrt((a ** 2).sum() / m.sum()) + 2), -2.5, 2.5) * weight)
    return np.stack(out, -1)


def repeat(f, seen):
    """How alike the picture is to itself shifted by d pixels sideways: 1 = identical."""
    f, seen = f[::3], seen[::3]              # neighbouring lines say the same thing: one in 3 is enough
    W = f.shape[1]
    n = cv2.getOptimalDFTSize(2 * W)
    n += n % 2
    F = np.fft.rfft(f, n, axis=1)
    m = np.fft.rfft(seen.astype(np.float32), n, axis=1)
    num = np.fft.irfft((np.abs(F) ** 2).sum((0, 2)), n)[:W]
    both = np.fft.irfft((np.abs(m) ** 2).sum(0), n)[:W]
    r = num / np.maximum(both, 1)
    return r / r[0], both / both[0]


def line_scores(r, share, W):
    """Score of each number of cells N = 2 .. MAX_LINES across the width W."""
    x = np.arange(W)
    s = np.full(MAX_LINES + 1, -1.)
    for n in range(2, MAX_LINES + 1):
        p = W / n
        if p < 12:
            break
        k = np.arange(1, n)[:REACH]
        k = k[k * p < W - 2]
        w = np.interp(k * p, x, share)
        same = (np.interp(k * p, x, r) * w).sum() / w.sum()
        h = np.r_[0, k] + .5
        h = h[h * p < W - 2]
        wh = np.interp(h * p, x, share)
        half = (np.interp(h * p, x, r) * wh).sum() / wh.sum()
        s[n] = same - half
    return s


def find_grid(img, corners):
    """Returns (rows, cols, info). rows and cols are None when the grid is not clear."""
    rgb, seen = straight(img, corners)
    f = features(rgb, seen)
    H, W = f.shape[:2]
    sx = line_scores(*repeat(f, seen), W)
    sy = line_scores(*repeat(f.transpose(1, 0, 2), seen.T), H)
    # best pair; cells are never more than twice as long as wide
    c, r = np.meshgrid(np.arange(len(sx)), np.arange(len(sy)))
    with np.errstate(divide="ignore", invalid="ignore"):
        shape = np.abs(np.log((W / c) / (H / r)))
    total = np.minimum(sx[c], sy[r]) + .5 * (sx[c] + sy[r]) - .10 * shape
    total[(c < 2) | (r < 2) | ~(shape < np.log(2))] = -9
    order = np.argsort(total.ravel())[::-1]
    R, C = np.unravel_index(order[0], total.shape)
    lead = float(total.ravel()[order[0]] - total.ravel()[order[1]])
    info = dict(rows=int(R), cols=int(C), score=float(min(sx[C], sy[R])), lead=lead)
    ok = info["score"] >= MIN_SCORE and lead >= MIN_LEAD
    return (int(R), int(C), info) if ok else (None, None, info)
