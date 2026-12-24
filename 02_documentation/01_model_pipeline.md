# 1. How the model works: from tray to grid to cell to decision

This document explains how the germination counting system turns one video frame of a whole tray into a count of sprouted cells.

> **About the pictures.** Every picture below is a real image from the public datasets we collected (see [02_dataset_preparation.md](02_dataset_preparation.md)). The coloured results show **the dataset's own hand labels**, to illustrate what the model will produce. They are not model predictions. For real results of the trained classifier, see [V3 step by step](../06_modele/v3/step_by_step.md).
>
> **What exists today (24/12/2026):** steps 1 to 5 work on public photos without a click ([V2](../06_modele/v2/README.md)). Step 6 is not built. Two things differ from the plan below: V2 uses a second model that finds every cell, and fits the grid through the cells.

---

## The pipeline at a glance

```mermaid
flowchart LR
    A[Video frame<br/>whole tray] --> B[1. Find the tray<br/>YOLO segmentation]
    B --> C[2. Straighten it<br/>perspective correction]
    C --> D[3. Count rows and columns<br/>automatically, cut the grid]
    D --> E[4. Cut one image<br/>per cell]
    E --> F[5. Score each cell 0 to 1<br/>then thresholds:<br/>empty / sprouted / unsure]
    F --> G[6. Count + compare<br/>with yesterday]
    G --> H[Alert if an order<br/>is behind]
```

| Step | What it does | Model or rule |
|---|---|---|
| 1 | Finds where the tray is in the frame | Small YOLO **segmentation** model (tray outline) |
| 2 | Turns the tilted tray into a flat rectangle | Geometry: 4 corners → perspective transform |
| 3 | Finds how many rows and columns the tray has, then draws them | Automatic: measures the regular spacing of the cells |
| 4 | Cuts a small square image for each cell | Simple crop |
| 5 | Gives each cell a sprouting score from 0 to 1, then two thresholds turn it into empty / sprouted / unsure | Small **image classifier** (2 classes) + thresholds |
| 6 | Counts, stores by cell position, applies "once sprouted, stays sprouted" | Rules + database |

---

## Step 0: the video frame

The camera (phone now, cart camera later) films the tray from above. The whole tray is in the frame.

![Video frame of a whole tray](img/pipe_1_frame.jpg)

*Chili seedlings in rockwool cubes, black tray (Dataset Cabai, Roboflow, CC BY 4.0).*

**We do not need to process every frame.** A tray stays in view for about 6 seconds while the cart passes. The system runs the fast tray finder on the video, then keeps **the sharpest frame where the whole tray is visible**. Only that frame goes through steps 2 to 5.

---

## Step 1: find the tray

A small YOLO segmentation model draws the outline of the tray. It is trained on the **plant-project-trays** dataset, where each image has one tray outline.

![Tray outline in a real frame](img/tray_outline.jpg)

*Real tray outline from the plant-project-trays labels (basil, fixed camera, CC BY 4.0). The 4 red dots are the corners the system takes from the outline.*

We removed the printed corner markers from the photo guide, so the tray has to be found from its own edges. That is why this model is needed.

---

## Step 2: straighten the tray

From the 4 corners, a perspective transform turns the tray into a flat rectangle, as if seen exactly from above. After this, every row is horizontal and every column vertical.

![The same tray after straightening](img/tray_straight.jpg)

*The same photo after the perspective transform. The cells now line up.*

---

## Step 3: find the grid automatically

Tray sizes vary from one order to the next, so the system does not rely on a fixed layout. On the straightened tray, the cells repeat at a **regular spacing** in both directions. The system measures that spacing (along each row and each column of the image) and deduces the number of rows and columns. It then divides the tray into that many equal cells. Each cell gets an address: **row 3, column 7**.

A safety check follows: the spacing must be regular and the result plausible. If not (very leafy tray, blurred frame), the frame is **flagged** for a person instead of being counted wrong.

| Tray found | Grid drawn |
|---|---|
| ![Tray found](img/pipe_2_tray.jpg) | ![Grid](img/pipe_3_grid.jpg) |

*In this example the grid is fitted from the dataset's cell boxes: 10 rows × 8 columns. On a new photo it comes from [V2](../06_modele/v2/README.md) or [V1](../06_modele/v1/README.md).*

The cell address is what makes day-to-day tracking possible: row 3, column 7 today is the same cell as row 3, column 7 yesterday.

---

## Step 4: cut one image per cell

Each cell is cut out of the **full-resolution frame** with a border of half a cell on every side (so a leaf or root leaning in from or out to a neighbour is visible, and is counted for the cell it grows from), and resized to a square (128 × 128 pixels by default).

![Cells cut out of the tray](img/pipe_4_cells.jpg)

*12 real cells from the tray above, with their labels.*

This is the main reason we work cell by cell. A YOLO detector shrinks the whole frame to 640 pixels, which leaves about 30 pixels per cell on a 200-cell tray: a first sprout becomes 2 or 3 pixels. Cutting from the full frame keeps about 96 pixels per cell at 1080p.

Look at the top row: some "empty" cells show a leaf from the **next** cell leaning in. The classifier must learn to judge the **centre** of the cell, not its edges. Our own labelled photos will teach it that.

---

**Cells cut by the photo edge.** If the tray is not fully in the picture, some cells are only partly visible. A cell with more than 20 % of its area outside the photo is marked **"cut"**: it is never scored or counted, the sprouting rate is computed on visible cells only, and the tray result is flagged "tray incomplete". Complete cells alone set the grid; cut lines are added outwards with the same spacing. The limit was 3 % until 24/12/2026 ([why 20 %](../06_modele/v3/step_by_step.md#how-cut-lines-are-handled)). With video, the best frame is the one where the whole tray is visible, so this should be rare.

## Step 5: score each cell, then apply thresholds

A small image classifier, trained on only two classes (**empty** and **sprouted**), looks at each cell image and gives a **sprouting score p between 0 and 1**. It does not need to know the crop: it only judges whether something has come up.

Two thresholds then turn the score into a state:

```
p = 0.00 ─────── 0.30 ─────── 0.70 ─────── 1.00
       empty         unsure        sprouted
```

| State | Score | What happens |
|---|---|---|
| **empty** | p < 0.30 | Counted as not sprouted |
| **unsure** | 0.30 to 0.70 | Sent to a person to check |
| **sprouted** | p > 0.70 | Counted as sprouted |

The values 0.30 and 0.70 are starting points. They will be set on our own labelled photos, and can be changed later **without retraining** the model. The sum of all scores also gives an "expected count" for the tray, useful when some cells are doubtful.

All the cells of a tray (about 220 on a 11 × 20 tray) are sent to the classifier together (one batch). On a Raspberry Pi 5, a model of this size should handle one tray in under a second; this is not measured yet.

![Result for the whole tray](img/pipe_5_result.jpg)

*Green = sprouted, red = empty (dataset labels, not predictions). Cells with no colour were not labelled in the dataset.*

---

## Step 6: count, compare, alert

For each tray and each day, the system stores one result per cell address. Then:

1. **Count**: sprouted cells ÷ sown cells = germination rate of the tray.
2. **Temporal rule**: a cell that was sprouted yesterday stays sprouted today. If its score drops sharply (for example 0.95 yesterday, 0.10 today), it is marked for checking instead of lowering the count. This removes many single-day errors.
3. **Compare with the expected curve** for that crop and day. If an order is clearly below what is normal for its age, the dashboard raises an alert so the nursery can react early (re-sow, check watering or temperature).

---

## Why this design and not one big detector

| | One detector on the whole frame | Tray → grid → classify (our choice) |
|---|---|---|
| Small first sprouts | Lost when the frame is shrunk to 640 px | Kept: each cell is cut at full resolution |
| Empty cells | Hard: a detector finds objects, not "nothing" | Easy: a low score |
| Day-to-day tracking | Needs an extra step to match boxes to cells | Built in: every result has a cell address |
| Training data | Whole trays with a box on every seedling | Cell images, easy to label in bulk |

We will still train a whole-frame detector as a comparison, and keep whichever counts better on **our own** white-tray photos.

---

## The models we need

| Model | Input | Output | Trained on |
|---|---|---|---|
| Tray finder | Whole frame | Tray outline (polygon) | plant-project-trays, then our photos |
| Cell scorer | 128 × 128 image: cell in the centre + half-cell border | sprouting score 0–1 (then thresholds) | `04_donnees/cells` (public), then our photos |

Both will be exported to the NCNN format to run on the Raspberry Pi 5 without a graphics card.
