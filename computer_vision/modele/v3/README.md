# V3: the trained cell classifier

A small neural network (YOLO26n-cls, 1.5 million parameters) that looks at one cell crop and gives a score from 0 (empty) to 1 (sprouted). Trained on 24/12/2026, **on public photos only**: a first time on perfectly cut cells, then on cells cut like a real grid does. The third training, without the photos that show no tray, is the model in use.

```powershell
python computer_vision/scripts/build_grid_crops.py  # cut the cells like a real grid (40 seconds)
python computer_vision/modele/v3/train_v3.py       # 5 to 17 minutes per run on the RTX 2050
python computer_vision/modele/v3/evaluate_v3.py    # score every run and V0 on the same test cells
python computer_vision/modele/v3/count_trays.py photo.jpg   # count every tray of a photo (corners by hand; automatic: see V2)
```

The model in use is `computer_vision/modele/v3/weights/v3_cells.pt` (3 MB, in git). `v3_cells_first.pt` is the first training, kept to compare. After a new training, a model only replaces `v3_cells.pt` if it scores better.

**Licence of the models:** made with Ultralytics (AGPL-3.0) and trained partly on the Kaggle plugs (CC BY-NC-SA 4.0, non-commercial). For a commercial use, train again without that set.

**See it work:** [10 photos step by step, with scores](step_by_step.md) and [before / after the second training](before_after.md), both made with the second training. The newest pictures are in the [V2 comparison](../v2/comparison.md).

## Third training: without the photos that show no tray

28 Cabai photos show loose cubes in a bowl or on a bench, not a tray. They are no longer used, neither for training nor for testing. Everything else is the same as in the second training.

**Cabai test cells (1,473), cut like a real grid, 3 runs each:**

| | V0 (green score) | Second training | Third training |
|---|---|---|---|
| Sprouted found | 21 % | 84 to 89 % | 86 to 88 % |
| Empty found | 83 % | 91 to 92 % | **97 %** |
| Wrong | 22 % | 3 to 4 % | 3 % |
| Unsure | 10 % | 4 to 7 % | **2 to 3 %** |
| Small shoots / roots found (67 cells) | 57 % | 67 to 72 % | 66 to 76 % |

**Better on empty cells, no better on sprouts.** On the 68 test photos of the whole chain, the new model finds 92 % of the empty cells (80 % before), but calls 16 % of the sprouted cells empty (9 % before). Cells that were "unsure" are now more often called empty.

The model in use is run `tray_seed0`, epoch 5: the best score **on the validation trays**, as before.

## Second training: cells cut like a real grid

The first V3 learned from cells cut tightly around their label box. A real grid cuts wider and a bit off-centre, and V3 then gave many false alarms. For the second training each cell is used 4 times: once cut on its label box, 3 times cut at the real distance between the cells of its photo, with small errors of size and position ([`build_grid_crops.py`](../../scripts/build_grid_crops.py)). In 1 case out of 10, up to 20 % of the cell is hidden, like a cell cut by the photo.

**Cabai test cells (1,501), cut like a real grid:**

| | V0 (green score) | First training, 3 runs | Second training, 3 runs |
|---|---|---|---|
| Sprouted found | 27 % | 82 to 87 % | 84 to 89 % |
| Empty found | 83 % | 54 to 71 % | **91 to 92 %** |
| Wrong | 22 % | 9 to 23 % | **4 to 5 %** |
| Unsure | 10 % | 11 to 20 % | **4 to 7 %** |
| Small shoots / roots found (87 cells) | 67 % | 56 to 74 % | 67 to 70 % |

On perfectly cut cells it stays about the same: 87 to 94 % of sprouted and 92 to 97 % of empty found, 2 to 3 % wrong.

**Real trays with the grid placed by hand:**

| | First training (model used) | Second training (model used) | The 3 other new runs |
|---|---|---|---|
| 10 example photos, right (404 cells) | 324 | **341** | 360, 347, 352 |
| ... false alarms | 26 | **10** | 20, 7, 14 |
| Three more trays, right (213 cells) | 174 | **194** | 197, 188, 193 |

All four new runs beat the first V3. The model kept then was run `grid_seed0`, epoch 1, because it has the best score **on the validation trays**. Run `grid_seed1` does better on these photos, but they are test photos: choosing on them would make the score look better than it is. The fourth run includes the plug-tray set, again with no clear gain.

**What did not improve:** white shoots without green, and the foam board with small cubes far apart, which got worse (6 of 19 right, 12 before).

These example photos also showed us the problem in the first place, so they are not a fully independent test.

## First training: cells cut perfectly

Test trays never seen in training. Empty = score below 0.30, sprouted = above 0.70, unsure in between. Labels: the reviewed ones ([doc 02](../../documentation/02_dataset_preparation.md)).

**Cabai, the hard source (1,501 cells, 8 trays):**

| | V0 (green score) | V3, 3 runs | V3 with plug-tray set, 1 run |
|---|---|---|---|
| Sprouted found | 48 % | **87 to 90 %** | 93 % |
| Empty found | 81 % | **98 %** | 96 % |
| Wrong | 19 % | **2 to 3 %** | 3 % |
| Small shoots / roots found (87 cells) | 69 % | 66 to 76 % | 79 % |

Broccoli, plug tray and Kaggle: V3 finds 100 % of the sprouted cells, like V0. On broccoli it finds 86 to 94 % of the 120 empty cells (V0: 75 %).

**How sure is this?** One tray holds 264 of the 397 sprouted Cabai cells. When the 8 trays are drawn again at random, "sprouted found" moves between about 58 and 93 %. Expect a real difference with V0, not an exact number.

**Plug-tray set or not?** No clear winner: with it, slightly more sprouted cells found and slightly more false alarms, from one run only. The three runs without it recognise 100 % of the plug-tray seedlings although they never saw that set. The first model was trained without it (run `seed2`, best validation score of the three; kept as `weights/v3_cells_first.pt`), because black trays with white perlite have almost no empty example and this test cannot show the harm.

## What it gets wrong

From the first training. Cells its three runs get wrong on average (28 of 4,123). Red = the cell to judge; the number is the score.

![Mistakes](exemples/mistakes.jpg)

1. **White or yellow shoots and roots without green** (8, 18, 22 to 27) are called empty. The model still relies mostly on green.
2. **A neighbour's leaf over an empty cell** (0 to 4) is called sprouted.
3. **Doubtful labels** (10, 11, 14 to 16, 19 to 21): very blurry cells marked sprouted that perhaps nobody can judge. They were left as they are: changing test labels after seeing the model's answers would make the score look better than it is.

## Limits

- **Not tested on our own trays.** This is the only score that counts, and it does not exist yet.
- **Small cubes far apart** (foam board) are not solved: the training stops at a cell 2.2 times wider than the label box.
- The scores above use a grid placed by hand. With the automatic grid, V3 loses 1 to 3 points: see [V2](../v2/README.md).
- Roots alone are not solved: 226 training examples. Close-up photos of our own trays in the first days after sowing are what will help most.
- Ultralytics is AGPL-3.0: see [doc 06](../../documentation/04_vision_models.md).
