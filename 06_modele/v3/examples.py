"""The 10 photos of step_by_step.md. Corners and rows x columns are what a person would click and
type. None of these photos was used to train V3 (the first nine are in the test split)."""
C, P, B, T = "rf_cabai_v3", "rf_plug_tray_v9", "rf_broccoli_seedling_v1", "rf_plant_trays_v1"
EXAMPLES = [
    dict(title="Whole rockwool tray, almost no sprouts", src=C, photo="IMG_1607", rows=15, cols=7,
         corners=[(35, 27), (176, 27), (178, 402), (38, 402)]),
    dict(title="Whole rockwool tray, small seedlings", src=C, photo="IMG_1725", rows=8, cols=16,
         corners=[(22, 56), (395, 58), (397, 198), (19, 197)]),
    dict(title="Closer view, green leaves", src=C, photo="IMG_1799", rows=7, cols=5,
         corners=[(56, 22), (386, 22), (388, 374), (57, 374)]),
    dict(title="Early stage: small shoots and roots", src=C, photo="IMG_2308", rows=7, cols=5,
         corners=[(2, -2), (405, -2), (412, 416), (0, 416)]),
    dict(title="Early stage, camera at an angle", src=C, photo="IMG_2299", rows=7, cols=5,
         corners=[(46, 22), (362, 22), (426, 418), (9, 418)]),
    dict(title="Foam board, small dark cubes far apart", src=C, photo="IMG_1648", rows=6, cols=5,
         corners=[(18, 20), (359, 17), (364, 324), (22, 328)]),
    dict(title="Loose cubes, no real tray", src=C, photo="IMG_2334", rows=4, cols=4,
         corners=[(0, 57), (380, 57), (412, 350), (12, 350)]),
    dict(title="Plug tray outdoors, white perlite", src=P, photo="MVIMG_20250308_102424", rows=12, cols=6,
         corners=[(143, 107), (455, 108), (455, 587), (138, 588)]),
    dict(title="Black tray, large leaves, photo cuts the tray", src=B, photo="01331", rows=3, cols=3,
         corners=[(8, -105), (560, -105), (560, 630), (8, 630)]),
    dict(title="Fisheye camera above a tray", src=T, photo="T5_0630_020724", rows=5, cols=8,
         corners=[(198, 68), (805, 85), (808, 468), (178, 445)]),
]
