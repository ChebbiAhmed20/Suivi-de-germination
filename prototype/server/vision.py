"""The only door between the server and the vision models (computer_vision/modele/v2 and v3)."""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

MODELS = Path(__file__).resolve().parents[2] / "computer_vision" / "modele"
VERSION = "v2-auto+v3-yolo26n"


def load(path):
    """The photo the right way up: phones write the rotation beside the picture."""
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def read_qr(img):
    """The text of the QR code in the photo, or None."""
    readers = cv2.QRCodeDetectorAruco(), cv2.QRCodeDetector()       # each misses about 1 code in 100, but not the same ones
    for side in (1200, 2400, 700):                      # large phone photos read better at a smaller size
        small = img.copy()
        small.thumbnail((side, side))
        a = cv2.cvtColor(np.array(small), cv2.COLOR_RGB2BGR)
        for r in readers:
            text, _, _ = r.detectAndDecode(a)
            if text:
                return text
    return None


def area(corners):
    x, y = np.array(corners, float).T
    return abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2


def count(path):
    """One photo = one tray, the largest. Returns (JSON or None, reason, straightened photo or None)."""
    sys.path.insert(0, str(MODELS / "v2"))
    from count_auto import auto, result                 # loaded at the first photo: it takes a few seconds
    img, done, refused = auto(load(path))
    trays = [(area(x[0].corners), i, None) for i, x in enumerate(done)] + [(area(t["corners"]), None, t["reason"]) for t in refused]
    straight = img if img.lens else None
    if not trays:
        return None, "no tray found", straight
    size, i, reason = max(trays, key=lambda t: t[0])
    others = sum(t[0] > size / 2 for t in trays) - 1     # a neighbour only partly in the photo is normal
    if i is None:
        return None, reason, straight
    r = result(Path(path), 1, *done[i])
    r.update(model_version=VERSION, lens=img.lens)
    if others:
        r["flag_reason"] = "several trays in the photo, only the largest was counted"
    return r, None, straight
