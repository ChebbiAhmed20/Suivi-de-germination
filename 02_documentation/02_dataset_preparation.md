# 2. The dataset: where it comes from, how we prepared it, what we got

This document shows the public datasets we collected, how we turned them into one per-cell dataset, and what the result looks like.

- Script: [`05_scripts/build_cell_dataset.py`](../05_scripts/build_cell_dataset.py)
- Output: `04_donnees/cells/`
- Figures: made from the real data by [`05_scripts/make_doc_figures.py`](../05_scripts/make_doc_figures.py)

---

## 1. The sources

We reviewed about 15 public datasets and papers. Five were downloaded. Each picture below is a real image from the dataset with its own labels drawn on it.

### Broccoli seedlings (Roboflow): white tray, our closest match

![Broccoli sample](img/src_rf_broccoli_seedling_v1.jpg)

| | |
|---|---|
| Link | [eshu-broccoli/seedling](https://universe.roboflow.com/eshu-broccoli/seedling-f9rmf) · CC BY 4.0 |
| Images | 768 close-ups (6 to 9 cells each), 512 × 512 |
| Labels | one box per cell: seedling, noseedling, twoseedling, weak, askew, processed |
| Strong point | **White tray with dark soil, seen from above**, like ours |
| Weak point | Older seedlings; few empty cells (221 crops) |

### Dataset Cabai (Roboflow): early stages and many empty cells

![Cabai sample](img/src_rf_cabai_v3.jpg)

| | |
|---|---|
| Link | [new-workspace-cf1ly/dataset-cabai](https://universe.roboflow.com/new-workspace-cf1ly/dataset-cabai) · CC BY 4.0 |
| Images | 335 whole trays, 416 × 416 |
| Labels | one box per cube: *Tidak Berkecambah* (not germinated, red), *Berkecambah* (germinated) and *Daun_Kotiledon* (cotyledon leaves) (green) |
| Strong point | **The only set with many not-germinated cells and very early sprouts** |
| Weak point | Black tray and rockwool cubes; small images, so some crops are blurry |

### Plug-tray v9 (Roboflow): phone photos of nursery trays

![Plug-tray sample](img/src_rf_plug_tray_v9.jpg)

| | |
|---|---|
| Link | [plug-finding](https://universe.roboflow.com/plug-finding/-sjumb/dataset/9) · CC BY 4.0 |
| Images | 155 (67 real photos + flipped/rotated copies made by Roboflow) |
| Labels | seedling (green); "plug" (blue) |
| Strong point | Real nursery photos, white perlite, many seedlings per image |
| Weak point | Black trays; **no empty-cell label** (the blue "plug" box is the whole tray, see section 4) |

### plant-project-trays (Roboflow): for finding the tray

![Plant trays sample](img/src_rf_plant_trays_v1.jpg)

| | |
|---|---|
| Link | [miguel-espinosa/plant-project-trays](https://universe.roboflow.com/miguel-espinosa/plant-project-trays) · CC BY 4.0 |
| Images | 841 (about 280 photos × 3 augmented copies), 960 × 540 |
| Labels | one **tray outline** (polygon) per image |
| Use | Trains the tray finder (step 1 of the pipeline). **Not** used for cell crops |

### Germination Seedling Detection (Kaggle): single plugs

![Kaggle sample](img/src_kaggle_logiqs_plugs.jpg)

| | |
|---|---|
| Link | [Kaggle](https://www.kaggle.com/datasets/jeroencrompvoets/germination-seedling-detection) · **CC BY-NC-SA 4.0 (non-commercial)** |
| Images | 450 photos of one round plug each, 251 × 251 |
| Labels | Pascal VOC XML: Basil (each seedling), Nothing |
| Use | Optional. Already a single-cell view with white perlite, but many seeds per plug |

### Not kept

| Source | Why not |
|---|---|
| Missing Seedling (Roboflow) | Aerial photos of field rows, no trays |
| Rice UAV (Roboflow) | Field photos from a drone |
| Aarhus Plant Seedlings | One plant per photo, for species identification |
| MDPI cabbage, Light-YOLO-Pepper, Utah | Data not released (method only) |
| Plant Methods 2020 | Data on request only |
| INRAE RGB-D (2025) | Public, but the repository was down for maintenance (to retry) |

---

## 2. One common set of labels

Every dataset names its labels differently (some in Indonesian). We map them all to our two classes:

| Our class | Broccoli | Cabai | Plug-tray | Kaggle |
|---|---|---|---|---|
| **empty** | noseedling | Tidak Berkecambah | (none) | image with only "Nothing" |
| **sprouted** | seedling, twoseedling, weak, askew | Berkecambah, Daun_Kotiledon | seedling | image with at least one "Basil" |
| *skipped* | processed | | plug (whole tray) | |

The model is trained on **two classes only** (empty, sprouted) and outputs a score from 0 to 1. "Unsure" is not a trained class: it comes from thresholds on the score (see [01_model_pipeline.md](01_model_pipeline.md), step 5). Cells we mark "unsure" in our own photos are kept out of training and used only to set the thresholds.

---

## 3. How one cell image is made

For every labelled box:

1. Take the box (yellow).
2. Make it square and add **half a cell of border on each side** (red): the crop is two cells wide, with the cell in the centre and part of its neighbours around it. Where the photo ends, the border is filled with black.
3. Cut it out and resize it to 128 × 128 pixels.

**Why the border:** a leaf or a root often leans into the next cell. With the border, the model sees the whole plant and learns to answer only for the **centre** cell: "does a plant grow from this cell's seed?". The label is always about the centre cell.
4. Save it in the folder of its class, in the same split (train / val / test) as its source image.

![From a labelled box to a 128 x 128 cell image with its border](img/crop_steps.jpg)

*Real example from the broccoli set.*

**Keeping splits apart.** A crop always stays in the split of its source image, so the test images are never near-copies of training images. The Kaggle set has no split, so the script groups all photos of the same plug and sends each group to one split (80 / 10 / 10).

---

## 4. Problems found and fixed

We checked random crops from every source before accepting the result.

| Problem | What we did |
|---|---|
| Plug-tray "plug" boxes outline the **whole tray**, not an empty cell. 155 wrong "empty" crops | Label skipped |
| Broccoli "processed" has only 2 boxes and an unclear meaning | Label skipped |
| Empty class folders confuse training tools (they count as a class) | The script deletes empty folders at the end; "unsure" cells from our photos go to a separate `holdout_unsure/` folder |
| Some Cabai photos are small and blurry | Kept for now; they are the weakest part of the data |

---

## 5. The result

About **32,000 cell images**, 128 × 128 pixels (cell in the centre + border):

| Split | empty | sprouted | total |
|---|---|---|---|
| train | 4,553 | 20,697 | 25,250 |
| val | 1,306 | 3,073 | 4,379 |
| test | 927 | 1,723 | 2,650 |

![Cell crops per source](img/counts_chart.png)

Random examples from each source and class:

![Contact sheet of cell crops](img/cells_sheet.jpg)

**What the chart shows:**

- **Unbalanced:** about 4.5 sprouted images for each empty one in training. Most of the extra sprouted images come from the plug-tray set (14,321), which is only 67 real photos with flipped copies.
- **Empty cells come almost only from Cabai** (6,555 of 6,786). So the model's idea of "empty" will at first be "a rockwool cube with nothing on it", not "white foam with dark soil". Our own photos must fix that.
- **Very different looks:** rockwool cubes, dark soil in white trays, white perlite in black trays. That variety helps the model generalise, but none of it is our exact tray.

---

## 6. Files produced

```
04_donnees/cells/
├─ train/  empty/  sprouted/       one .jpg per cell
├─ val/    empty/  sprouted/
├─ test/   empty/  sprouted/
├─ manifest.csv    one line per crop: file, split, class, source, licence,
│                  original image, original label, box position
└─ summary.json    counts per split, class and source
```

File names show the origin: `rf_cabai_v3__IMG_1775_JPG.rf.e68...__12.jpg` is box 12 of that Cabai image.

To rebuild (about 45 seconds):

```powershell
python 05_scripts/build_cell_dataset.py --include-noncommercial
```

Without `--include-noncommercial`, the Kaggle set is left out.
