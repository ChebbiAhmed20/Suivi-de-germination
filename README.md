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
| [`04_donnees/`](04_donnees/) | Public datasets, the per-cell dataset `cells/`, and the dataset review page | [Datasets README](04_donnees/README.md) |
| [`05_scripts/`](05_scripts/) | Python scripts: build the per-cell dataset, make the doc figures | — |
| [`06_modele/`](06_modele/) | The model, version by version. **V0** (click corners, typed grid, green score) is done | [V0](06_modele/v0/README.md), [V3](06_modele/v3/README.md) |

## Documentation

1. [How the model works: tray → grid → cell → score](02_documentation/01_model_pipeline.md)
2. [The dataset: sources, preparation, result](02_documentation/02_dataset_preparation.md)
3. [How to use the dataset: training, thresholds, evaluation](02_documentation/03_using_the_dataset.md)
4. [Work plan: model versions V0–V5 and the website, in parallel](02_documentation/04_plan_versions_and_ui.md)
5. [Project review: every step rated, and what next (23/12/2026)](02_documentation/05_project_review.md)
6. [Vision models that could help (NVIDIA C-RADIOv4, YOLO26, SAM 3...) (24/12/2026)](02_documentation/06_vision_models.md)

## Common commands

Run from this folder (needs Python, Pillow and numpy: `pip install pillow numpy`):

```powershell
python 05_scripts/build_cell_dataset.py --include-noncommercial
python 05_scripts/build_grid_crops.py
python 05_scripts/make_doc_figures.py
python 06_modele/v0/tray_v0.py photo.jpg --rows 11 --cols 20
```

The first rebuilds `04_donnees/cells/` from the public datasets (about 30 to 80 s). The second rebuilds the figures in `02_documentation/img/`. The third runs model V0 on a photo: click the 4 tray corners, get the grid and a score per cell.

## Status (23/12/2026)

- Done: specification v1.1, photo protocol and picture guide, 5 public datasets downloaded, per-cell dataset (~18,000 checked images, split by tray), documentation.
- Model V0 built and tested on public trays (green score: almost perfect when leaves are visible, but finds only 48 % of the sprouted Cabai cells).
- Model V3 (trained cell classifier) trained twice on public photos: on cells cut like a real grid it finds 84 to 89 % of the sprouted and 91 to 92 % of the empty Cabai cells (V0: 27 % and 83 %). Still weak on white shoots without green and on small cubes far apart ([10 photos step by step](06_modele/v3/step_by_step.md)), not tested on our trays yet.
- Next: test V0 on our own trays; build V1 (automatic grid); agree the result format and API with the website team.
