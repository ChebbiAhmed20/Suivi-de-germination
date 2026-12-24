"""The pictures of README.md: 7 photos through the whole chain, no click (exemples/)."""
import csv

from PIL import Image

from count_auto import HERE, auto, picture

DATA = HERE.parents[1] / "04_donnees"
PHOTOS = [("rf_cabai_v3", "IMG_1607"), ("rf_cabai_v3", "IMG_1725"), ("rf_plug_tray_v9", "MVIMG_20250308_102424"),
          ("rf_plug_tray_v9", "MVIMG_20250308_102802"), ("rf_cabai_v3", "IMG_1799"), ("rf_cabai_v3", "IMG_1648"),
          ("rf_plant_trays_v1", "T6_0630_020724")]


def main():
    out = HERE / "exemples"
    out.mkdir(exist_ok=True)
    split = {g["orig_image"]: g["split"] for g in csv.DictReader(open(DATA / "tray_groups.csv", encoding="utf-8"))}
    for src, name in PHOTOS:
        files = sorted((DATA / src).glob(f"*/images/{name}*"))
        p = next((f for f in files if split.get(f.name) == "test"), files[0])
        img = Image.open(p).convert("RGB")
        img, done, refused = auto(img)
        picture(img, done, refused, 1000).save(out / f"{name}.jpg", quality=82)
        print(name, split.get(p.name, "-"), "| counted:",
              ", ".join(f"{t.rows}x{t.cols} ({sum(v == 'sprouted' for v in st.values())} sprouted, "
                        f"{sum(v == 'unsure' for v in st.values())} unsure, {sum(v == 'empty' for v in st.values())} empty)"
                        for t, _, _, st in done) or "none",
              "| refused:", ", ".join(f"{t['rows']}x{t['cols']} {t['reason']}" for t in refused) or "none")


if __name__ == "__main__":
    main()
