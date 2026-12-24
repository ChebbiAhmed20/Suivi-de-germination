# V0 step by step, on 5 different photos

Each row shows the same 6 steps on one photo. The corners and rows × columns are what a person clicks and types in V0; everything else is done by the program.

| Step | What happens | Who |
|---|---|---|
| 1. Photo | The photo as it comes from the camera | — |
| 2. Click the 4 corners | The corners of the cell area. A corner may be **outside** the photo (grey margin) when the tray is cut | You |
| 3. Straighten | Perspective correction: the tray becomes a flat rectangle, whatever the camera angle | Program |
| 4. Grid | The tray is cut into rows × columns. Cells more than 20 % outside the photo are **grey = cut**: never scored or counted | You type rows × columns; the program draws the grid |
| 5. Each cell + border | How each cell will be shown to the AI (V3): the cell in the centre (yellow square) plus half a cell of its neighbours, so a leaning leaf or root is seen and counted for the cell it grows from | Program |
| 6. Score per cell | V0's green score (placeholder until V3): green = sprouted, orange = unsure, red = empty | Program |

Regenerate with `python computer_vision/modele/v0/make_step_figures.py`.

## Photo 1 — rockwool tray, top row cut by the photo

![](exemples/steps/photo1_steps.jpg)

The top 2 corners were placed **above** the photo, where the tray continues. The 8 cells of the top row are cut: not counted. 80 cells scored.

## Photo 2 — another rockwool tray, bottom row slightly cut

![](exemples/steps/photo2_steps.jpg)

The bottom row is slightly cut (about 12 %), less than the 20 % limit, so it is scored: 88 cells. The grid falls on the cubes.

## Photo 3 — plug tray between other trays

![](exemples/steps/photo3_steps.jpg)

Only the clicked tray is processed; the trays around it are ignored. The grid fits the 10 × 5 cells. No seedlings yet (only white perlite), so all 50 cells are empty, which is right.

## Photo 4 — fisheye camera, seedlings with leaves

![](exemples/steps/photo4_steps.jpg)

The lens bends straight lines: the grid fits the centre of the tray but drifts at the edges (left column). Four corners cannot fix lens distortion; this is what the one-time camera calibration (VIS-00) is for.

## Photo 5 — photo taken at an angle (simulated, about 40°)

![](exemples/steps/photo5_steps.jpg)

Photo 1 seen from the side. After straightening, the tray is square again and the results are almost the same as photo 1 (16 sprouted in both). This simulation tilts a flat picture: it does not show the real effects of an angle (walls hiding the bottom of the cells, leaves appearing over the next cell).

## What the 5 examples show

| Step | Works | Limit seen |
|---|---|---|
| Corners and straightening | All 5 photos, including the angle and corners outside the photo | Lens distortion (photo 4) needs the calibration |
| Grid | Photos 1, 2, 3, 5 | Fisheye edges (photo 4) |
| Cut cells | Photos 1, 5: the cut row is detected and left out. Photo 2: cut by less than 20 %, still scored | — |
| Cells + border | All: the cell stays in the centre, neighbours around it, black where the photo ends | — |
| Score | Leaves are found; empty trays stay empty | Roots are not seen (green score only): the AI (V3) must do that |
