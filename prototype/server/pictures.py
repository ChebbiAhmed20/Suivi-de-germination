"""Pictures for the website: a tray with its cells outlined, one cell enlarged, or a drawing when the data is invented."""
import cv2
import numpy as np

COLOURS = dict(sprouted=(70, 170, 60), empty=(60, 60, 205), unsure=(30, 150, 245))          # blue, green, red
SIDE = 60                                                                                    # pixels per drawn cell


def read(path):
    """OpenCV cannot open a Windows path with accents by itself. It turns the photo the right way up, like vision.load."""
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)


def jpg(img, quality=82):
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


def drawn(rows, cols, cells):
    """An invented tray, said so in the picture."""
    img = np.full(((rows + 1) * SIDE, (cols + 1) * SIDE, 3), (58, 54, 52), np.uint8)
    for c in cells:
        rng = np.random.default_rng(c["row"] * 100 + c["col"])
        x, y = int((c["col"] - .5) * SIDE), int((c["row"] - .5) * SIDE)
        cv2.rectangle(img, (x + 5, y + 5), (x + SIDE - 5, y + SIDE - 5), (62, 88, 112), -1)
        m, a = np.array([x, y]) + SIDE // 2 + rng.integers(-6, 7, 2), int(rng.integers(0, 180))
        size = dict(sprouted=(13, 6), unsure=(4, 2)).get(c["model_state"])
        if size:
            for turn in (0, 180):
                far = m + (np.array([np.cos(np.radians(a + turn)), np.sin(np.radians(a + turn))]) * size[0]).astype(int)
                cv2.ellipse(img, tuple(map(int, far)), size, a, 0, 360, (90, 185, 120), -1, cv2.LINE_AA)
    cv2.putText(img, "SIMULATION", (SIDE // 2, img.shape[0] - 9), cv2.FONT_HERSHEY_SIMPLEX, .6, (235, 235, 235), 1, cv2.LINE_AA)
    return img


def to_photo(corners, rows, cols):
    """The matrix that takes a place in the grid (column, row) to a pixel of the photo."""
    return cv2.getPerspectiveTransform(np.float32([[0, 0], [cols, 0], [cols, rows], [0, rows]]), np.float32(corners))


def drawn_corners(rows, cols):
    a = SIDE // 2
    return [[a, a], [a + cols * SIDE, a], [a + cols * SIDE, a + rows * SIDE], [a, a + rows * SIDE]]


def tray(img, corners, rows, cols, cells, width):
    """The photo with each cell outlined: green sprouted, red empty, orange not sure."""
    z = min(1, width / img.shape[1])
    img = cv2.resize(img, None, fx=z, fy=z, interpolation=cv2.INTER_AREA)
    H, thick = to_photo(np.float32(corners) * z, rows, cols), max(1, round(img.shape[1] / 500))
    for c in cells:
        if c["state"] in COLOURS:
            x, y, d = c["col"] - 1, c["row"] - 1, .07
            p = cv2.perspectiveTransform(np.float32([[[x + d, y + d], [x + 1 - d, y + d], [x + 1 - d, y + 1 - d], [x + d, y + 1 - d]]]), H)
            cv2.polylines(img, [p.round().astype(np.int32)], True, COLOURS[c["state"]], thick, cv2.LINE_AA)
    return img


def cell(img, corners, rows, cols, row, col, around=.35, side=240):
    """One cell and a little of its neighbours, seen from straight above."""
    a, b = col - 1 - around, row - 1 - around
    n = 1 + 2 * around
    p = cv2.perspectiveTransform(np.float32([[[a, b], [a + n, b], [a + n, b + n], [a, b + n]]]), to_photo(corners, rows, cols))[0]
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(p, np.float32([[0, 0], [side, 0], [side, side], [0, side]])), (side, side))
