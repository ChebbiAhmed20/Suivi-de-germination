# Suivi de germination — Club ISC

Automatic counting of sprouted seedlings in nursery trays with computer vision: find the tray, cut it into cells, give each cell a sprouting score from 0 to 1.

![The germination monitoring cart in the nursery](02_documentation/img/cart_overview.webp)

*Concept of the cart: a camera above the benches films the trays, a Raspberry Pi 5 runs the model and the server, an ESP32 reads the wheel encoders and sensors, all powered by an on-board battery.*

## Purpose

In a nursery, staff check germination by walking the benches and counting seedlings by eye: slow, tiring, and late to spot a problem. This project builds a **cart that rolls along the benches and counts automatically**:

1. **See** — a camera on the cart films each tray from above as the cart moves.
2. **Count** — the model finds the tray, splits it into cells, and gives each cell a sprouting score (empty / unsure / sprouted), whatever the crop or tray size.
3. **Follow** — results are saved per order and day, shown on a website (PC and phone), and an alert is sent when an order germinates late.

The goal is to know, every day and for every order, **how many cells have sprouted**, and to spot late orders early enough to re-sow.

**Current phase:** the vision model, tested first on a PC with live video from a phone; the server and the website work on simulated data (see the [work plan](02_documentation/04_plan_versions_and_ui.md)).

## Project map

| Folder | Content | Start with |
|---|---|---|
| [`01_cahier_des_charges/`](01_cahier_des_charges/) | Project specification (French). `.md` = current version 1.1; `.pdf` = original version 1.0 | [Cahier des charges v1.1](01_cahier_des_charges/Cahier_des_charges_Suivi_Germination_v1.1.md) |
| [`02_documentation/`](02_documentation/) | Technical docs (English) with figures | [01 How the model works](02_documentation/01_model_pipeline.md) |
| [`03_collecte_photos/`](03_collecte_photos/) | How to take the photos and videos: full protocol + simple picture guide for the operator (open the `index.html` files in a browser) | [Picture guide](03_collecte_photos/guide_simple/index.html) |
| [`04_donnees/`](04_donnees/) | Public datasets, the label review, the per-cell datasets `cells/` and `cells_grid/` (built on your PC), and the dataset review page | [Datasets README](04_donnees/README.md) |
| [`05_scripts/`](05_scripts/) | Python scripts: build the per-cell dataset, cut the cells like a real grid, build the true grids of the public trays, make the doc figures | — |
| [`06_modele/`](06_modele/) | The model, version by version: **V0** (clicked corners, green score), **V1** (automatic grid), **V2** (automatic tray, whole chain without a click), **V3** (trained cell classifier) | [V2](06_modele/v2/README.md), [V3](06_modele/v3/README.md), [V1](06_modele/v1/README.md), [V0](06_modele/v0/README.md) |
| [`07_application/`](07_application/) | Architecture of the whole system, database format, server, **website** and simulated data | [Architecture](07_application/README.md) |

## Documentation

1. [How the model works: tray → grid → cell → score](02_documentation/01_model_pipeline.md)
2. [The dataset: sources, preparation, result](02_documentation/02_dataset_preparation.md)
3. [How to use the dataset: training, thresholds, evaluation](02_documentation/03_using_the_dataset.md)
4. [Work plan: model versions V0–V5 and the website, in parallel](02_documentation/04_plan_versions_and_ui.md)
5. [Project review: every step rated, and what next (23/12/2026)](02_documentation/05_project_review.md)
6. [Vision models that could help (NVIDIA C-RADIOv4, YOLO26, SAM 3...) (24/12/2026)](02_documentation/06_vision_models.md)

## Common commands

Run from this folder.

**Count a tray**

```powershell
pip install pillow numpy ultralytics                              # V0 needs only pillow and numpy
python 06_modele/v2/count_auto.py photo.jpg                       # automatic: finds the trays and counts, no click
python 06_modele/v3/count_trays.py photo.jpg                      # by hand: click the corners, V1 proposes the grid
python 06_modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20      # V0: green score, no AI
```

The last two open a window where you click the 4 corners of the tray. Use them when the automatic tool says "not sure". The trained models come with the repository.

**Open the website with invented orders** (see the [application page](07_application/README.md#try-it) for the first installation)

```powershell
python 07_application/server.py --simulated                       # then open http://127.0.0.1:8000
```

**Rebuild the data and train V3** (download the public datasets first, see the [datasets README](04_donnees/README.md))

```powershell
python 05_scripts/build_cell_dataset.py --include-noncommercial   # 1. cells/: one image per cell
python 05_scripts/build_grid_crops.py                             # 2. cells_grid/: the same cells, cut like a real grid
python 06_modele/v3/train_v3.py                                   # 3. train (a graphics card is strongly advised)
python 06_modele/v3/evaluate_v3.py                                # 4. score every run and V0 on the test cells
```

To train V2 again: see the [V2 page](06_modele/v2/README.md#train-again). To test V1: `python 06_modele/v1/evaluate_v1.py --split test`.

**Figures of the documentation:** `python 05_scripts/make_doc_figures.py`

**Not in git** (too large, or made again by the scripts): the datasets, the cut cells, the training runs and the `resultats/` folders. The trained V2 and V3 models are in git.

## Status (24/12/2026)

| Part | State |
|---|---|
| Specification, photo protocol, picture guide | Done |
| Public data | 5 datasets, about 16,900 checked cell images, split by tray |
| **V0** geometry + green score | Built, tested on public trays |
| **V1** automatic grid | Built. Without fisheye photos: 71 of 79 test trays right, 8 "not found", 0 wrong (corners exact) |
| **V2** automatic tray | Built. Normal lens: 77 of 79 test trays right, 2 refused, 0 wrong. Fisheye: 36 of 44 right, 7 refused, 1 wrong |
| **V3** trained cell classifier | Trained three times on public photos; goal (95 % of empty and of sprouted cells) not reached yet |
| **V4, V5** live video, Raspberry Pi | Not started |
| **Data format** and simulated data | Done: [architecture](07_application/README.md) |
| **Server** | Works: orders, QR codes, photo to count, sensors, live video |
| **Website** (React) | First version works on simulated data: supervisor's pages, PDF report, phone page for the round |
| AI advice (local, with documents) and MLOps | Planned |
| **Photos of our own trays** | **None yet: this is what blocks the most** |

**The whole chain, with pictures:** [automatic counting against grids placed by hand](06_modele/v2/comparison.md) on 12 trays: 540 of 581 cells right, against 535.

**V3 in numbers.** On 1,473 Cabai test cells cut like a real grid, it finds 86 to 88 % of the sprouted and 97 % of the empty cells (V0: 21 % and 83 %). The version before got 341 of 404 cells right on 10 different public photos ([step by step](06_modele/v3/step_by_step.md), [before / after the second training](06_modele/v3/before_after.md)). Still weak on white shoots without green and on small cubes far apart.

**Next:** take photos of our own trays and test the whole chain on them; try the website with a real phone and a printed QR code.
