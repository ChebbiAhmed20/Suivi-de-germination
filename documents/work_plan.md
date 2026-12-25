# Work plan: model versions and website, in parallel

> **State on 25/12/2026.** Track A: V0 to V3 are built on public photos, V4 and V5 are not started. Track B: the server and the website are built, on simulated data, with reports, notes, backup and an error log. A chatbot works on its own [test page](../chatbot/README.md). What is done and left: [model](../computer_vision/README.md), [website](../prototype/README.md), [endpoints](../prototype/ARCHITECTURE.md#endpoints). The screens and addresses below are the first plan. Since 25/12/2026, the website and the counting run on **the PC**, not on the Raspberry Pi: see the [prototype and final architectures](../final_architecture/ARCHITECTURE.md), which replace what this plan says about the Pi (V5 included). What comes next, part by part: the `FUTURE.md` of each folder, starting from the [main README](../README.md#what-comes-next).

The team works on **two tracks at the same time**:

- **Track A, the model:** from a photo to a tray, its cells and a score for each cell. Built in small versions, V0 to V5.
- **Track B, the website:** the final website, opened in a normal browser on PC and phone (nothing to install), built now against simulated data and a fake API, then connected to the real model.

The two tracks meet through **one contract**: the format of the results and the API. That contract is fixed first (step 0).

**Scope of this first phase:** detect the tray, find the cells, give each cell a score. **No comparison with previous days yet** (the day-to-day rule comes after V5). The website is built for the final product anyway, using simulated history.

```mermaid
flowchart LR
    C[Step 0<br/>Contract:<br/>result format + API] --> A0
    C --> B1
    subgraph A["Track A: model"]
        A0[V0 skeleton] --> A1[V1 auto grid] --> A2[V2 auto tray] --> A3[V3 AI score] --> A4[V4 live video] --> A5[V5 robust]
    end
    subgraph B["Track B: website"]
        B1[Fake API +<br/>simulated data] --> B2[P1 screens] --> B3[P2 screens] --> B4[Connect to<br/>real results]
    end
    A1 -. "first real results" .-> B4
    A4 -. "live view" .-> B4
```

---

## Step 0: the contract (before anything else)

Agreed by both tracks, written down, and changed only together.

| Item | Content |
|---|---|
| **Result of one tray** (JSON) | image file, tray corners, grid found (rows × columns), score and state of every cell, thresholds used, counts, flags, model version, time |
| **API** | Every address the website calls (e.g. `GET /orders`, `GET /trays/{id}/scans`, `POST /corrections`), with request and reply examples |
| **Database tables** | From section 8.2 of the cahier des charges, with each cell's score added |

The first JSON draft is in the cahier des charges, section 8.1. It is extended here, not replaced.

**Done when:** both tracks have signed off the document, and the simulator produces data that passes it.

---

## Track A: the model

Each version adds **one** new piece on a version that already works.

| Version | What is new | Tray found by | Grid found by | Score from | Input |
|---|---|---|---|---|---|
| **V0** | The basic geometry | Click 4 corners | Typed rows × columns | Green colour (no AI) | One photo |
| **V1** | Automatic grid | Click 4 corners | **Automatic** | Green colour | One photo |
| **V2** | Automatic tray | **YOLO model** | Automatic | Green colour | One photo |
| **V3** | AI score | YOLO | Automatic | **Trained classifier** 0–1 + thresholds | One photo |
| **V4** | Live video | YOLO on the video | Automatic | Classifier | **Phone streaming to the PC** |
| **V5** | Robust, ready for the Pi | YOLO | Automatic | Classifier | Video, all tray sizes and crops |

Every version writes its results **in the contract format**, from V0 onwards, so the website can show them.

### The real camera setup: steps of the geometry

On the cart the camera sits on an arm, above and to the side of the trays: it looks at them **at an angle**, not straight down. The processing therefore follows these steps:

| Step | What | Where it is built |
|---|---|---|
| **1. Measure the camera angle** | The camera is fixed on its arm, so its angle does not change. It is measured **once** by photographing a printed checkerboard laid flat on the bench (this also corrects lens distortion). Every photo is then corrected the same way. Measured again only if the arm is moved | V0/V1 |
| **2. Separate touching trays** | **Postponed.** For now, trays that touch can be treated as one area: the goal of this phase is counting empty and sprouted cells. In V0 you click only the tray you want. Risk to watch: if the gap between two trays breaks the regular cell spacing, the automatic grid (V1) may shift there | Later |
| **3. Corners and grid** | Find the tray corners, straighten, place the grid at the level of the **substrate** (at an angle, the bottom of a cell is offset from its top edge) | V0 → V2 |
| **4. Cells with a tolerance** | Each cell is judged on an image that shows it **in the centre plus half a cell of its neighbours on every side**. The model answers only for the centre cell: "does a plant grow from **this** cell's seed?". A leaf or root that leans into the next cell is then counted for the cell it comes from, and not lost | V3 (the dataset already uses these crops) |

**Rule for every version — cut cells:** a cell partly outside the photo (more than 20 % of its area; 3 % before 24/12/2026) is marked **"cut"**. It is never scored or counted; the sprouting rate uses visible cells only, and the result is flagged "tray incomplete". Built in V0 (you click the tray corner in a grey margin outside the photo); V2 must do it from the detected tray outline, **for every tray in the photo** (V3 already counts several trays, marked by hand); V4 should prefer the frame where the whole tray is visible.

### V0: the skeleton (no AI)

**Scope:** V0 is about the **geometry** (tray corners, straightening, grid, cut cells, result format). Its green score is only a placeholder and a baseline: it cannot see roots.

**Status:** built, including cut-cell handling — code, examples and results in [computer_vision/modele/v0](../computer_vision/modele/v0/README.md). Still to do: test on our own trays.

| | |
|---|---|
| **Goal** | Prove the geometry: photo in, tray with grid and a score per cell out |
| **How** | 1. Open a photo and click the 4 tray corners. 2. Straighten the tray (perspective transform). 3. Type rows × columns; cut into cells. 4. Score each cell by the share of green pixels near its centre (ExG index). 5. Save an overlay image and the result JSON |
| **Needs** | 5–10 photos of our tray (no labelling). Public trays can be used until then |
| **Done when** | The grid falls exactly on the cells in every test photo |
| **Why first** | All later versions reuse this code; the green score is the reference the AI must beat |

### V1: automatic grid

**Status (24/12/2026):** built and tested on public trays ([results](../computer_vision/modele/v1/README.md)). Without fisheye photos: 90 % right, no wrong grid with exact corners. Still to do: our own tray sizes.

| | |
|---|---|
| **Goal** | No more typing rows × columns (tray sizes vary) |
| **How** | On the straightened tray, measure the regular spacing of the cells horizontally and vertically, and deduce rows × columns. If the spacing is not regular, answer "grid not found" instead of guessing |
| **Needs** | Photos of **every tray size**, with the true rows × columns written down |
| **Done when** | Right on ≥ 95 % of photos; every other photo says "not found", never a wrong grid |

### V2: automatic tray

**Status (24/12/2026):** built with two models, a cell finder and a tray outline ([results](../computer_vision/modele/v2/README.md)). Normal lens: 77 of 79 test trays right, none wrong. Fisheye: 36 of 44 right, 1 wrong. Still to do: our own trays.

| | |
|---|---|
| **Goal** | No more clicking the corners |
| **How** | Train a small YOLO segmentation model to outline the tray: first on plant-project-trays, then with our photos. Take the 4 corners from the outline, then continue as in V1 |
| **Needs** | 30–50 of our photos with the tray outline drawn in Roboflow (one outline per photo) |
| **Done when** | Tray and grid found automatically on photos never used in training |
| **Result** | From here on, photo → scores runs with no human action |

### V3: the AI score

**Status (24/12/2026):** built before V1 and V2, and trained three times on public photos ([results](../computer_vision/modele/v3/README.md)). It beats the V0 green score on the test trays, but does not reach 95 % yet. With V1 and V2 the whole chain runs without a click. Still to do: fine-tune and test on our own photos, then set the thresholds.

| | |
|---|---|
| **Goal** | Replace the green score with a more reliable trained model |
| **How** | 1. Train the 2-class classifier (empty / sprouted) on `computer_vision/donnees/cells` (each crop = the cell in the centre + half a cell of border, so leaning leaves and roots are seen and attributed to their own cell). 2. Fine-tune it on cells from our photos. 3. Its "sprouted" probability is the score 0–1. 4. Set the two thresholds on our validation photos |
| **Needs** | Our photos labelled per cell (empty / sprouted); 2 whole trays kept aside for the test |
| **Done when** | Beats the V0 green score on the test trays; ≥ 95 % of empty and of sprouted cells recognised; ≤ 5 % of cells "unsure" |

### V4: live video from the phone

| | |
|---|---|
| **Goal** | The real use: a phone films, the PC shows results live |
| **How** | 1. The phone streams its camera to the PC over Wi-Fi (IP-camera app). 2. The tray model runs on small frames to follow the tray. 3. When the tray is complete and sharp, keep that **best frame**. 4. Run the V3 pipeline on it; show the grid and scores, save the result |
| **Measure** | Delay from the phone moving to the result appearing; maximum speed before frames get too blurry |
| **Done when** | A slow pass along a bench gives the same result per tray as a still photo |

### V5: robust, ready for the Pi

| | |
|---|---|
| **Goal** | Reliable on real variety; prepare the move to the Raspberry Pi |
| **How** | Test on all tray sizes and crops; clear flags (blur, partial tray, grid not found); one JSON per tray; export both models to NCNN and measure their speed |
| **Done when** | A whole session runs without crashing, and every flag is a real problem |

### What Track A needs from the photos

| Version | Needed |
|---|---|
| V0, V1 | Plain photos of each tray size, with the true rows × columns. No labelling |
| V2 | 30–50 photos with **one tray outline** each |
| V3 | Photos with **one box per cell**: empty or sprouted |
| V4 | Videos of slow passes along a bench (already in the picture guide) |

**Order changed (24/12/2026):** our photos are not there yet, so V3 was started before V1 and V2, which were built the same day on public photos. The classifier can start on public data; the tray model needs our photos more.

---

## Track B: the website

### Technology

| Layer | Choice | Why |
|---|---|---|
| Website | **React** (Vite), own style sheet and charts, **responsive** (adapts to PC and phone screens), opened in the browser | One website for PC and phone; nothing to install or update on the phones |
| Fake API | **FastAPI** serving simulated data, at the **same addresses** as the real API | The real server replaces it later without changing the website |
| Language of the interface | French | Used by the nursery staff |

Why a website and not an installable app: it opens on any PC or phone with just the address, there is nothing to install or update on each phone, and one version serves everyone.

Grafana is not suited here: it shows charts, not a tray photo with a clickable grid.

### Screens, by priority

| Priority | Screen | Content |
|---|---|---|
| P1 | **Dashboard** | All orders, each with status (normal / to watch / late), germination %, age in days |
| P1 | **Order page** | Germination curve day by day compared with the expected curve; list of its trays |
| P1 | **Tray view** | Photo with the grid; each cell coloured by its score (red → green); tap a cell for row, column, score; counts; flags |
| P1 | **Phone-friendly pages, in French** | Big buttons, readable in the greenhouse |
| P2 | **Review queue** | Flagged images and unsure cells; a person confirms or corrects; the correction is kept |
| P2 | **Order management** | Create / close an order; assign trays, crop, sowing date |
| P2 | **Settings** | Score thresholds (with live preview on a tray), alert recipients and channels, rules per crop |
| P2 | **Users** | Login; roles admin, technician, read-only |
| P3 | **Live view** | Video from the phone or cart with the detected tray and the last result |

### Simulated data

The simulator must produce data that looks real:

- several orders and trays of **different sizes**, over **14 days of growth**, with realistic germination curves;
- **some late orders**, so statuses and alerts have something to show;
- **flagged cases** (blur, grid not found) and unsure cells;
- **real tray images** from the public datasets, so the grid is drawn on a real photo.

### Track B steps

| Step | Content | Done when |
|---|---|---|
| B1 | Simulator + fake API | All P1 screens can get their data from the fake API |
| B2 | P1 screens | Dashboard, order page and tray view work on PC and phone with simulated data |
| B3 | P2 screens | Review queue, order management, settings, users |
| B4 | Connect to real results | The website shows results produced by Track A (from V1 onwards), then the live view (V4) |

### Points of attention

- **Open decisions** (alert recipients, tray identification, threshold values) must be **settings**, not written into the code.
- The website will be served by the **Raspberry Pi**, sometimes without network: no dependence on online services, fonts and libraries included in the build.
- The **tray view** depends on the model, which is still changing: keep it flexible (grid of any size, scores, flags).

---

## How the two tracks meet

| When Track A reaches… | Track B can… |
|---|---|
| Step 0 (contract) | Start B1 |
| V0 | Show a real tray with a hand-placed grid next to simulated ones |
| V1–V3 | Replace simulated results with real ones, tray by tray |
| V4 | Build and test the live view |
| V5 | Run end to end on the PC, then prepare the move to the Pi |

---

## Who does what

| Role | Track | Main tasks |
|---|---|---|
| Vision / AI | A | V0 → V5, model training, result JSON |
| Data | A | Photos and videos (picture guide), tray outlines, cell labels |
| Interface | B | React website, screens P1 → P3 |
| Backend | A ↔ B | Contract, fake API, then the real API and database |
| Coordination | Both | Keep the contract up to date, weekly check of both tracks |

---

## Open decisions that affect this plan

| Decision | Affects |
|---|---|
| Threshold values (start 0.30 / 0.70) | V3, settings screen |
| Tray sizes and crops in the test photos | V1, V3 |
| ~~Definition of "sprouted"~~ → **decided: a visible root is enough** | Labelling for V3 (root-only cells = sprouted); photos must show roots (≥ 100 px per cell) |
| ~~How trays are identified~~ → **decided 24/12/2026: one QR code per order**, then the position of the tray after it | Order management screen; see the [data format](../prototype/ARCHITECTURE.md#the-database) |
| Raspberry Pi on the cart or fixed | V5, where the website is served |
