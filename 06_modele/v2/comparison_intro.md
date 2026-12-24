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
