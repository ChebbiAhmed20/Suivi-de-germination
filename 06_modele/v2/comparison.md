# Automatic chain against grids placed by hand

The same 12 trays, counted twice. **By hand**: Claude placed the corners and typed rows × columns while looking at each photo (the earlier [V3 test](../v3/before_after.md)). **Automatic**: only the photo is given to [`count_auto.py`](count_auto.py). The same V3 model scores the cells in both, so the only difference is the grid. Made by [`make_comparison.py`](make_comparison.py), 24/12/2026.

**In short**

- **The automatic chain is as good as the hand-placed grid:** 540 right answers against 535, on 581 cells. The difference is too small to mean anything: 16 cells are right only with the automatic grid, 9 only with the hand-placed one.
- **The fisheye photo (photo 10) is now counted**, with all 38 cells right. The first version refused it.
- **No row or column is missing any more.** The first version lost the last row of photo 1.
- **It refused 1 tray:** a very close photo with large leaves. A person must do this one.
- **The foam board (photo 6) is still V3's weak point:** 7 of 19 right with both grids.

**How to read the pictures.** Green = sprouted, orange = unsure, red = empty, dark = cut by the photo or not counted. The dots are the true answer; an orange dot means nobody can judge that cell, so it is not scored. A white X is a wrong answer.

**Limits.** None of these photos was used to train a model, but the photo 10 camera was used to train V2, and the missing row of photo 1 is one of the reasons V2 was improved. The true answers are the labels of the public photos, except photos 8 and 10, which Claude read by eye. The photos were picked to show different cases, so these totals are not a general score: see the [123 test trays](README.md#results-24122026-second-version). Photo 3 is a part of the last tray, so it is shown but not added to the total.

## Total

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 535 of 581 | 166 of 198 | 369 of 383 | 2 | 26 | 18 | 0 |
| By hand, counted trays | 533 of 579 | 164 of 196 | 369 of 383 | 2 | 26 | 18 | 0 |
| Automatic | 540 of 581 | 170 of 198 | 370 of 383 | 6 | 15 | 17 | 3 |
| Automatic, counted trays | 540 of 579 | 170 of 196 | 370 of 383 | 6 | 15 | 17 | 1 |

## Tray by tray

| Tray | Grid by hand | Automatic grid | Right, by hand | Right, automatic |
|---|---|---|---|---|
| Photo 1: Whole rockwool tray, almost no sprouts | 15 × 7 | 15 × 7 | 81 of 82 | 81 of 82 |
| Photo 2: Whole rockwool tray, small seedlings | 8 × 16 | 8 × 16 | 96 of 103 | 95 of 103 |
| Photo 3: Closer view, green leaves | 7 × 5 | 8 × 7 | 24 of 26 | 24 of 26 |
| Photo 4: Early stage: small shoots and roots | 7 × 5 | 7 × 5 | 21 of 24 | 23 of 24 |
| Photo 5: Early stage, camera at an angle | 7 × 5 | 7 × 7 | 22 of 28 | 22 of 28 |
| Photo 6: Foam board, small dark cubes far apart | 6 × 5 | 6 × 6 | 7 of 19 | 7 of 19 |
| Photo 8: Plug tray outdoors, white perlite | 12 × 6 | 12 × 6 | 71 of 72 | 72 of 72 |
| Photo 9: Black tray, large leaves, photo cuts the tray | 3 × 3 | refused | 2 of 2 | 0 of 2 |
| Photo 10: Fisheye camera above a tray | 5 × 8 | 5 × 8 | 33 of 38 | 38 of 38 |
| Tray next to photo 1, almost no sprouts | 16 × 8 | 16 × 8 | 88 of 90 | 88 of 90 |
| Tray next to photo 2, small seedlings | 7 × 15 | 7 × 15 | 81 of 88 | 81 of 88 |
| Tray cut on three sides | 8 × 7 | 8 × 7 | 33 of 35 | 33 of 35 |

## Pictures

### Photo 1: Whole rockwool tray, almost no sprouts

![Photo 1: Whole rockwool tray, almost no sprouts](exemples/comparison/photo1.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 81 of 82 | 0 of 1 | 81 of 81 | 0 | 1 | 0 | 0 |
| Automatic | 81 of 82 | 0 of 1 | 81 of 81 | 0 | 1 | 0 | 0 |

### Photo 2: Whole rockwool tray, small seedlings

![Photo 2: Whole rockwool tray, small seedlings](exemples/comparison/photo2.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 96 of 103 | 19 of 26 | 77 of 77 | 0 | 5 | 2 | 0 |
| Automatic | 95 of 103 | 18 of 26 | 77 of 77 | 0 | 4 | 4 | 0 |

### Photo 3: Closer view, green leaves

![Photo 3: Closer view, green leaves](exemples/comparison/photo3.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 24 of 26 | 20 of 22 | 4 of 4 | 0 | 2 | 0 | 0 |
| Automatic | 24 of 26 | 20 of 22 | 4 of 4 | 0 | 2 | 0 | 0 |

### Photo 4: Early stage: small shoots and roots

![Photo 4: Early stage: small shoots and roots](exemples/comparison/photo4.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 21 of 24 | 6 of 9 | 15 of 15 | 0 | 2 | 1 | 0 |
| Automatic | 23 of 24 | 8 of 9 | 15 of 15 | 0 | 0 | 0 | 1 |

### Photo 5: Early stage, camera at an angle

![Photo 5: Early stage, camera at an angle](exemples/comparison/photo5.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 22 of 28 | 4 of 10 | 18 of 18 | 0 | 5 | 1 | 0 |
| Automatic | 22 of 28 | 4 of 10 | 18 of 18 | 0 | 3 | 3 | 0 |

### Photo 6: Foam board, small dark cubes far apart

![Photo 6: Foam board, small dark cubes far apart](exemples/comparison/photo6.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 7 of 19 | 0 of 0 | 7 of 19 | 1 | 0 | 11 | 0 |
| Automatic | 7 of 19 | 0 of 0 | 7 of 19 | 5 | 0 | 7 | 0 |

### Photo 8: Plug tray outdoors, white perlite

![Photo 8: Plug tray outdoors, white perlite](exemples/comparison/photo8.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 71 of 72 | 70 of 71 | 1 of 1 | 0 | 1 | 0 | 0 |
| Automatic | 72 of 72 | 71 of 71 | 1 of 1 | 0 | 0 | 0 | 0 |

### Photo 9: Black tray, large leaves, photo cuts the tray

![Photo 9: Black tray, large leaves, photo cuts the tray](exemples/comparison/photo9.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 2 of 2 | 2 of 2 | 0 of 0 | 0 | 0 | 0 | 0 |
| Automatic | 0 of 2 | 0 of 2 | 0 of 0 | 0 | 0 | 0 | 2 |

### Photo 10: Fisheye camera above a tray

![Photo 10: Fisheye camera above a tray](exemples/comparison/photo10.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 33 of 38 | 33 of 38 | 0 of 0 | 0 | 4 | 1 | 0 |
| Automatic | 38 of 38 | 38 of 38 | 0 of 0 | 0 | 0 | 0 | 0 |

### Tray next to photo 1, almost no sprouts

![Tray next to photo 1, almost no sprouts](exemples/comparison/extra_IMG_1607.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 88 of 90 | 1 of 2 | 87 of 88 | 0 | 1 | 1 | 0 |
| Automatic | 88 of 90 | 0 of 2 | 88 of 88 | 0 | 1 | 1 | 0 |

### Tray next to photo 2, small seedlings

![Tray next to photo 2, small seedlings](exemples/comparison/extra_IMG_1725.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 81 of 88 | 7 of 13 | 74 of 75 | 1 | 5 | 1 | 0 |
| Automatic | 81 of 88 | 7 of 13 | 74 of 75 | 1 | 4 | 2 | 0 |

### Tray cut on three sides

![Tray cut on three sides](exemples/comparison/extra_IMG_1799.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure | Not counted |
|---|---|---|---|---|---|---|---|
| By hand | 33 of 35 | 24 of 26 | 9 of 9 | 0 | 2 | 0 | 0 |
| Automatic | 33 of 35 | 24 of 26 | 9 of 9 | 0 | 2 | 0 | 0 |
