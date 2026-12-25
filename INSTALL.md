# Install the project on another PC

Everything to download, with its link, and where to put it. Three parts: **do only what you need.**

| Part | You want to | Download |
|---|---|---|
| [A](#a-website-and-counting) | Use the website and count photos | Programs only: **the trained models come with git** |
| [B](#b-chatbot) | Try the chatbot | 2.5 GB |
| [C](#c-datasets-only-to-train-again) | Train the vision models again | About 200 MB. **Not needed to use the project** |

At any moment, this says what is here and what is missing:

```powershell
python check_install.py
```

## A. Website and counting

### 1. Programs

| Program | Link | Note |
|---|---|---|
| Git | [git-scm.com/downloads](https://git-scm.com/downloads) | |
| Python 3.13 | [python.org/downloads](https://www.python.org/downloads/) | 3.12 is the oldest possible. Tick "Add python.exe to PATH" |
| Node.js 22 or newer | [nodejs.org/en/download](https://nodejs.org/en/download) | Builds the pages. Not used after |

### 2. The project

```powershell
git clone https://github.com/ChebbiAhmed20/Suivi-de-germination.git
cd Suivi-de-germination
python -m venv .venv
.venv\Scripts\Activate.ps1
```

- The last two lines keep our packages apart from your other projects. **Do the last one again in each new window.** If Windows refuses it, type `Set-ExecutionPolicy -Scope Process Bypass` first: it is valid for this window only.

### 3. Only with an NVIDIA graphics card

Do this **before** step 4. On Windows, the normal install takes a version of PyTorch that cannot use the card.

```powershell
pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
```

About 3 GB. Very recent or old card: choose the command on [pytorch.org](https://pytorch.org/get-started/locally/). Without a card, skip this step: counting works, slower.

### 4. Packages and pages

```powershell
pip install -r requirements.txt
npm --prefix prototype/interface ci
npm --prefix prototype/interface run build
```

### 5. Start

```powershell
python check_install.py
python prototype/server/server.py --simulated
```

Open <http://127.0.0.1:8000>. How to use it: [prototype](prototype/README.md). If something fails: [where to read the errors](prototype/README.md#when-something-goes-wrong).

**You already used an older version?** Its folder was `website/`, now `prototype/`, and its database does not open in this version. Keep the old file; the new one is created empty.

### The trained vision models

**Nothing to download: they arrive with `git clone`.** Direct links, if one is lost:

| Model | Its work | Put it in |
|---|---|---|
| [`v2_cells.pt`](https://github.com/ChebbiAhmed20/Suivi-de-germination/raw/main/computer_vision/modele/v2/weights/v2_cells.pt) (5 MB) | Finds the cells | `computer_vision/modele/v2/weights/` |
| [`v2_trays.pt`](https://github.com/ChebbiAhmed20/Suivi-de-germination/raw/main/computer_vision/modele/v2/weights/v2_trays.pt) (7 MB) | Draws the outline of the tray | `computer_vision/modele/v2/weights/` |
| [`v3_cells.pt`](https://github.com/ChebbiAhmed20/Suivi-de-germination/raw/main/computer_vision/modele/v3/weights/v3_cells.pt) (3 MB) | Says empty or sprouted | `computer_vision/modele/v3/weights/` |

Try them on a photo, without the website ([how](computer_vision/README.md#the-test-page)):

```powershell
python computer_vision/test_page/app.py
```

## B. Chatbot

Too large for git. It runs on your PC, without an account or internet.

| Download | Link | Which file |
|---|---|---|
| The model (2.5 GB) | [Qwen3-4B-GGUF on Hugging Face](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/main) | `Qwen3-4B-Q4_K_M.gguf` ([direct link](https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf)) |
| The program that runs it (about 30 MB) | [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) | In a release named `b` and a number, under "Assets": `llama-b…-bin-win-vulkan-x64.zip` for any graphics card, `llama-b…-bin-win-cpu-x64.zip` without one |

1. Unzip the program, for example in `C:\llama`, and put the model there too.
2. Say where they are:

```powershell
Copy-Item chatbot/local.example.json chatbot/local.json
notepad chatbot/local.json
```

Write the paths with `/`, not `\`. This file stays on your PC.

3. Open the test page. It has its own test files, the website is not needed ([how](chatbot/README.md#the-test-page)):

```powershell
python chatbot/test_page/app.py
```

The model needs about 3 GB of memory on the graphics card. What it does well and badly: [chatbot](chatbot/README.md).

## C. Datasets, only to train again

### 1. Download

Roboflow and Kaggle ask for a free account. **Take the version written here:** our corrections use the names of its photos.

| Dataset | Link | Images | Licence | Folder name, exactly |
|---|---|---|---|---|
| Broccoli seedlings, white tray | [Roboflow, version 1](https://universe.roboflow.com/eshu-broccoli/seedling-f9rmf/dataset/1) | 768 | CC BY 4.0 | `rf_broccoli_seedling_v1` |
| Chili in cubes, whole trays | [Roboflow, version 3](https://universe.roboflow.com/new-workspace-cf1ly/dataset-cabai/dataset/3) | 335 | CC BY 4.0 | `rf_cabai_v3` |
| Black plug trays | [Roboflow, version 9](https://universe.roboflow.com/plug-finding/-sjumb/dataset/9) | 155 | CC BY 4.0 | `rf_plug_tray_v9` |
| Basil trays, fisheye camera | [Roboflow, version 1](https://universe.roboflow.com/miguel-espinosa/plant-project-trays/dataset/1) | 841 | CC BY 4.0 | `rf_plant_trays_v1` |
| Basil, one plug per photo | [Kaggle](https://www.kaggle.com/datasets/jeroencrompvoets/germination-seedling-detection) | 450 | CC BY-NC-SA 4.0, **non-commercial** | `kaggle_logiqs_plugs` |

- **Roboflow:** "Download Dataset", format **YOLOv8**, "Download zip to computer".
- **Kaggle:** "Download", then "Download dataset as zip".

### 2. Put them in the right place

Unzip each one in `computer_vision/donnees/`, in a folder with the exact name above:

```text
computer_vision/donnees/
├── rf_broccoli_seedling_v1/     the 4 Roboflow folders look the same
│   ├── data.yaml
│   ├── train/   images/  labels/
│   ├── valid/   images/  labels/
│   └── test/    images/  labels/
├── rf_cabai_v3/
├── rf_plug_tray_v9/
├── rf_plant_trays_v1/
└── kaggle_logiqs_plugs/
    ├── Keria_1904/              the photos
    └── Keria1904xml/            the labels
```

**Usual mistake:** a folder inside a folder, such as `rf_cabai_v3/rf_cabai_v3/data.yaml`. `python check_install.py` finds it, and counts the images.

Our corrections (`tray_groups.csv`, `label_review.csv`) are already there, from git.

### 3. Starting models

To train V2, put these two in `computer_vision/modele/v2/weights/`: [`yolo26n.pt`](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt) (6 MB) and [`yolo26n-seg.pt`](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-seg.pt) (7 MB). For V3, [`yolo26n-cls.pt`](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-cls.pt) (6 MB) is downloaded alone at the first training.

### 4. Prepare and train

The commands, in order: [V3, the cells](computer_vision/README.md#rebuild-the-data-and-train), then [V2, the tray](computer_vision/modele/v2/README.md#train-again). A graphics card is strongly advised.

### Use a dataset in your own project

The four Roboflow sets are ordinary YOLO datasets, so they also work without our scripts. Example, with the outline of the trays:

```python
from ultralytics import YOLO

model = YOLO("yolo26n-seg.pt")
model.train(data="C:/full/path/rf_plant_trays_v1/data.yaml", epochs=40, imgsz=640)
```

- If it does not find the images, replace `../train/images` by `train/images` in `data.yaml`, the same for `valid` and `test`.
- The other three contain boxes: use `yolo26n.pt`.
- **Their labels have mistakes.** We checked 21,862 of them, and our scripts apply the corrections; a direct training does not.
- **Name the authors** if you publish something made with them. What each label means: [datasets](computer_vision/donnees/README.md).

## Never share

`prototype/server/data/` contains customers' names, phones and photos. It is not in git: do not send it with the project.
