# Future of the vision model

> Written on 25/12/2026. **Decided** = accepted by the team. **Suggestion** = an idea from Claude, to accept, change or refuse. When something is finished, it leaves this page and goes to "What we did" in the [README](README.md#what-we-did).

**Goal: find at least 95 % of the sprouted cells and 95 % of the empty ones, on our own trays.** Today: 86 to 88 % and 97 %, on public photos only.

## The order

| # | To do | Type | Done when |
|---|---|---|---|
| 1 | **Photos of our own trays** ([picture guide](collecte_photos/guide_simple/index.html)) | Decided | See [which photos](#which-photos) |
| 2 | Test the present models on them, **before any training** | Decided | We know the real error, per cell and per tray |
| 3 | Label cells: empty or sprouted | Decided | Labels checked by a second person |
| 4 | Train V3 again with our photos | Decided | Better than today on trays that it has never seen |
| 5 | Set the limits: when to say "unsure" | Decided | 5 % of unsure cells or fewer |
| 6 | V5: all our tray sizes and species | Decided | Every refused photo has a true reason |

**No training before step 2.** Training stopped on purpose: more public photos would not tell us anything about our nursery.

## Which photos

Suggestion, to start: **about 50 photos of 10 to 15 different trays.** Variety matters more than number: 50 photos of the same tray teach almost nothing.

| Vary | Why |
|---|---|
| Day after sowing: nothing, first shoots, small leaves | The first white shoots are the weak point today |
| Species, tray sizes, colour of the tray | Each one looks different |
| Hour and light, dry and wet substrate | Reflections and shadows look like shoots |
| Some completely empty cells | Otherwise the model learns to say "sprouted" |

- **Keep 2 to 4 whole trays aside for the test**, and never train on them.
- Write the true number of sprouted cells of each tray when taking the photo.
- **Stop photographing when leaves cover the neighbour cells.** Even a person cannot count them on a photo.

## Suggestions

| Idea | Why | When |
|---|---|---|
| **Measure the error per tray too**, not only per cell | The supervisor reads a number of plants. Errors in both directions can cancel out, or add up | Step 2 |
| **Let the model propose the labels**, a person corrects | Much faster than starting from nothing. Look at every cell all the same: a wrong proposal is easily accepted | Step 3 |
| **Label the unsure and wrong cells first** | They teach the most | Step 3 |
| **Compare with the day before**: a cell that was sprouted and is now empty is a doubt to show | Finds mistakes, and dead plants, without a new model. Needs the tray in the same direction each day: a mark on one corner is enough | After step 5 |
| **Refuse a bad photo at once** (blurred, dark, cut) | A photo taken again costs seconds. A wrong count costs the day. The [cart](../final_architecture/FUTURE.md) needs the same check | After step 2 |
| **Larger photos of small cells** | Aim for 100 pixels per cell or more; with less, white shoots disappear | Step 1 |
| **A bigger model only if our photos are not enough** | The PC has the time, but better data usually gives more than a bigger model | After step 4 |

## V4, live video: put it last

**Suggestion:** do not build it for now. The phone and the cart both take photos, and a photo is sharper than a frame of a video. It becomes useful only if stopping in front of each tray is too slow in the real test.

## V5: on the PC, not on the Raspberry Pi

The first plan ran the models on the cart. **Since 25/12/2026 the counting stays on the PC**, so V5 no longer needs a model made smaller for the Raspberry Pi. It is now only about being reliable on every tray.

## Later: learn from the corrections

1. The supervisor corrects a cell on the website.
2. The correction is kept with its photo.
3. When there are enough (suggestion: 500 cells), the model is trained again.
4. **The new one replaces the old one only if it is better on the trays kept aside.** The old one stays available.

How it would work: [MLOps](ARCHITECTURE.md#mlops-later).

## Risks

| Risk | What to do |
|---|---|
| Results on our trays much lower than on public photos | Expected at first. It is the reason for steps 3 and 4 |
| Two seeds in a cell | We always sow one. The model says "sprouted", not how many plants |
| The project is sold one day | The licences do not allow it as it is: train without the Kaggle images, and buy or replace Ultralytics ([licences](documentation/03_using_the_dataset.md#licences-to-keep-in-mind)) |

## Decisions waiting for the team

1. Who takes the photos, and from which day after sowing?
2. Which species and tray sizes come first?
3. Is a sprouted cell counted from the first white shoot, or only from the first green leaf? **Everybody must label the same way.**
