"""Train the two candidates of V2 (after build_v2_data.py).

    python computer_vision/modele/v2/train_v2.py cells      # finds every cell
    python computer_vision/modele/v2/train_v2.py trays      # draws the outline of the tray
    python computer_vision/modele/v2/train_v2.py cells --more 25     # 25 more epochs, from weights/v2_cells.pt
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent.parent / "donnees"

if __name__ == "__main__":
    from ultralytics import YOLO
    what = sys.argv[1]
    base = HERE / "weights" / {"cells": "yolo26n.pt", "trays": "yolo26n-seg.pt"}[what]
    base.parent.mkdir(exist_ok=True)
    extra = dict(cells=dict(epochs=60, scale=.6, degrees=10, perspective=.0005, max_det=600),
                 trays=dict(epochs=40, scale=.4, degrees=15, perspective=.0005))[what]
    name = what
    if "--more" in sys.argv:
        base, name = HERE / "weights" / f"v2_{what}.pt", what + "_more"
        extra["epochs"] = int(sys.argv[sys.argv.index("--more") + 1])
    YOLO(str(base)).train(data=str(DATA / f"v2_{what}" / "data.yaml"), imgsz=640, batch=8, workers=2,
                          amp=False, seed=0, project=str(HERE / "resultats"), name=name, exist_ok=True,
                          hsv_h=.05, hsv_s=.7, hsv_v=.5, flipud=.5, fliplr=.5, plots=False, **extra)
