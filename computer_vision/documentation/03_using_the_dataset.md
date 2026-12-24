# 3. How to use the dataset

This document explains how to train the two models of the pipeline (see [01_model_pipeline.md](01_model_pipeline.md)) with the data prepared in [02_dataset_preparation.md](02_dataset_preparation.md), how to add our own photos, and how to judge the result.

> **State on 24/12/2026:** the cell classifier (section 1) is trained on public data, see [V3](../modele/v3/README.md). The tray finder (section 2) is trained too, see [V2](../modele/v2/README.md). The rest (our own photos, thresholds, Raspberry Pi) has not been run yet: those commands are the planned starting point.

---

## The plan in one picture

```mermaid
flowchart TB
    P[Public data<br/>computer_vision/donnees/cells] --> T1[1. Pre-train<br/>cell classifier]
    O[Our white-tray photos<br/>labelled per cell] --> T2[2. Fine-tune<br/>on our photos]
    T1 --> T2
    T2 --> E[3. Test on 2 of OUR trays<br/>never seen in training]
    E --> X[4. Export to NCNN<br/>run on Raspberry Pi 5]
    TR[plant-project-trays<br/>+ our photos] --> S[Tray finder<br/>YOLO segmentation] --> X
```

**The rule that matters most:** public data is for **pre-training** only. The final score must always be measured on **our own trays**, and never on trays used for training.

---

## 0. Install

```powershell
pip install ultralytics
```

Ultralytics installs PyTorch and OpenCV with it. A graphics card (GPU) makes training much faster but is not required for these small models. Google Colab (free GPU) is also fine: upload the `computer_vision/donnees/cells` folder as a zip.

---

## 1. Train the cell classifier

> **Done on 24/12/2026** with [`train_v3.py`](../modele/v3/train_v3.py) (YOLO26n-cls, trained three times): see the [V3 results](../modele/v3/README.md). Since the second training it also uses `cells_grid/`, the same cells cut like a real grid ([`build_grid_crops.py`](../scripts/build_grid_crops.py)). Use that script, not the command below, whose default settings crop and cut out parts of the image, which can hide the centre cell.

`computer_vision/donnees/cells` already has the layout that YOLO's classify mode expects (`train/`, `val/`, `test/`, one folder per class).

```powershell
yolo classify train data=computer_vision/donnees/cells model=yolo11n-cls.pt imgsz=128 epochs=50 batch=128
```

| Setting | Why |
|---|---|
| `yolo11n-cls.pt` | The smallest ("nano") classifier, pre-trained on ImageNet. Small enough for the Pi. Newer versions (e.g. YOLO26) can replace it later |
| `imgsz=128` | Same size as our crops (cell in the centre + border) |
| `epochs=50` | Starting point; stop earlier if the validation score stops improving |

Results go to `runs/classify/train/`: the best model is `weights/best.pt`, and the folder also has the accuracy curves and a confusion matrix.

The model has two classes. Its probability for **sprouted** is the cell's **score from 0 to 1**:

```python
from ultralytics import YOLO
model = YOLO("runs/classify/train/weights/best.pt")
r = model("computer_vision/donnees/cells/test/empty/some_cell.jpg")[0]
sprouted_id = [k for k, v in r.names.items() if v == "sprouted"][0]
score = float(r.probs.data[sprouted_id])          # 0 = empty ... 1 = sprouted
state = "empty" if score < 0.30 else "sprouted" if score > 0.70 else "unsure"
```

Check it on the test split:

```powershell
yolo classify val model=runs/classify/train/weights/best.pt data=computer_vision/donnees/cells split=test
```

### Dealing with the imbalance

Training has about 2.5 sprouted images for each empty one. A model can then score well just by saying "sprouted" too often. Three options, simplest first:

1. **Leave out the plug-tray set**, which is most of the extra sprouted images (5,206 cells, all sprouted):

   ```powershell
   python computer_vision/scripts/build_cell_dataset.py --only rf_broccoli_seedling_v1 rf_cabai_v3 own_white_foam
   ```

   That gives about 6,100 empty and 6,300 sprouted crops: well balanced.

2. **Look at the confusion matrix, not only the accuracy.** What matters is how many empty cells are called sprouted (count too high) and the reverse (count too low).

3. **Weighted sampling in plain PyTorch**, if you want full control. Each class is then drawn equally often:

   ```python
   import torch
   from torchvision import datasets, transforms, models

   tf = transforms.Compose([transforms.Resize(96), transforms.ToTensor()])
   train = datasets.ImageFolder("computer_vision/donnees/cells/train", tf)
   counts = torch.bincount(torch.tensor(train.targets))
   weights = (1.0 / counts)[train.targets]
   sampler = torch.utils.data.WeightedRandomSampler(weights, len(weights))
   loader = torch.utils.data.DataLoader(train, batch_size=128, sampler=sampler)

   model = models.mobilenet_v3_small(weights="DEFAULT")
   model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, len(train.classes))
   ```

---

## 2. Train the tray finder

> **Done on 24/12/2026**, differently: see [V2](../modele/v2/README.md). The text below is the first plan, kept for reference.

The plant-project-trays dataset is already in YOLO segmentation format. Roboflow's `data.yaml` uses paths like `../train/images`, which do not work from our folder layout. Open `computer_vision/donnees/rf_plant_trays_v1/data.yaml` and change the first lines to:

```yaml
path: .
train: train/images
val: valid/images
test: test/images
```

Then:

```powershell
yolo segment train data=computer_vision/donnees/rf_plant_trays_v1/data.yaml model=yolo11n-seg.pt imgsz=640 epochs=50
```

**Fix the split first.** All 337 different photos were checked on 24/12/2026 and their outlines are right, but Roboflow's split puts the same trays in train, val and test, and 6 photos have copies in two splits. Split by tray (T1 to T6 in the file names) before trusting the score.

The tray only needs to be found roughly: the grid step corrects small errors. This model should reach a good score quickly. Its weak point will be our **white** foam trays, which it has never seen, so add 30 to 50 of our photos with the tray outline drawn.

---

## 3. Add our own photos

This is the step that will make the biggest difference.

1. Take photos with the [picture guide](../collecte_photos/guide_simple/index.html).
2. Create a project in Roboflow (type **Object Detection**) and upload them.
3. Draw **one box around every cell** and give it a label: `empty` or `sprouted`. Use `unsure` only when you really cannot tell: those cells are kept out of training and used to set the thresholds. Roboflow's "Smart Polygon" and label assist tools speed this up.
   Include **several crops and tray sizes**: the model must not depend on the species, and the automatic grid must be tested on every size.
4. Keep **2 trays completely aside** for the final test: do not upload them to the training project.
5. Export in **YOLOv8** format into `computer_vision/donnees/own_white_foam/`.
6. Rebuild the cell dataset. The script finds the new folder by itself:

   ```powershell
   python computer_vision/scripts/build_cell_dataset.py --include-noncommercial
   ```

7. **Fine-tune** the model from step 1 on the new data instead of starting from zero:

   ```powershell
   python computer_vision/scripts/build_grid_crops.py
   python computer_vision/modele/v3/train_v3.py --model v3_cells.pt --name own_photos
   ```

Once we have enough of our own photos (a few thousand cells), also try training **only** on our data and compare: sometimes the public data stops helping.

---

## 4. Set the score thresholds

The model gives a score from 0 to 1; two thresholds decide empty / unsure / sprouted. Set them on **our own labelled photos** (the validation trays, not the 2 test trays):

1. Run the model on every labelled cell and keep its score.
2. Try threshold pairs (for example 0.20/0.80, 0.30/0.70, 0.40/0.60).
3. For each pair, measure: cells counted wrong, and share of cells sent to "unsure".
4. Keep the pair with few errors and an "unsure" share the team can check by hand (target ≤ 5 %).

Check again when a new crop or tray type is added: a score of 0.8 does not automatically mean "80 % sure".

## 5. Use `manifest.csv` to pick and check data

Every crop has one line saying where it came from. For example, with pandas:

```python
import pandas as pd
m = pd.read_csv("computer_vision/donnees/cells/manifest.csv")

m.groupby(["source", "class"]).size()            # counts per source
m[m.license.str.contains("NC")]                  # non-commercial crops
m[(m.source == "rf_cabai_v3") & (m.split == "test")]  # one source, one split
```

It is also how to trace a mistake: if the model gets a crop wrong, `orig_image` and `x0..y1` show exactly which photo and which box it came from.

---

## 6. Judge the result the way the nursery will

Accuracy per cell is not the final measure. What the nursery sees is the **count per tray**. For each test tray, compare:

| Measure | How | Goal (to agree with the club) |
|---|---|---|
| Count error | \|model count − hand count\| ÷ cells in the tray | As low as possible, e.g. under 3 % |
| Empty called sprouted | from the confusion matrix | Low: it hides failed cells |
| Sprouted called empty | from the confusion matrix | Low: it creates false alerts |
| "unsure" rate | share of cells whose score falls between the thresholds | Small enough to check by hand (≤ 5 %) |
| Grid found correctly | rows × columns right, per tray | ≥ 98 % of trays; the others flagged, never counted silently |
| Speed on the Pi | time for one tray (all cells) | Under about 1 second |

The hand counts on days 4, 7, 10 and 14 from the capture protocol are the reference.

---

## 7. Run it on the Raspberry Pi 5

Export both models to NCNN, the fastest format on the Pi's processor:

```powershell
yolo export model=runs/classify/train/weights/best.pt format=ncnn imgsz=128
yolo export model=runs/segment/train/weights/best.pt format=ncnn imgsz=640
```

Copy the exported folders to the Pi, install `ultralytics` there, and load them with `YOLO("best_ncnn_model")`.

---

## Licences to keep in mind

| Data or tool | Licence | What it means for us |
|---|---|---|
| Roboflow datasets | CC BY 4.0 | Free to use, also commercially; cite the authors in the report |
| Kaggle plugs | CC BY-NC-SA 4.0 | Non-commercial only. Leave it out (no `--include-noncommercial`) if the system is ever sold |
| Ultralytics YOLO | AGPL-3.0 | Fine for a club project. A sold or closed product needs their paid licence or another model (e.g. the PyTorch MobileNet option above) |
