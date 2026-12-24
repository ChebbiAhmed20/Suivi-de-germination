# V3 before and after the second training

> **Older page.** Made with the second training. The model in use now is the [third](README.md), and photo 7 (loose cubes, no tray) is no longer used for tests.

The same photos, the same grid, two models. **First training**: cells cut perfectly around their label. **Second training**: the same cells, also cut like a real grid does.

**How to read the pictures.** Green = sprouted, orange = unsure, red = empty, grey = cut by the photo. The dots in the first picture are the true answer; an orange dot means nobody can judge that cell, so it is not counted. A white X is a wrong answer.

## Total

**The 10 photos**

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 324 of 404 | 165 of 188 | 159 of 216 | 26 | 11 | 43 |
| Second training | 341 of 404 | 161 of 188 | 180 of 216 | 10 | 17 | 36 |

**The 3 other trays**

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 174 of 213 | 34 of 41 | 140 of 172 | 17 | 3 | 19 |
| Second training | 194 of 213 | 32 of 41 | 162 of 172 | 5 | 5 | 9 |

## What changed in the training

Each column is one training cell. The square is the cell to judge (green = sprouted, red = empty). The first training saw only the top row. The second one saw all four rows: wider, off-centre, sometimes with one side hidden.

![Training cells](exemples/before_after/training_cells.jpg)

## Photo by photo

### Photo 1: Whole rockwool tray, almost no sprouts

![Photo 1: Whole rockwool tray, almost no sprouts](exemples/before_after/photo1.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 53 of 82 | 0 of 1 | 53 of 81 | 14 | 0 | 15 |
| Second training | 69 of 82 | 1 of 1 | 68 of 81 | 5 | 0 | 8 |

**Better**: 53 → 69 right.

### Photo 2: Whole rockwool tray, small seedlings

![Photo 2: Whole rockwool tray, small seedlings](exemples/before_after/photo2.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 88 of 103 | 23 of 26 | 65 of 77 | 5 | 1 | 9 |
| Second training | 93 of 103 | 20 of 26 | 73 of 77 | 1 | 5 | 4 |

**Better**: 88 → 93 right.

### Photo 3: Closer view, green leaves

![Photo 3: Closer view, green leaves](exemples/before_after/photo3.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 25 of 26 | 22 of 22 | 3 of 4 | 0 | 0 | 1 |
| Second training | 24 of 26 | 20 of 22 | 4 of 4 | 0 | 2 | 0 |

**Worse**: 25 → 24 right.

### Photo 4: Early stage: small shoots and roots

![Photo 4: Early stage: small shoots and roots](exemples/before_after/photo4.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 16 of 24 | 7 of 9 | 9 of 15 | 3 | 1 | 4 |
| Second training | 16 of 24 | 5 of 9 | 11 of 15 | 0 | 0 | 8 |

**Same**: 16 → 16 right.

### Photo 5: Early stage, camera at an angle

![Photo 5: Early stage, camera at an angle](exemples/before_after/photo5.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 17 of 28 | 2 of 10 | 15 of 18 | 2 | 4 | 5 |
| Second training | 20 of 28 | 2 of 10 | 18 of 18 | 0 | 4 | 4 |

**Better**: 17 → 20 right.

### Photo 6: Foam board, small dark cubes far apart

![Photo 6: Foam board, small dark cubes far apart](exemples/before_after/photo6.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 12 of 19 | 0 of 0 | 12 of 19 | 2 | 0 | 5 |
| Second training | 6 of 19 | 0 of 0 | 6 of 19 | 3 | 0 | 10 |

**Worse**: 12 → 6 right.

### Photo 7: Loose cubes, no real tray

![Photo 7: Loose cubes, no real tray](exemples/before_after/photo7.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 10 of 10 | 9 of 9 | 1 of 1 | 0 | 0 | 0 |
| Second training | 9 of 10 | 9 of 9 | 0 of 1 | 1 | 0 | 0 |

**Worse**: 10 → 9 right.

### Photo 8: Plug tray outdoors, white perlite

![Photo 8: Plug tray outdoors, white perlite](exemples/before_after/photo8.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 67 of 72 | 66 of 71 | 1 of 1 | 0 | 2 | 3 |
| Second training | 71 of 72 | 71 of 71 | 0 of 1 | 0 | 0 | 1 |

**Better**: 67 → 71 right.

### Photo 9: Black tray, large leaves, photo cuts the tray

![Photo 9: Black tray, large leaves, photo cuts the tray](exemples/before_after/photo9.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 2 of 2 | 2 of 2 | 0 of 0 | 0 | 0 | 0 |
| Second training | 2 of 2 | 2 of 2 | 0 of 0 | 0 | 0 | 0 |

**Same**: 2 → 2 right.

### Photo 10: Fisheye camera above a tray

![Photo 10: Fisheye camera above a tray](exemples/before_after/photo10.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 34 of 38 | 34 of 38 | 0 of 0 | 0 | 3 | 1 |
| Second training | 31 of 38 | 31 of 38 | 0 of 0 | 0 | 6 | 1 |

**Worse**: 34 → 31 right.

### Tray next to photo 1, almost no sprouts

![Tray next to photo 1, almost no sprouts](exemples/before_after/extra_IMG_1607.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 66 of 90 | 2 of 2 | 64 of 88 | 13 | 0 | 11 |
| Second training | 84 of 90 | 1 of 2 | 83 of 88 | 2 | 0 | 4 |

**Better**: 66 → 84 right.

### Tray next to photo 2, small seedlings

![Tray next to photo 2, small seedlings](exemples/before_after/extra_IMG_1725.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 74 of 88 | 6 of 13 | 68 of 75 | 4 | 3 | 7 |
| Second training | 77 of 88 | 7 of 13 | 70 of 75 | 3 | 3 | 5 |

**Better**: 74 → 77 right.

### Tray cut on three sides

![Tray cut on three sides](exemples/before_after/extra_IMG_1799.jpg)

| | Right | Sprouted found | Empty found | False alarms | Sprouts missed | Unsure |
|---|---|---|---|---|---|---|
| First training | 34 of 35 | 26 of 26 | 8 of 9 | 0 | 0 | 1 |
| Second training | 33 of 35 | 24 of 26 | 9 of 9 | 0 | 2 | 0 |

**Worse**: 34 → 33 right.
