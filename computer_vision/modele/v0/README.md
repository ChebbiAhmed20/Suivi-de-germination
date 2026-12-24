# V0 — the skeleton (no AI)

First version of the model ([work plan](../../../documents/work_plan.md), Track A). It proves the geometry: **photo → tray → grid → a score per cell**, and writes the result in the format of the cahier des charges (section 8.1), so the website team can use real results.

| Step | V0 | Replaced later by |
|---|---|---|
| Find the tray | **You click** the 4 corners | V2: YOLO tray model |
| Straighten it | Perspective transform | (same) |
| Grid | **You type** rows × columns | V1: automatic grid |
| Score per cell | **Green colour** (share of green pixels in the centre of the cell) | V3: trained classifier |
| State | Thresholds 0.30 / 0.70 → empty / unsure / sprouted | (same, tuned) |

## Run it

From the project folder (needs Python with Pillow and numpy):

```powershell
python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20
```

A window opens: **click the 4 corners of the cell area** (inside the tray rim), in any order.
`Backspace` = undo, `Enter` = accept, `Esc` = skip the photo.

**Tray cut by the edge of the photo?** The photo has a grey margin around it: click the tray's real corner **in the margin**, where the tray would continue, and give the tray's real rows × columns. Cells that fall more than 20 % outside the photo are then marked **"cut"** (hatched grey): they are never scored or counted, the sprouting rate uses visible cells only, and the result is flagged `tray_incomplete`.

Other uses:

```powershell
python computer_vision/modele/v0/tray_v0.py "photos/*.jpg" --rows 11 --cols 20            # several photos, one click session each
python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20 --reuse          # reuse the corners clicked last time
python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 5 --cols 8 --corners "115,88 743,92 732,480 128,477"
python computer_vision/modele/v0/tray_v0.py photo.jpg --rows 11 --cols 8 --corners="0,-14 410,-14 410,400 0,400"   # corner outside the photo
```

Results go to `computer_vision/modele/v0/resultats/` (not in git):

| File | Content |
|---|---|
| `<photo>_photo.jpg` | The photo with the tray outline (red) and the grid (yellow) |
| `<photo>_tray.jpg` | The straightened tray; each cell framed in red / orange / green with its score |
| `<photo>.json` | The result in the contract format: grid, corners, counts (including `cut_cells`, `visible_cells`), sum of scores, every cell's score and state |
| `<photo>_cells.csv` | One line per cell: row, column, score, state, share of green pixels |

Settings (all optional): `--inner 0.70` (part of the cell that is scored), `--exg-min 0.10` (how green a pixel must be), `--full-green 0.04` (share of green that gives a score of 1), `--t-empty 0.30`, `--t-sprouted 0.70`, `--max-cut 0.20` (share of a cell outside the photo above which it is "cut").

## Examples

**Every step on 5 different photos: [step_by_step.md](step_by_step.md).**

Cabai tray (flat top view), 11 × 8. The top row is cut by the photo edge, so its corners were placed 14 px above the photo: the 8 top cells are marked "cut" and not counted (80 visible cells).

| Grid on the photo | Straightened tray with scores |
|---|---|
| ![](exemples/cabai_photo.jpg) | ![](exemples/cabai_tray.jpg) |

The grid falls on the cells. Cells with a visible leaf get a high score. Cells where the seed has only put out a root stay "empty": colour cannot see that.

Tray cut on the right (plant-trays photo with its right part cropped away), 5 × 8: columns 6–8 are "cut", 25 visible cells are scored, result flagged `tray_incomplete` — [photo](exemples/cut_right_photo.jpg) · [tray](exemples/cut_right_tray.jpg) · [json](exemples/cut_right.json).

Fisheye camera (plant-trays dataset), 5 × 8: [photo](exemples/fisheye_photo.jpg) · [tray](exemples/fisheye_tray.jpg). With a fisheye lens the cell lines are curved and edge cells look narrower, so a straight grid does not fit exactly. **Phone photos taken as in the picture guide do not have this problem**; a fisheye camera on the cart would need a lens correction first.

## How good is the green score?

`evaluate_v0.py` scores the ~6,300 labelled public cells of `computer_vision/donnees/cells` (val split to tune `full_green`, test split to report):

```powershell
python computer_vision/modele/v0/evaluate_v0.py
```

Test split of the dataset cleaned on 24/12/2026, `full_green` = 0.15, thresholds 0.30 / 0.70:

| Source | Cells | Empty found | Sprouted found | Unsure | Wrong | AUC |
|---|---|---|---|---|---|---|
| **All** | 4,123 | 81 % | 93 % | 4 % | 7 % | 0.90 |
| Broccoli (black tray, leaves) | 1,557 | 75 % | 100 % | 1 % | 1 % | **1.00** |
| Cabai (rockwool, early stages) | 1,501 | 81 % | 48 % | 9 % | 19 % | 0.82 |
| Plug tray, Kaggle | 1,065 | — | 100 % | 0 % | 0 % | — |

V0 itself did not change. Its Cabai AUC was 0.60 on the old test set; it is higher now because contradicting labels were corrected and cells nobody can judge were taken out, so the two numbers cannot be compared.

AUC = chance that a sprouted cell scores higher than an empty one (0.5 = random, 1 = perfect).

**What it tells us:**

- Colour works **once leaves are green**: on broccoli the score separates empty and sprouted almost perfectly (AUC 1.00). The low "empty found" there comes from the single `full_green` value tuned for all sources; with its own value it would be much higher.
- Colour **fails at early sprouting** (Cabai: only 48 % of sprouted cells found): a seed with only a root or a pale shoot has no green. This is exactly what the trained classifier (V3) must learn.
- Leaves that lean over a wall give a score to the neighbouring cell. Scoring only the centre (`--inner`) reduces this; V3 must learn it too.

These numbers are the **baseline V3 must beat**, and are what V0 can already deliver on our trays if the photos are taken when the leaves are open.

### One tray checked cell by cell (Cabai, 80 visible cells)

![](exemples/cabai_comparison.jpg)

| Who counts | Sprouted |
|---|---|
| Dataset labels | **66**: 34 with a leaf + 32 with only a root |
| By eye on the photo (416 px) | 25 sure + 9 possible, all with a green leaf; roots are not visible at this size |
| V0 green score | **16** sprouted + 6 unsure (sum of scores 20.7) |

- V0 never called a cell sprouted when it was not (0 false sprouted).
- It found 16 of the 34 leaf cells (22 counting unsure). The missed leaves are thin, pale blue-green and often lean into the neighbouring cell.
- It found none of the 32 root-only cells: there is no green to see. This is the main gap.
- Lowering the green threshold finds 32 of 34 leaf cells **on this tray**, but makes the score worse over all Cabai cells (AUC 0.58 → 0.52 at the time), so the default was kept.

## V0 checklist (from the work plan)

- [x] Click 4 corners, straighten, grid from rows × columns
- [x] Score per cell, thresholds, overlay images, JSON in the contract format, CSV
- [x] Cells cut by the photo edge: marked "cut", not scored, not counted; result flagged
- [x] Tested on public trays (flat view: grid fits; tray cut by the edge: handled; fisheye: limit found)
- [ ] **Tested on 5–10 photos of our own trays** — the grid must fall exactly on the cells in every photo
