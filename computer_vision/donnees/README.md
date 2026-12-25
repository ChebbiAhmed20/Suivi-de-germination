# Datasets

**To download them on a new PC: [links, version to take, folder names](../../INSTALL.md#c-datasets-only-to-train-again).** They are only needed to train again. This page explains what they contain.

| In this folder | Content | In git? |
|---|---|---|
| `tray_groups.csv`, `label_review.csv` | Our corrections of the public data | Yes |
| `tray_grids.csv` | True corners and rows × columns of 638 trays, made by `computer_vision/scripts/build_tray_grids.py` | Yes |
| `revue_des_jeux_de_donnees/` | Review page of the public datasets (open `index.html`) | Yes |
| `rf_*`, `kaggle_logiqs_plugs/` | The public datasets, to download from the links below | No |
| `cells/` | One image per cell, made by `computer_vision/scripts/build_cell_dataset.py` | No |
| `cells_grid/` | The same cells cut like a real grid, made by `computer_vision/scripts/build_grid_crops.py` | No |
| `v2_cells/`, `v2_trays/` | Training pictures of V2, made by `computer_vision/modele/v2/build_v2_data.py` | No |
| `own_white_foam/`, `photos_brutes/` | Our own photos (not there yet) | No |

## Public datasets collected (22/12/2026)

All Roboflow sets are in YOLOv8 format (`images/` + `labels/` per split, `data.yaml`).

| Folder | Source | Images | Labels | Use |
|---|---|---|---|---|
| `rf_broccoli_seedling_v1` | [eshu-broccoli/seedling](https://universe.roboflow.com/eshu-broccoli/seedling-f9rmf) · CC BY 4.0 | 768 close-ups, 512×512, no augmentation | boxes: seedling 2202, noseedling 149, twoseedling 89, weak 34, askew 14, processed 2 | **White tray**, top-down. Cell classifier (empty / sprouted). Older seedlings, few empty cells |
| `rf_cabai_v3` | [new-workspace-cf1ly/dataset-cabai](https://universe.roboflow.com/new-workspace-cf1ly/dataset-cabai) · CC BY 4.0 | 335 whole trays, 416×416, no augmentation | boxes: Tidak Berkecambah (not germinated) 6456, Daun_Kotiledon (cotyledon) 3916, Berkecambah (germinated) 3583 | Chili in rockwool cubes, black tray, top-down. **Early stages incl. not-germinated**: best for stage labels |
| `rf_plug_tray_v9` | [plug-finding](https://universe.roboflow.com/plug-finding/-sjumb/dataset/9) · CC BY 4.0 | 155 (67 originals + augmented copies) | boxes: seedling 14315, plug 9 | Black plug trays, phone photos. Seedling detector |
| `rf_plant_trays_v1` | [miguel-espinosa/plant-project-trays](https://universe.roboflow.com/miguel-espinosa/plant-project-trays) · CC BY 4.0 | 841 (≈280 originals ×3 augmented), 960×540 | polygons: tray (1 per image) | Basil time-lapse. **Tray outline finder** (no corner markers) |
| `kaggle_logiqs_plugs` | [Kaggle: Germination Seedling Detection](https://www.kaggle.com/datasets/jeroencrompvoets/germination-seedling-detection) · **CC BY-NC-SA 4.0** | 450 single-plug crops, 251×251 | Pascal VOC XML: Basil 3295, Nothing 10 | One plug with many seedlings, white perlite. Optional, cell-crop pre-training. Non-commercial only |

## Common label mapping

| Our class | broccoli | cabai | plug_tray |
|---|---|---|---|
| empty | noseedling | Tidak Berkecambah | — ("plug" boxes are whole trays, skipped) |
| sprouted | seedling, twoseedling, weak, askew | Berkecambah, Daun_Kotiledon | seedling |

## Our corrections (24/12/2026)

- `tray_groups.csv`: which photos show the same tray, and the split of each tray. `no_tray` = 28 photos of loose cubes without a tray, left out of all training and tests.
- `label_review.csv`: 21,862 labels checked by eye (empty / sprouted / unsure / skip = left out).

`computer_vision/scripts/build_cell_dataset.py` applies both. `computer_vision/scripts/build_grid_crops.py` then cuts the same cells again like a real grid does, into `cells_grid/`. Details in [doc 02](../documentation/02_dataset_preparation.md), section 4.

## Still missing
- INRAE RGB-D (doi:10.57745/AMFJTK): repository under maintenance on 22/12.
- Our own white-foam tray photos (see `../collecte_photos/guide_simple`).
