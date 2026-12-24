"""Train V3, the cell classifier (empty / sprouted), on the public cells.

    python computer_vision/modele/v3/train_v3.py                 # without the plug-tray set
    python computer_vision/modele/v3/train_v3.py --exclude       # with every source
    python computer_vision/modele/v3/train_v3.py --seed 1        # repeat with another seed
    python computer_vision/modele/v3/train_v3.py --tight-only --epochs 30   # the first V3 (label-box crops only)

Each training cell is used 4 times per epoch: cut on its label box (cells/) and cut 3 times like a
real grid does, wider and shifted (cells_grid/, made by computer_vision/scripts/build_grid_crops.py).

The label is about the CENTRE cell of the crop, so the default YOLO augmentations that
crop, cut out or distort the image strongly are turned off. Flips and colour changes stay.
Every epoch is saved; evaluate_v3.py picks the best one on the validation trays.
"""
import argparse
import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent.parent / "donnees"


def make_view(exclude, name, tight_only):
    """Copy of cells/ and cells_grid/ (hard links, no extra disk space) without the excluded sources."""
    view = DATA / "cells_train_view" / name
    if view.exists():
        shutil.rmtree(view)
    for split in ("train", "val"):
        for cls in ("empty", "sprouted"):
            out = view / split / cls
            out.mkdir(parents=True)
            n = 0
            for folder in ("cells",) if tight_only else ("cells", "cells_grid"):
                for p in (DATA / folder / split / cls).glob("*.jpg"):
                    if p.name.split("__")[0] not in exclude:
                        os.link(p, out / p.name)
                        n += 1
            print(f"  {split:<6}{cls:<9}{n:>6}")
    return view


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exclude", nargs="*", default=["rf_plug_tray_v9"], help="sources to leave out")
    ap.add_argument("--model", default="yolo26n-cls.pt")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tight-only", action="store_true", help="only the label-box crops, like the first V3")
    ap.add_argument("--name", help="run name (default: grid_seed<N>)")
    a = ap.parse_args()

    from ultralytics import YOLO
    name = a.name or f"{'' if a.tight_only else 'grid_'}seed{a.seed}"
    view = make_view(set(a.exclude), name, a.tight_only)
    weights = HERE / "weights" / a.model          # downloaded by Ultralytics the first time
    weights.parent.mkdir(exist_ok=True)
    YOLO(str(weights)).train(
        data=str(view), imgsz=128, epochs=a.epochs, batch=a.batch, seed=a.seed,
        workers=2,          # more helpers ran out of memory on the 16 GB PC
        amp=False, save_period=1, project=str(HERE / "resultats"), name=name,
        exist_ok=True, plots=False,
        # keep the cell in the centre
        scale=0.1, erasing=0.0, auto_augment=None,
        fliplr=0.5, flipud=0.5, hsv_h=0.02, hsv_s=0.5, hsv_v=0.4)


if __name__ == "__main__":
    main()
