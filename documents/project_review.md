# Project review — 23 December 2026

A frank look at everything done since the start: what each step produced, a rating, its weak points, and what comes next.

> **Since this review (24/12/2026).** The text and ratings below are the state of 23/12 and are kept as they were. What changed:
> - labels checked by eye and dataset split by tray (row 7 below);
> - first classifier trained, three times: [V3](../computer_vision/modele/v3/README.md) (row 6);
> - automatic grid ([V1](../computer_vision/modele/v1/README.md)) and automatic tray ([V2](../computer_vision/modele/v2/README.md)) built, on public photos (row 8);
> - photo protocol corrected: no more corner markers, roots count as sprouted, resolution and checkerboard added (row 2).
>
> **Still first in the list: photos of our own trays (row 1).**

**Rating scale:** 9–10 = done and proven · 7–8 = solid, small gaps · 5–6 = useful but incomplete or unproven · 3–4 = little result · 1–2 = no result.

## Overall verdict

| | |
|---|---|
| **Preparation** (spec, design, plan, docs, tooling) | **Strong** — the project knows what it builds, in what order, and how success is measured |
| **Data** | **Weak** — 32,000 public cell images, but **no photo of our own trays yet**, and the public data looks nothing like them |
| **Model** | **Started** — V0 proves the geometry; no trained AI yet |
| **Website track** | **Not started** — its blocker (the result/API contract) is not written |
| **Overall** | **About 25 % of the way to a working first system.** The planning is ahead; data collection is now the critical path |

Rough split of the effort so far: ~60 % documents and planning, ~25 % data preparation, ~15 % code that runs the model.

---

## Step by step

### 1. Specification (cahier des charges) — 8/10

| | |
|---|---|
| **What it did** | Converted the PDF to Markdown, then brought it to v1.1: every decision recorded (score 0–1 with thresholds, automatic grid, crop-independent, root counts as sprouted, angled camera with one-time calibration, cell tolerance, cut cells, website instead of app, tray separation postponed), measurable targets, risks, open points, progress section |
| **Strong points** | One reference document for the team; decisions and open questions clearly separated; targets are measurable (recall ≥ 0.95, unsure ≤ 5 %, grid right on ≥ 98 % of trays) |
| **Weak points** | Long (≈ 700 lines) and changes often; some targets are guesses until we have our own photos; the result format (section 8.1) is a draft, not an agreed contract |

### 2. Hardware architecture — 6/10

| | |
|---|---|
| **What it did** | Raspberry Pi 5 as AI + server, ESP32 for control (wheel-encoder idea), 4G router (no Wi-Fi), Pi on the cart recommended, phone + PC for phase 1 |
| **Strong points** | Coherent and cheap; phase 1 needs no hardware at all |
| **Weak points** | **Nothing measured**: no latency test, no speed test of a model on a Pi, 4G coverage in the greenhouse unknown. Pi placement and sensors still open |

### 3. Dataset search and review page — 7/10

| | |
|---|---|
| **What it did** | Searched Roboflow, Kaggle and research papers; built a review page where the team rated 8 sources; picked 5 to download |
| **Strong points** | Structured, team decision; licences checked (Kaggle = non-commercial) |
| **Weak points** | **No public dataset shows our tray** (white polystyrene, round cells). Requests to INRAE and Plant Methods gave nothing (site in maintenance / data on request only) |

### 4. Photo protocol and picture guide — 6/10

| | |
|---|---|
| **What it did** | A detailed protocol (equipment, framing, video, naming, manual counts) and a simple picture guide for a non-expert operator |
| **Strong points** | Clear; naming and folder rules ready for when photos arrive |
| **Weak points** | **Out of date**: the detailed protocol still asks for **4 ArUco markers** (dropped since); neither guide mentions the **camera on its arm at an angle**, the **checkerboard calibration**, or the **resolution needed to see roots** (≥ 100 px per cell). And it has not been used yet: **0 photos taken** |

### 5. Public datasets downloaded — 6/10

| | |
|---|---|
| **What it did** | 5 datasets unpacked and documented: broccoli (white tray), Cabai (rockwool, roots labelled), plug tray, plant-project-trays (tray outlines), Kaggle plugs |
| **Strong points** | Enough to pre-train a classifier and a tray finder; Cabai has "root only" labels, which matches our definition of sprouted |
| **Weak points** | Unbalanced (4.5 sprouted for 1 empty); 14,300 plug-tray crops come from only 67 real photos; empty cells come almost only from Cabai rockwool; small images (416–640 px) where roots are 1–2 px. **Risk not yet checked:** the same tray photographed on several days may sit in both train and test, which would make test scores look better than they are |

### 6. Per-cell dataset script — 8/10

| | |
|---|---|
| **What it did** | One command turns all sources into ~32,000 cell images: 2 classes, split by source photo, manifest of where each crop comes from, "unsure" cells kept apart for threshold setting, each crop = cell in the centre + half a cell of border (128 × 128) |
| **Strong points** | Reproducible in 45 s; traceable; ready for our own photos (one entry to enable); bugs found and fixed (plug label = whole tray) |
| **Weak points** | Not yet used to train anything, so its real value is unproven |

### 7. Pipeline design and documentation (docs 01–03) — 8/10

| | |
|---|---|
| **What it did** | Tray → straighten → grid → cell with border → score 0–1 → thresholds; illustrated with real dataset images; how the data was built; how to train, set thresholds, evaluate and export |
| **Strong points** | A newcomer can understand the method in 15 minutes; the design handles varying tray sizes, any crop, leaning leaves, cut cells |
| **Weak points** | Describes several parts that do not exist yet (automatic grid, tray model, classifier) |

### 8. Work plan V0–V5 + website in parallel (doc 04) — 7/10

| | |
|---|---|
| **What it did** | Six model versions, each adding one piece, each with a "done when"; a parallel website track (React, fake API, simulated data); how the two tracks meet |
| **Strong points** | Small, testable steps; the team can work in parallel |
| **Weak points** | **Step 0 (the contract between model and website) is not written**, so the website track cannot start |

### 9. Project organisation and GitHub — 9/10

| | |
|---|---|
| **What it did** | Numbered folders, one README map, datasets kept out of git (size + licences), GitHub repository, working branch `ahmed-computer-vision` |
| **Strong points** | Clean, easy to navigate, reproducible from the repository |
| **Weak points** | Pushing from this PC needs special settings (HTTP/1.1, GitHub CLI login) |

### 10. Model V0 — geometry 7/10 · score 3/10

| | |
|---|---|
| **What it did** | Click 4 corners (also outside the photo) → straighten → grid → cut cells detected → green score per cell → JSON / CSV / images in the contract format. Evaluation script, 5-photo step-by-step page |
| **Geometry (7/10)** | Grid right on flat top views (4 of 5 test photos); angle corrected (78/80 cells unchanged at a simulated 40°); cut cells handled. **Not yet tested on our own photos**; fisheye lenses bend the grid (needs the calibration) |
| **Score (3/10, as expected)** | The green score is only a placeholder: AUC 0.99 when leaves are open, **0.60 at early sprouting**; on one tray it found 16 sprouted cells where the labels say 66, because **roots are white**. This confirmed that a trained model is required |

### 11. Decisions taken along the way — 8/10

| Decision | Why it is good | Still to prove |
|---|---|---|
| Score 0–1 + thresholds instead of 3 labels | Thresholds tuned without retraining; "unsure" is honest | Threshold values |
| Automatic grid (tray size varies) | No setting per tray | Not built (V1) |
| A visible root = sprouted | Matches the nursery's need | Roots visible in our photos? |
| Angled camera + one-time calibration | Matches the real cart | No photo from the real setup yet |
| Cell + border, plant counted for its own cell | Fixes leaning leaves and roots | Needs the trained model (V3) |
| Website, not an installable app | Nothing to install, one version | Track not started |
| Tray separation postponed | Keeps focus on counting | Risk of grid shift between touching trays |

---

## What we have, in numbers

| Item | Count |
|---|---|
| Documents | Spec v1.1, 5 docs, 2 photo guides, dataset review page |
| Python code | ≈ 1,300 lines (dataset, figures, V0, evaluation) |
| Public cell images | ≈ 18,000 since the 24/12/2026 cleanup (train 11,741 · val 2,139 · test 4,123) |
| Our own photos | **0** |
| Trained models | **0** |
| Commits | 2 on GitHub |

---

## What next, in order

| # | Action | Why now | Who | Done when |
|---|---|---|---|---|
| 1 | **Take the first photos with the real setup**: camera on its arm, several trays, + 2–3 photos of a printed checkerboard on the bench | Everything else waits for them: calibration, V0 test, resolution check, labelling | Data | 10 tray photos + 3 checkerboard photos in `computer_vision/donnees/photos_brutes/` |
| 2 | ~~**Update the 2 photo guides**: remove ArUco markers, add the angled camera, the checkerboard, the resolution needed for roots~~ **Done 24/12/2026** in the detailed protocol; the simple guide had no markers and stays as it is | The guides must match what we now know before anyone uses them | Vision | Guides re-published |
| 3 | **Check that roots are visible** on our photos at ≥ 100 px per cell | A root-counting model is impossible if the camera cannot see roots | Vision | Yes/no, with the resolution needed |
| 4 | **Camera calibration script** (checkerboard → angle + lens correction), needs OpenCV | Required by the angled camera (VIS-00) | Vision | Straight lines stay straight on corrected photos |
| 5 | **Write the step 0 contract** (result JSON + API endpoints + example data) | Unblocks the whole website track | Backend | Signed off by both tracks |
| 6 | ~~**Train a first classifier on the public cells** (RTX 2050 on this PC is enough for `yolo11n-cls`), needs Ultralytics~~ **Done 24/12/2026** with YOLO26n-cls: [V3](../computer_vision/modele/v3/README.md) | Gives a first real AI score to compare with the green score; can start today | Vision | AUC on the cleaned Cabai test > 0.82 (green score), recall on roots reported separately |
| 7 | ~~**Check the train/test split** for the same tray photographed on different days~~ **Done 24/12/2026**: 76 % of the test cells were affected, now split by tray (see doc 02, section 4) | Otherwise test scores are too optimistic | Vision | Split by tray where needed |
| 8 | **V1: automatic grid** (built 24/12/2026, still to be tested on our photos) | Next version of the plan | Vision | Right on ≥ 95 % of our photos, never a silent wrong grid |
| 9 | **Label our photos** in Roboflow (one box per cell: empty / sprouted, roots count) | Needed to fine-tune the classifier and set thresholds | Data | ≥ 10 labelled trays, 2 kept for test |
| 10 | **Measure phone → PC latency** | Input for V4 and for where the Pi goes | Vision | Delay in seconds, max cart speed |

**The one thing to do first: photos of our own trays with the real camera setup.** Steps 3, 4, 8 and 9 cannot start without them; steps 2, 5, 6 and 7 can run in parallel meanwhile.
