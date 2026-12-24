"""Fisheye photos: from the curved photo to a straight one, and back.

One number describes the lens: k = 0 is a normal lens, k < 0 a fisheye (barrel) lens. With r = distance
to the middle of the photo, divided by half the diagonal:   straight = curved / (1 + k r^2)
"""
import cv2
import numpy as np


def _frame(size):
    c = np.array(size, float) / 2
    return c, np.hypot(*c)


def straighten(p, k, size):
    """Points of the photo -> points of the straight photo (same middle, same scale in the middle)."""
    c, R = _frame(size)
    q = (np.asarray(p, float) - c) / R
    return c + R * q / (1 + k * (q ** 2).sum(-1, keepdims=True))


def curve(p, k, size):
    """The way back: points of the straight photo -> points of the photo."""
    c, R = _frame(size)
    q = (np.asarray(p, float) - c) / R
    if k == 0:
        return c + R * q
    u = np.sqrt((q ** 2).sum(-1, keepdims=True))
    s = 2 / (1 + np.sqrt(np.maximum(1 - 4 * k * u ** 2, 0)))
    return c + R * q * s


def straight_photo(img, k):
    """The straight photo (array, same size as the photo) and what to add to its points:
    point in this picture = (straight point - middle) * zoom + middle. The zoom keeps the whole photo."""
    a = np.asarray(img)
    h, w = a.shape[:2]
    if k == 0:
        return a, 1.
    edge = straighten([[0, h / 2], [w / 2, 0]], k, (w, h))
    zoom = min((w / 2) / (w / 2 - edge[0, 0]), (h / 2) / (h / 2 - edge[1, 1]))
    x, y = np.meshgrid(np.arange(w, dtype=float), np.arange(h, dtype=float))
    c = np.array([w, h]) / 2
    m = curve((np.stack([x, y], -1) - c) / zoom + c, k, (w, h)).astype(np.float32)
    return cv2.remap(a, m[..., 0], m[..., 1], cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT), zoom
