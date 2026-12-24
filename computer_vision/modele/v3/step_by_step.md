# V3 step by step, on 10 different photos

> **Older page.** Made with the second training. The model in use now is the [third](README.md), and photo 7 (loose cubes, no tray) is no longer used for tests.

This page follows 10 photos from the camera picture to the final count, and gives a score for each step and each version.

- None of these photos was used to train V3.
- **None is a photo of our own trays yet**: they are public photos.
- They were chosen to be different from each other, not to be typical. For the score on all test cells, see the [V3 page](README.md).

## In short

| All 10 photos, 404 cells | V0, setting 0.15 (used below) | V0, setting 0.04 (normal tool) | V3, first training | V3, second training (used below) |
|---|---|---|---|---|
| **Right answers** | 68 % | 74 % | 80 % | **84 %** |
| Sprouted cells found (188) | 51 % | 75 % | **88 %** | 86 % |
| Empty cells found (216) | **84 %** | 73 % | 74 % | 83 % |
| Wrong answers | 24 % | 17 % | 9 % | **7 %** |
| Unsure | 8 % | 9 % | 11 % | 9 % |

**The most important finding:** the first V3 only knew perfectly cut cells, and gave many false alarms on a real grid. It was trained again on cells cut like a grid does ([how](README.md#second-training-cells-cut-like-a-real-grid)): 26 false alarms became 10. Two weak points remain: white shoots (photo 5) and small cubes far apart (photo 6, worse than before).

## The steps

| Step | What happens | Done by |
|---|---|---|
| 1. Photo | The picture as it comes from the camera | — |
| 2. Tray corners | The 4 corners of the cell area | A person, until V2 |
| 3. Straighten | The tray becomes a flat rectangle | Program |
| 4. Grid | The tray is divided into rows × columns. Cells with more than 20 % outside the photo are grey and not scored | A person types rows × columns, until V1 |
| 5. Cell + border | Each cell is cut out with half a cell of its neighbours around it | Program |
| 6a. V0 score | Share of green in the centre of the cell | V0 |
| 6b. V3 score | The trained model gives 0 to 1 | V3 |
| 7. Decision | Below 0.30 = empty, above 0.70 = sprouted, in between = unsure | Program |

**How to read the pictures.** Green = sprouted, orange = unsure, red = empty, grey = cut. The dots in picture 4 are the true answer; an orange dot means nobody can judge that cell, so it is not counted. A white X is a wrong answer. The four cells in picture 5 are chosen to show mistakes and disagreements first, so they look worse than the average.

## The 10 photos

### Photo 1: Whole rockwool tray, almost no sprouts

![Photo 1](exemples/steps/photo1.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 80 of 82 | 0 of 1 | 80 of 81 | 1 | 1 |
| V3 | 69 of 82 | 1 of 1 | 68 of 81 | 5 | 8 |

Each cell is only 20 × 25 pixels. V0 looks good only because there is almost nothing green to find. V3 calls 5 empty cells sprouted (14 before the second training).

### Photo 2: Whole rockwool tray, small seedlings

![Photo 2](exemples/steps/photo2.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 78 of 103 | 1 of 26 | 77 of 77 | 23 | 2 |
| V3 | 93 of 103 | 20 of 26 | 73 of 77 | 6 | 4 |

Tiny seedlings. V0 misses 23 of 26; V3 finds 20 of 26 with 1 false alarm (before the second training: 23 of 26 with 5 false alarms).

### Photo 3: Closer view, green leaves

![Photo 3](exemples/steps/photo3.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 12 of 26 | 8 of 22 | 4 of 4 | 9 | 5 |
| V3 | 24 of 26 | 20 of 22 | 4 of 4 | 2 | 0 |

Green leaves, cells of a good size. V3 works well here. It also counts leaning leaves for the right cell; V0 misses them because the leaf is outside the cell's centre.

### Photo 4: Early stage: small shoots and roots

![Photo 4](exemples/steps/photo4.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 9 of 24 | 9 of 9 | 0 of 15 | 15 | 0 |
| V3 | 16 of 24 | 5 of 9 | 11 of 15 | 0 | 8 |

V0 calls everything sprouted: this rockwool is yellow-green. V3 makes no wrong answer, but it is unsure for 8 cells, 4 of them real shoots.

### Photo 5: Early stage, camera at an angle

![Photo 5](exemples/steps/photo5.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 10 of 28 | 10 of 10 | 0 of 18 | 18 | 0 |
| V3 | 20 of 28 | 2 of 10 | 18 of 18 | 4 | 4 |

Straightening corrects the angle well, and the bottom right cell, slightly cut by the photo, is still scored. V3 finds only 2 of 10 early shoots: white, without leaves. **This is the main weakness.**

### Photo 6: Foam board, small dark cubes far apart

![Photo 6](exemples/steps/photo6.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 19 of 19 | 0 of 0 | 19 of 19 | 0 | 0 |
| V3 | 6 of 19 | 0 of 0 | 6 of 19 | 3 | 10 |

The cubes are tiny compared with the cell. **The second training made this worse** (12 of 19 before): the grid cell is almost 6 times wider than the cube, and the training stops at 2.2 times. Our own foam trays look more like this photo than like the others, so they must be photographed and added.

### Photo 7: Loose cubes, no real tray

![Photo 7](exemples/steps/photo7.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 9 of 10 | 9 of 9 | 0 of 1 | 1 | 0 |
| V3 | 9 of 10 | 9 of 9 | 0 of 1 | 1 | 0 |

No tray, so a regular grid fits only roughly. It still works here because the cubes are large and the shoots are clear; the one empty cube is a false alarm.

### Photo 8: Plug tray outdoors, white perlite

![Photo 8](exemples/steps/photo8.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 54 of 72 | 53 of 71 | 1 of 1 | 9 | 9 |
| V3 | 71 of 72 | 71 of 71 | 0 of 1 | 0 | 1 |

V3 recognises all 71 seedlings although this kind of tray was left out of its training. It is unsure about the only empty cell.

### Photo 9: Black tray, large leaves, photo cuts the tray

![Photo 9](exemples/steps/photo9.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 2 of 2 | 2 of 2 | 0 of 0 | 0 | 0 |
| V3 | 2 of 2 | 2 of 2 | 0 of 0 | 0 | 0 |

The photo shows only part of the tray: 7 of the 9 cells are cut and rightly not scored. Two cells are far too few for a score.

### Photo 10: Fisheye camera above a tray

![Photo 10](exemples/steps/photo10.jpg)

| | Right | Sprouted found | Empty found | Wrong | Unsure |
|---|---|---|---|---|---|
| V0 | 3 of 38 | 3 of 38 | 0 of 0 | 19 | 16 |
| V3 | 31 of 38 | 31 of 38 | 0 of 0 | 6 | 1 |

The lens bends the lines, so the grid drifts at the left side. V3 sees half a cell around each cell and still finds 31 of 38 (34 before the second training). The camera calibration will correct the grid itself.

## Several trays in one photo, and trays cut by the photo

In the 10 examples above only one tray per photo was marked, by hand. [`count_trays.py`](count_trays.py) counts **every tray you mark**, each with its own grid and its own result:

```powershell
python computer_vision/modele/v3/count_trays.py photo.jpg
```

Click the 4 corners of a tray, press Enter, type its rows x columns, then go on with the next tray. Esc = no more trays. **Finding the trays automatically is V2, not built yet.**

### How cut lines are handled

1. Mark only the **complete** cells of the tray. They alone decide the grid.
2. Say how many lines are cut on each side. They are added outwards with the same spacing, so a cut line can never bend the grid of the tray.
3. A cell is scored when **at most 20 %** of it is outside the photo (it was 3 % before). Otherwise it is grey and not counted.

Why 20 %: we hid a part of 1,429 complete Cabai test cells, from each of the 4 sides, and scored them again with V3 (second training).

| Part of the cell hidden | Sprouted found | Empty found | Wrong |
|---|---|---|---|
| 0 % | 89 % | 97 % | 2.6 % |
| 3 % (old limit) | 87 % | 97 % | 2.6 % |
| 10 % | 87 % | 97 % | 2.7 % |
| **20 % (new limit)** | **87 %** | **97 %** | **2.9 %** |
| 30 % | 81 % | 96 % | 3.4 % |
| 40 % | 70 % | 98 % | 5.8 % |
| 50 % | 62 % | 97 % | 8.3 % |

This is a simulation on perfectly cut cells. The same limit applies to V0.

### Examples

A white dot marks a cell that is partly cut but still scored.

**Four trays.** Trays 1 and 2 are counted. Only a strip of tray 3 is visible (38 % of each cell is missing): not counted. Tray 4: the complete row is counted, the cut row is not. No score here: this photo has no cell labels.

![Four trays](exemples/multi/MVIMG_20250308_102424.jpg)

**A tray cut on three sides.** The left column and the bottom row are now scored, the right column (more than half missing) is not. That is 12 more cells; 9 of them can be judged and V3 gets all 9 right. Whole photo: 33 of 35 right.

![Tray cut on three sides](exemples/multi/IMG_1799.jpg)

**Two trays, small seedlings.** Tray 1: 93 of 103 right. Tray 2: 77 of 88 right, but only 7 of the 13 sprouted cells are found.

![Two trays with small seedlings](exemples/multi/IMG_1725.jpg)

**Two trays, almost nothing sprouted.** V3 announces 11 sprouted cells (**53 before the second training**), while 3 cells are labelled sprouted; 61 more cells cannot be judged. On the 169 empty cells it makes 7 false alarms (27 before).

![Two trays almost empty](exemples/multi/IMG_1607.jpg)

## Score of each step

### Steps 2 to 4: corners, straightening and grid

The corners and the grid were placed by hand, so this measures how well a flat, regular grid fits a real tray, not an automatic tool. The error is the distance between the centre of the grid cell and the centre of the real cell, in cell widths. "Well placed" means an error below a quarter of a cell.

| Photo | Cell size in the photo (pixels) | Mean error | Cells well placed | Cells cut |
|---|---|---|---|---|
| 1. Whole rockwool tray, almost no sprouts | 20 × 25 | 0.16 | 96 % | 0 |
| 2. Whole rockwool tray, small seedlings | 23 × 18 | 0.13 | 98 % | 0 |
| 3. Closer view, green leaves | 66 × 50 | 0.10 | 89 % | 0 |
| 4. Early stage: small shoots and roots | 82 × 60 | 0.07 | 100 % | 0 |
| 5. Early stage, camera at an angle | 73 × 57 | 0.11 | 97 % | 0 |
| 6. Foam board, small dark cubes far apart | 68 × 51 | 0.05 | 100 % | 0 |
| 7. Loose cubes, no real tray | 98 × 73 | 0.11 | 100 % | 0 |
| 8. Plug tray outdoors, white perlite | 52 × 40 | not measured | fits by eye | 0 |
| 9. Black tray, large leaves, photo cuts the tray | 184 × 245 | 0.18 | 75 % | 7 |
| 10. Fisheye camera above a tray | 77 × 76 | 0.19 | 85 % | 0 |

Lowest: photo 9 (the labels there surround the whole plant, not the cell), the fisheye photo 10, and photo 3. **All the cells are smaller than the 100 pixels we want for seeing roots**, except in photo 9.

### Step 5: cutting the cell

V3 on the same 294 cells (photos 1 to 7 and 9), changing only how the cell is cut. The first training was measured on 293 of them:

| How the cell is cut | First training, right | Second training, right | False alarms, first → second |
|---|---|---|---|
| Perfect: centred on the cube, tight around it (like the training images) | 93 % | 93 % (274) | 1 → 2 |
| Position from the grid, tight size | 91 % | 91 % (269) | 5 → 1 |
| Perfect position, size from the grid | 83 % | 83 % (244) | 8 → 13 |
| Position and size from the grid | 75 % | 82 % (241) | 19 → 10 |
| **The real pipeline** (same, plus straightening) | **76 %** | **81 %** (239) | 26 → 10 |

Size matters most. The first training images were cut tightly around the rockwool cube, but a grid cell also contains the walls around it: 1.0 to 1.5 times wider here, and almost 6 times on the foam board. The second training adds cells cut this way. It helps on the trays and hurts on the foam board: **without photo 6, the real pipeline goes from 77 % to 85 % right**.

### Steps 6 and 7: score and decision, photo by photo

| Photo | V0 right | V3 right | V3 right with perfect cutting |
|---|---|---|---|
| 1. Whole rockwool tray, almost no sprouts | 98 % | 84 % | 98 % |
| 2. Whole rockwool tray, small seedlings | 76 % | 90 % | 93 % |
| 3. Closer view, green leaves | 46 % | 92 % | 96 % |
| 4. Early stage: small shoots and roots | 38 % | 67 % | 96 % |
| 5. Early stage, camera at an angle | 36 % | 71 % | 75 % |
| 6. Foam board, small dark cubes far apart | 100 % | 32 % | 100 % |
| 7. Loose cubes, no real tray | 90 % | 90 % | 80 % |
| 8. Plug tray outdoors, white perlite | 75 % | 99 % | — |
| 9. Black tray, large leaves, photo cuts the tray | 100 % | 100 % | 100 % |
| 10. Fisheye camera above a tray | 8 % | 82 % | — |
| **All cells** | **68 %** | **84 %** | 93 % (photos 1 to 7 and 9) |

## Score of each version

| Version | What it adds | State | Score on these 10 photos |
|---|---|---|---|
| **V0** | Corners and grid by hand, green colour | Done | 68 to 74 % right, 51 to 75 % of sprouted found, depending on the green setting |
| **V1** | Automatic grid | **Not built** | No score. The grid by hand sets the level to reach |
| **V2** | Automatic tray corners | **Not built** | No score |
| **V3** | Trained model for the score | Trained twice | **84 % right, 86 % of sprouted found**, corners and grid still by hand |
| **V4** | Live video | **Not built** | No score |
| **V5** | Ready for the Raspberry Pi | **Not built** | No score |

The goal set for V3 in the [work plan](../../../documents/work_plan.md) is at least 95 % of empty **and** of sprouted cells recognised, and at most 5 % unsure. **V3 does not reach it yet** on a real grid.

## Notes on the measurement

- True answers: the labels reviewed by eye for photos 1 to 7 and 9 ([doc 02](../../documentation/02_dataset_preparation.md)). Photos 8 and 10 have no usable cell labels; they were judged by eye before any score was seen.
- The pictures and the tables per photo use the V0 setting that was best on the validation trays (`full_green` = 0.15). The V0 tool ships with 0.04, which does better on these 10 photos: both are in the first table.
- With 2 to 103 cells per photo, a score for one photo is only an example. The totals are dominated by photos 1, 2 and 8.
- Make the page's pictures and numbers again: `python computer_vision/modele/v3/make_steps_v3.py`.
