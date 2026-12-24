# V3: the trained cell classifier

A small neural network (YOLO26n-cls, 1.5 million parameters) that looks at one cell crop and gives a score from 0 (empty) to 1 (sprouted). First training: 24/12/2026, **on public photos only**.

```powershell
python 06_modele/v3/train_v3.py       # about 10 minutes on the RTX 2050
python 06_modele/v3/evaluate_v3.py    # score every run and V0 on the same test cells
python 06_modele/v3/count_trays.py photo.jpg   # count every tray of a photo
```

The model is `06_modele/v3/weights/v3_cells.pt` (3 MB, not in git: train again to get it back).

**See it work:** [10 photos step by step, with scores](step_by_step.md).

## Result

> These scores are for cells **cut perfectly**, from the hand-drawn label boxes. On a real grid V3 is weaker: 76 % right instead of 93 % on the same 293 cells ([details](step_by_step.md#score-of-each-step)).

Test trays never seen in training. Empty = score below 0.30, sprouted = above 0.70, unsure in between. Labels: the reviewed ones ([doc 02](../../02_documentation/02_dataset_preparation.md)).

**Cabai, the hard source (1,501 cells, 8 trays):**

| | V0 (green score) | V3, 3 runs | V3 with plug-tray set, 1 run |
|---|---|---|---|
| Sprouted found | 48 % | **87 to 90 %** | 93 % |
| Empty found | 81 % | **98 %** | 96 % |
| Wrong | 19 % | **2 to 3 %** | 3 % |
| Small shoots / roots found (87 cells) | 69 % | 66 to 76 % | 79 % |

Broccoli, plug tray and Kaggle: V3 finds 100 % of the sprouted cells, like V0. On broccoli it finds 86 to 94 % of the 120 empty cells (V0: 75 %).

**How sure is this?** One tray holds 264 of the 397 sprouted Cabai cells. When the 8 trays are drawn again at random, "sprouted found" moves between about 58 and 93 %. Expect a real difference with V0, not an exact number.

**Plug-tray set or not?** No clear winner: with it, slightly more sprouted cells found and slightly more false alarms, from one run only. The three runs without it recognise 100 % of the plug-tray seedlings although they never saw that set. The saved model is trained without it (run `seed2`, best validation score of the three), because black trays with white perlite have almost no empty example and this test cannot show the harm.

## What it gets wrong

Cells the three runs get wrong on average (28 of 4,123). Red = the cell to judge; the number is the score.

![Mistakes](exemples/mistakes.jpg)

1. **White or yellow shoots and roots without green** (8, 18, 22 to 27) are called empty. The model still relies mostly on green.
2. **A neighbour's leaf over an empty cell** (0 to 4) is called sprouted.
3. **Doubtful labels** (10, 11, 14 to 16, 19 to 21): very blurry cells marked sprouted that perhaps nobody can judge. They were left as they are: changing test labels after seeing the model's answers would make the score look better than it is.

## Limits

- **Not tested on our own trays.** This is the only score that counts, and it does not exist yet.
- **Sensitive to how the cell is cut**: it must be trained again with random zoom and shifts before it is used on real trays.
- Roots alone are not solved: 226 training examples. Close-up photos of our own trays in the first days after sowing are what will help most.
- Ultralytics is AGPL-3.0: see [doc 06](../../02_documentation/06_vision_models.md).
