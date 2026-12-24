# V2: the automatic tray, and the whole chain without a click

One command: photo in, count out. V2 finds the trays and their grids, V3 scores the cells.

```powershell
python computer_vision/modele/v2/count_auto.py photo.jpg
```

Results go to `computer_vision/modele/v2/resultats/auto/`: one picture, and one JSON per tray in the same format as before. **A tray V2 is not sure of is drawn in grey and not counted**: mark it by hand with [`count_trays.py`](../v3/count_trays.py).

| Two trays side by side | Plug trays that touch | Fisheye photo, straightened |
|---|---|---|
| ![](exemples/IMG_1725.jpg) | ![](exemples/MVIMG_20250308_102424.jpg) | ![](exemples/T6_0630_020724.jpg) |

Green = sprouted, orange = unsure, red = empty. Photos never used in training. More in [`exemples/`](exemples/).

## How it works

1. **A first model finds every cell** (YOLO26n, detection).
2. **A second model draws the outline of the tray** (YOLO26n, segmentation). It is needed to separate trays that touch: the step from one tray to the next is almost the same as from one cell to the next.
3. **The lens is measured.** On a fisheye photo the rows are curved. V2 tries several lens strengths and keeps the one that makes the cells line up best; a normal photo stays as it is. To force a number: `--lens -0.33` (0 = normal lens).
4. **A regular grid is fitted** through the straightened cells of each tray ([`lattice.py`](../v1/lattice.py)). It gives the corners and rows × columns, also when the photo is taken at an angle.
5. **It looks for a missed row or column**: a line just outside the grid is added when most of its cells were seen. If the outline still leaves room for a line, V2 says "a row may be missing" and does not count the tray.
6. **Other checks:** the tray is refused when the grid has too many holes, when the cells are not aligned, when many cells around do not fit, or when the grid is larger than the tray.
7. Outline found but no clear grid: V1 proposes one, and a person decides.

## Results (24/12/2026, second version)

**Before and after, same test trays.** "Right" = right rows × columns and at least 95 % of the cells in place.

| Test trays | Trays | First version: right / refused / wrong | **Now: right / refused / wrong** |
|---|---|---|---|
| Rockwool and foam, parts of a tray | 64 | 59 / 4 / 1 | **62 / 2 / 0** |
| Rockwool, whole trays | 8 | 7 / 0 / 1 | **8 / 0 / 0** |
| Plug trays | 7 | 7 / 0 / 0 | **7 / 0 / 0** |
| **Normal lens, total** | **79** | 73 / 4 / 2 | **77 / 2 / 0** |
| Basil, fisheye, cells visible | 33 | 0 / 33 / 0 | **30 / 2 / 1** |
| Basil, fisheye, covered by leaves | 11 | 0 / 11 / 0 | **6 / 5 / 0** |
| The 79 normal trays, bent by computer like a fisheye | 79 | 33 / 17 / 29 | **75 / 3 / 1** |

**How far to trust this:**

- **The normal-lens line is a little optimistic.** Two test photos where the first version missed a line (1607 and 1648) are the reason for this work. The first run of the new version still missed a row on 2 whole trays (1607 and 1725); the rule was corrected after looking at them, then everything was run again.
- **All fisheye photos show the same kind of tray (5 × 8) under the same camera.** The test tray itself was never seen in training. The bent photos check other trays, but they are not real fisheye photos.
- The true fisheye grids come from a hand-drawn outline, exact to about 0.15 of a cell. For them a cell counts as "in place" up to 0.35 of a cell away, against 0.25 for the others.
- "Covered by leaves" = more than 30 % of the tray is green, long after germination. Nobody sees the cells there, so "not sure" is often the right answer.

**Photos without a tray** (loose cubes in a bowl or on a bench, 28 photos) are no longer used, neither for training nor for testing.

**Whole chain: does the automatic grid cost accuracy?** Same 1,297 labelled Cabai cells (68 test photos), scored by V3:

| | True grid | Automatic grid |
|---|---|---|
| Sprouted found (345) | 78 % | 75 % |
| Empty found (952) | 92 % | 91 % |
| Empty called sprouted | 4 % | 4 % |
| Sprouted called empty | 16 % | 15 % |
| Not counted | 0 % | 1 % |

Almost nothing is lost. What limits the result now is V3, not the grid. These numbers are lower than in the [V3 page](../v3/README.md) because the photos are not mixed the same way: many are foam boards, V3's weak point.

**Against grids placed by hand**, on 12 trays with pictures: [comparison](comparison.md). The automatic chain is as good (540 cells right against 535, of 581) and refuses 1 tray.

## Limits

- **Not tested on our own trays**, and never trained on white foam with round cells full of soil.
- **A row or column can still be missing**, mostly on a strongly curved photo. Compare rows × columns with the known size of your tray.
- **Fisheye:** a very young tray or one covered by leaves shows too few cells to measure the lens. Giving the number by hand (`--lens -0.33`) did not help on the test photos: 34 of 44 right, against 36.
- **When the photo cuts the tray**, V2 counts the complete rows it sees and does not say that the others are missing. Keep the whole tray in the photo.
- The test photos come from the same public sets as the training photos (other trays). Expect less on a new kind of tray.
- Only 7 plug trays in the test: the 100 % there is not a precise number.

## Train again

```powershell
python computer_vision/scripts/build_tray_grids.py             # true grids of the public photos
python computer_vision/modele/v2/build_v2_data.py              # training pictures
python computer_vision/modele/v2/train_v2.py trays             # about 11 minutes on the RTX 2050
python computer_vision/modele/v2/train_v2.py cells             # about 12 minutes
python computer_vision/modele/v2/evaluate_v2.py test           # score of the trays
python computer_vision/modele/v2/evaluate_chain.py test        # score of the whole chain
```

Copy `resultats/<name>/weights/best.pt` to `weights/v2_trays.pt` and `weights/v2_cells.pt`. The models in use were trained from zero: 60 epochs for the cells, 40 for the trays. The training pictures include fisheye trays, and copies of normal photos bent by computer.

**Licence of the models:** Ultralytics (AGPL-3.0), trained on CC BY 4.0 photos only.
