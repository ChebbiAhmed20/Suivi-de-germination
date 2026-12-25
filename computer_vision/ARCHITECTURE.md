# Architecture of the computer vision model

How a photo becomes a count, which file does what, and what comes out. What it is for, results and how to use it: [README](README.md). The method with pictures: [how the model works](documentation/01_model_pipeline.md).

## The chain

```mermaid
flowchart LR
  P["Photo"] --> C["Model 1: finds<br/>every cell"]
  P --> T["Model 2: draws<br/>the tray outline"]
  C --> G["Lens measured,<br/>regular grid fitted"]
  T --> G
  G --> Q{"Is the grid sure?"}
  Q -->|no| R["Not counted,<br/>with the reason"]
  Q -->|yes| S["One image per cell,<br/>with half a cell around"]
  S --> K["Model 3: score<br/>from 0 to 1"]
  K --> J["Empty, unsure<br/>or sprouted"]
```

| Step | File | Model |
|---|---|---|
| Find the cells and the outline | [`modele/v2/tray_v2.py`](modele/v2/tray_v2.py) | `v2_cells.pt` (YOLO26n, detection), `v2_trays.pt` (YOLO26n, segmentation) |
| Straighten a fisheye photo | [`modele/v1/lens.py`](modele/v1/lens.py) | none, geometry |
| Fit the rows and columns | [`modele/v1/lattice.py`](modele/v1/lattice.py) | none, geometry |
| Score each cell | [`modele/v3/tray_v3.py`](modele/v3/tray_v3.py) | `v3_cells.pt` (YOLO26n, classification) |
| **Everything, one command** | [`modele/v2/count_auto.py`](modele/v2/count_auto.py) | the three |

The versions build on each other, so V2 uses files of V0, V1 and V3: **do not move or delete a version.**

**Limits of the score:** under 0.30 the cell is empty, above 0.70 it is sprouted, between the two a person decides. To set again with our own photos.

## What comes out

One JSON per tray ([real example](../prototype/server/example_result.json)):

| Field | Content |
|---|---|
| `tray_corners`, `lens` | Where the tray is in the photo, and the lens correction |
| `grid` | Rows, columns, and whether it was found alone |
| `count`, `empty_cells`, `unsure_cells`, `cut_cells`, `visible_cells` | The totals |
| `emergence_rate` | Sprouted / visible cells |
| `thresholds` | The two limits used |
| `cells` | For each cell: row, column, score, state |

A cell cut by the edge of the photo by more than 20 % is marked "cut" and never counted.

## How the website uses it

Only [`prototype/server/vision.py`](../prototype/server/vision.py) calls the model. It also reads the QR code. Then:

- it keeps **the largest tray** of the photo, and warns if there are several;
- it gives the version of the model, stored with every result in the [database](../prototype/ARCHITECTURE.md#the-database);
- the original photo is kept, so it can be counted again later.

The model has no database of its own: its training data is in files, listed in [`donnees/`](donnees/README.md).

## How the model is trained

```mermaid
flowchart LR
  D["5 public datasets"] --> L["Labels checked by eye,<br/>split by tray"] --> C["cells/<br/>one image per cell"] --> G["cells_grid/<br/>cut like a real grid"] --> V3["V3"]
  D --> O["Tray outlines<br/>and grids"] --> V2["V2, two models"]
```

The commands are in the [README](README.md#rebuild-the-data-and-train) and the [V2 page](modele/v2/README.md#train-again).

## Endpoints

The model has none in the website: it is called inside the server. The [test page](README.md#the-test-page) has its own, on port 8021, for this PC only:

| State | Endpoint | What it does |
|---|---|---|
| 🟢 | `POST /count` | A photo. Gives every tray, with the place and score of each cell |
| 🟢 | `GET /examples` | The names of the example photos |

Ideas for later:

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `GET /training/cells` | Cells checked by a person, to train the next model |
| ⚪ | `GET /models` | Versions of the model and their scores |

## MLOps, later

The loop, once there are real photos:

```mermaid
flowchart LR
  A["Photos and videos<br/>+ results"] --> B["Choose the useful ones<br/>unsure, corrected, refused"]
  B --> C["A person checks<br/>the cells"] --> D["Dataset<br/>numbered version"] --> E["Train"] --> F{"Better on the<br/>fixed test trays?"}
  F -->|yes| G["New model in use"] --> A
  F -->|no| H["Keep the old one"]
```

**Three rules that make it work:**

1. **Only cells checked by a person are used to train.** A model trained on its own answers repeats and strengthens its mistakes. More data alone does not give a better model.
2. **Some whole orders are kept for the test and never trained on.** The same tray on two days must not be on both sides.
3. **A new model is used only if it beats the old one on this test**, and the old one is kept to go back.

**Already ready in the format:** the version of the model on every result, several results per photo, the corrections of people (`cell_labels`), the address, size and fingerprint of every photo and video (`media`), and a "use for training" mark. **To add when we start:** the dataset versions and the scores of each model.

**Storage.** `media.storage` says where a file is: `local` today, the name of a cloud storage later. Moving files changes the address, nothing else. To keep it small and free:

- keep one good photo per tray and pass: enough to count again;
- keep videos only for problems and for a few chosen rounds: they fill the space first;
- a cloud storage has a free part, then a price. An external disk is free after buying it;
- avoid people in the pictures; delete the videos where they appear.
