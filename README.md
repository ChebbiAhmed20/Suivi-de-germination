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

**Current phase:** the vision model, tested first on a PC with live video from a phone; the website is built in parallel with simulated data (see the [work plan](02_documentation/04_plan_versions_and_ui.md)).

## Project map

| Folder | Content | Start with |
|---|---|---|
| [`01_cahier_des_charges/`](01_cahier_des_charges/) | Project specification (French). `.md` = current version 1.1; `.pdf` = original version 1.0 | [Cahier des charges v1.1](01_cahier_des_charges/Cahier_des_charges_Suivi_Germination_v1.1.md) |
| [`02_documentation/`](02_documentation/) | Technical docs (English) with figures | [01 How the model works](02_documentation/01_model_pipeline.md) |
| [`03_collecte_photos/`](03_collecte_photos/) | How to take the photos and videos: full protocol + simple picture guide for the operator (open the `index.html` files in a browser) | [Picture guide](03_collecte_photos/guide_simple/index.html) |
| [`04_donnees/`](04_donnees/) | Public datasets, the label review, the per-cell datasets `cells/` and `cells_grid/` (built on your PC), and the dataset review page | [Datasets README](04_donnees/README.md) |
| [`05_scripts/`](05_scripts/) | Python scripts: build the per-cell dataset, cut the cells like a real grid, make the doc figures | — |
| [`06_modele/`](06_modele/) | The model, version by version: **V0** (clicked corners, typed grid, green score) and **V3** (trained cell classifier, counts several trays per photo) | [V3](06_modele/v3/README.md), [V0](06_modele/v0/README.md) |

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
python 06_modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20      # V0: green score, no AI
python 06_modele/v3/count_trays.py photo.jpg                      # V3: trained model, one or several trays
```

Both open a window where you click the 4 corners of the tray. V3 needs the trained model `06_modele/v3/weights/v3_cells.pt`, which is not in git: copy it from a teammate or train it again (below).

**Rebuild the data and train V3** (download the public datasets first, see the [datasets README](04_donnees/README.md))

```powershell
python 05_scripts/build_cell_dataset.py --include-noncommercial   # 1. cells/: one image per cell
python 05_scripts/build_grid_crops.py                             # 2. cells_grid/: the same cells, cut like a real grid
python 06_modele/v3/train_v3.py                                   # 3. train (a graphics card is strongly advised)
python 06_modele/v3/evaluate_v3.py                                # 4. score every run and V0 on the test cells
```

**Figures of the documentation:** `python 05_scripts/make_doc_figures.py`

**Not in git** (too large, or made again by the scripts): the datasets, the cut cells, the trained models (`*.pt`) and the `resultats/` folders.

## Status (24/12/2026)

| Part | State |
|---|---|
| Specification, photo protocol, picture guide | Done |
| Public data | 5 datasets, about 18,000 checked cell images, split by tray |
| **V0** geometry + green score | Built, tested on public trays |
| **V1** automatic grid | Not started: rows × columns are typed |
| **V2** automatic tray | Not started: corners are clicked |
| **V3** trained cell classifier | Trained twice on public photos; goal (95 % of empty and of sprouted cells) not reached yet |
| **V4, V5** live video, Raspberry Pi | Not started |
| Website | Not started: waits for the result format and API |
| **Photos of our own trays** | **None yet: this is what blocks the most** |

**V3 in numbers.** On 1,501 Cabai test cells cut like a real grid, it finds 84 to 89 % of the sprouted and 91 to 92 % of the empty cells (V0: 27 % and 83 %). On 10 different public photos it gets 341 of 404 cells right ([step by step](06_modele/v3/step_by_step.md), [before / after the second training](06_modele/v3/before_after.md)). Still weak on white shoots without green and on small cubes far apart.

**Next:** take photos of our own trays and test V0 and V3 on them; build V1; agree the result format and API with the website team.
