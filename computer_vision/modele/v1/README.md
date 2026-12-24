# V1: the automatic grid

You give the 4 corners of the tray, V1 finds **rows × columns**. When it is not sure it says "grid not found" instead of guessing.

```powershell
python computer_vision/modele/v3/count_trays.py photo.jpg      # click the corners: V1 proposes the grid, Enter to accept
python computer_vision/modele/v3/count_trays.py photo.jpg --tray "auto 35,27 176,27 178,402 38,402"
```

## How it works

No training. The tray is straightened, then the program looks for the distance at which the picture repeats, from left to right and from top to bottom. With the right number of columns, the picture looks the same one cell further and different half a cell further. Lightness and colour count the same.

| File | Content |
|---|---|
| [`grid_v1.py`](grid_v1.py) | V1 itself |
| [`lattice.py`](lattice.py) | Fits a grid through a set of cell centres. Used for the true grids and by V2 |
| [`lens.py`](lens.py) | Straightens a fisheye photo (one number per lens) |
| [`evaluate_v1.py`](evaluate_v1.py) | The test |

## Result (24/12/2026)

123 test trays whose true grid is known ([`tray_grids.csv`](../../donnees/tray_grids.csv), made by [`build_tray_grids.py`](../../scripts/build_tray_grids.py)). The settings were chosen on other trays.

| Test trays | Trays | Right | "Not found" | Wrong |
|---|---|---|---|---|
| Rockwool and foam (Cabai) | 72 | 66 | 6 | **0** |
| Plug trays | 7 | 5 | 2 | **0** |
| Basil, fisheye camera, photo straightened first | 44 | 12 | 29 | 3 |
| **All, exact corners** | **123** | **83** | **37** | **3** |
| All, corners 1.5 % off, like a hand click | 123 | 80 | 40 | 3 |

The goal of the plan is 95 % right and never a wrong grid. Without the fisheye photos V1 is at 90 % (71 of 79), with no wrong grid. Photos without a tray are no longer used.

## Limits

- **Fisheye lens:** rows and columns are curved, so the distance between cells changes. Even after the photo is straightened ([`lens.py`](lens.py)), V1 finds few of these grids and 3 of 44 are wrong. [V2](../v2/README.md) does much better: 36 of 44 right.
- **Big leaves** that cover the walls hide the grid.
- **On trays that are not fisheye the test photos are partly close-ups** of a part of a tray, with 6 cells or more. Not tested on our own trays.
