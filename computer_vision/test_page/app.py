"""A small page to test the vision model alone: give a photo, see every cell and its score.

    python computer_vision/test_page/app.py                 # opens http://127.0.0.1:8021
    python computer_vision/test_page/app.py --port 9000 --no-browser

It uses the same models as the website (count_auto.py), but nothing else of the project: no order, no database.
Photos are counted in memory and never saved. Only this PC can open the page.
"""
import argparse
import base64
import io
import sys
import threading
import webbrowser
from pathlib import Path

import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "modele" / "v2"))
WIDTH = 1600                                            # the photo shown is not larger: enough to see a shoot
one = threading.Lock()                                  # the graphics card does one photo at a time
app = FastAPI(title="Test of the vision model", docs_url=None, redoc_url=None)


def cells(r, zoom):
    """The cells of one tray, with their 4 corners in the photo shown."""
    rows, cols = r["grid"]["rows"], r["grid"]["cols"]
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [cols, 0], [cols, rows], [0, rows]]), np.float32(r["tray_corners"]))
    a, b = .07, .93
    out = []
    for c in r["cells"]:
        x, y = c["col"] - 1, c["row"] - 1
        p = cv2.perspectiveTransform(np.float32([[[x + a, y + a], [x + b, y + a], [x + b, y + b], [x + a, y + b]]]), H)[0] * zoom
        out.append(dict(row=c["row"], col=c["col"], score=c["score"], corners=p.round(1).tolist()))
    return out


def analyse(data):
    from count_auto import auto, result                 # loaded at the first photo: it takes some seconds
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    with one:
        img, done, refused = auto(img)
    zoom = min(1, WIDTH / max(img.size))
    trays = []
    for i, x in enumerate(done, 1):
        r = result(Path("photo.jpg"), i, *x)
        trays.append(dict(rows=r["grid"]["rows"], cols=r["grid"]["cols"], limits=r["thresholds"], cells=cells(r, zoom)))
    shown = img.resize((round(img.width * zoom), round(img.height * zoom)), Image.LANCZOS) if zoom < 1 else img
    file = io.BytesIO()
    shown.save(file, "JPEG", quality=90)
    return dict(width=shown.width, height=shown.height, fisheye=bool(img.lens), trays=trays,
                refused=[dict(corners=(np.array(t["corners"]) * zoom).round(1).tolist(), reason=t["reason"]) for t in refused],
                photo="data:image/jpeg;base64," + base64.b64encode(file.getvalue()).decode())


@app.get("/")
def page():
    return FileResponse(HERE / "page.html")


@app.get("/examples")
def examples():
    return sorted(p.name for p in (HERE / "photos").glob("*.jpg"))


@app.post("/count")
async def count(request: Request):
    data = await request.body()
    if len(data) > 40_000_000:
        raise HTTPException(413, "Photo trop lourde : 40 Mo au plus.")
    try:
        Image.open(io.BytesIO(data)).verify()
    except Exception:
        raise HTTPException(415, "Ce fichier n’est pas une photo lisible. Utilisez une photo JPG ou PNG.")
    return await run_in_threadpool(analyse, data)


app.mount("/photos", StaticFiles(directory=HERE / "photos"))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8021)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not a.no_browser:
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{a.port}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
