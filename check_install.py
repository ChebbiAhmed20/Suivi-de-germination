"""What is installed on this PC, and what is missing? Changes nothing, downloads nothing.

    python check_install.py
"""
import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

HERE = Path(__file__).resolve().parent
VISION = HERE / "computer_vision"
DATA = VISION / "donnees"
missing = 0


def line(ok, name, help_="", needed=True):
    global missing
    missing += needed and not ok
    print(f"  {'OK      ' if ok else 'MISSING ' if needed else 'not here'}  {name}" + ("" if ok else f"   -> {help_}"))


def pictures(folder):
    return sum(p.suffix.lower() in (".jpg", ".jpeg", ".png") for p in folder.rglob("*")) if folder.is_dir() else 0


print("Website and counting (needed)")
line(sys.version_info >= (3, 12), f"Python {sys.version.split()[0]}", "install Python 3.13")
for row in (HERE / "requirements.txt").read_text(encoding="utf-8").splitlines():
    if "==" in row and not row.startswith("#"):
        name, wanted = row.split("==")
        try:
            have = version(name)
            line(True, f"{name} {have}" + ("" if have == wanted else f" (tested with {wanted})"))
        except PackageNotFoundError:
            line(False, name, "pip install -r requirements.txt")
for w in ("v2/weights/v2_cells.pt", "v2/weights/v2_trays.pt", "v3/weights/v3_cells.pt"):
    p = VISION / "modele" / w
    line(p.is_file() and p.stat().st_size > 1_000_000, p.name, "comes with git: git pull")
line((HERE / "prototype/interface/dist/index.html").is_file(), "pages of the website", "npm --prefix prototype/interface run build")
try:
    import torch
    gpu = torch.cuda.is_available()
    line(gpu, "graphics card" + (f": {torch.cuda.get_device_name(0)}" if gpu else ""), "the count works without it, but slower: INSTALL.md, step 3", needed=False)
except ImportError:
    pass

print("\nChatbot (only for the chat)")
try:
    place = json.loads((HERE / "chatbot/local.json").read_text(encoding="utf-8"))
    for key in ("program", "model"):
        line(Path(place[key]).is_file(), f"{key}: {place[key]}", "wrong path in chatbot/local.json", needed=False)
except (OSError, ValueError, KeyError):
    line(False, "chatbot/local.json", "INSTALL.md, part B", needed=False)

print("\nDatasets (only to train again)")
for name, wanted in dict(rf_broccoli_seedling_v1=768, rf_cabai_v3=335, rf_plug_tray_v9=155, rf_plant_trays_v1=841, kaggle_logiqs_plugs=450).items():
    d = DATA / name
    parts = ("Keria_1904", "Keria1904xml") if name.startswith("kaggle") else ("data.yaml", "train", "valid", "test")
    lost = [p for p in parts if not (d / p).exists()]
    n = pictures(d)
    line(not lost and n == wanted, f"{name}: {n} images", ("not found: " + ", ".join(lost) if lost else f"{wanted} expected") + ". INSTALL.md, part C", needed=False)
for name in ("v2/weights/yolo26n.pt", "v2/weights/yolo26n-seg.pt"):
    line((VISION / "modele" / name).is_file(), name, "INSTALL.md, part C", needed=False)

print(f"\n{missing} needed thing(s) missing." if missing else "\nReady: python prototype/server/server.py --simulated")
sys.exit(bool(missing))
