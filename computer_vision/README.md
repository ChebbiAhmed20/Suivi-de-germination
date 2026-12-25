# The computer vision model

From a photo of a tray to a count: find the tray, find its cells, give each cell a score from 0 (empty) to 1 (sprouted). It works alone, and the [website](../prototype/README.md) uses it to count the photos of a round.

| Two trays side by side | Fisheye photo, straightened |
|---|---|
| ![](modele/v2/exemples/IMG_1725.jpg) | ![](modele/v2/exemples/T6_0630_020724.jpg) |

Green = sprouted, orange = not sure, red = empty.

## Try it

From the main folder:

```powershell
pip install -r requirements.txt
python computer_vision/modele/v2/count_auto.py photo.jpg
```

If it answers "not sure", mark the tray by hand: `python computer_vision/modele/v3/count_trays.py photo.jpg`. **The trained models come with git, nothing to download** ([links and graphics card](../INSTALL.md#a-website-and-counting)).

## The test page

To test the model alone, without the website or an order:

```powershell
python computer_vision/test_page/app.py
```

It opens <http://127.0.0.1:8021>. Choose a photo, or one of the four examples. `Ctrl+C` stops it.

- Every cell is outlined, for every tray of the photo. **Click a cell to see its score.**
- **Limites** shows what changes if the model must be more or less sure. It changes only this page.
- A tray in grey was seen, but its grid is not sure: it is not counted.
- Photos are counted in memory and never saved.

The examples come from the public datasets (CC BY 4.0): [Dataset Cabai](https://universe.roboflow.com/new-workspace-cf1ly/dataset-cabai), [plug finding](https://universe.roboflow.com/plug-finding/-sjumb/dataset/9), [plant-project-trays](https://universe.roboflow.com/miguel-espinosa/plant-project-trays). Some were used for training, so they show how the page works, **not how good the model is**.

## The folders

| Folder | Content | Start with |
|---|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | **How it works inside:** the chain, the files, what comes out, training, MLOps | |
| [`modele/`](modele/) | The model, version by version | [V2](modele/v2/README.md), [V3](modele/v3/README.md), [V1](modele/v1/README.md), [V0](modele/v0/README.md) |
| [`test_page/`](test_page/) | The test page and its example photos | [How to use it](#the-test-page) |
| [`donnees/`](donnees/) | Public datasets and checked labels. The images are not in git | [README](donnees/README.md) |
| [`scripts/`](scripts/) | Build the datasets and the figures | |
| [`collecte_photos/`](collecte_photos/) | How to photograph our trays (open the `index.html` files in a browser) | [Picture guide](collecte_photos/guide_simple/index.html) |
| [`documentation/`](documentation/) | How it works, the dataset, training, other models | [How the model works](documentation/01_model_pipeline.md) |

## What we did

| Version | What it does | Result on public test photos |
|---|---|---|
| **V0** | Corners clicked by hand, score from the green colour, no AI | Finds 21 % of the sprouted cells and 83 % of the empty ones |
| **V1** | Finds the rows and columns alone | 71 of 79 trays right, 8 "not found", 0 wrong |
| **V2** | Finds the tray alone, also with a fisheye lens | Normal lens: 77 of 79 right, 0 wrong. Fisheye: 36 of 44 right, 1 wrong |
| **V3** | Trained model that scores each cell | Finds **86 to 88 %** of the sprouted cells and **97 %** of the empty ones |

- **V1, V2 and V3 work together:** V2 finds the tray, using the grid of V1; V3 scores its cells.
- **Whole chain, without a click:** 540 of 581 cells right on 12 trays, against 535 with grids placed by hand ([pictures](modele/v2/comparison.md)).
- **Data:** 5 public datasets, about 16,900 checked cell images, split by tray so that no tray is in both training and test.
- Photos without a tray are used neither for training nor for testing.

The numbers for V0 and V3 come from 1,473 test cells of one public dataset, cut like a real grid.

## What's left

| Priority | To do |
|---|---|
| **1** | **Photos of our own trays.** There are none yet, and nothing proves that these results hold in our nursery. Training is stopped until then |
| **2** | Test the whole chain on them, then label some cells and train V3 again |
| 2 | Reach the goal: 95 % of the sprouted and of the empty cells found. Weak today on white shoots without green and on small cubes far apart |
| 3 | V4: count on live video |
| 3 | V5: run on the Raspberry Pi of the cart |
| Later | MLOps: train again from the corrections made on the website ([plan](ARCHITECTURE.md#mlops-later)) |

## Rebuild the data and train

Download the public datasets first: [links, folder names and steps](../INSTALL.md#c-datasets-only-to-train-again).

```powershell
python computer_vision/scripts/build_cell_dataset.py --include-noncommercial
python computer_vision/scripts/build_grid_crops.py
python computer_vision/modele/v3/train_v3.py
python computer_vision/modele/v3/evaluate_v3.py
```

In order: one image per cell, the same cells cut like a real grid, the training (a graphics card is strongly advised), the score of every run. To train V2 again: [V2 page](modele/v2/README.md#train-again). To test V1: `python computer_vision/modele/v1/evaluate_v1.py --split test`.

**Licence:** the models are made with Ultralytics (AGPL-3.0) and partly trained on images for non-commercial use only. This is fine for a club project, not for a product to sell.
