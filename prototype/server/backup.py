"""Copy the database and the photos to another disk, and bring them back.

    python prototype/server/backup.py F:/backup                  # copy now
    python prototype/server/backup.py F:/backup --restore NEW    # put the last copy in the folder NEW, which must be empty

server.py --backup F:/backup does the copy alone, once a day. To keep it small: the database is kept for the last 7 copies,
and each photo is copied only once.
"""
import argparse
import re
import shutil
import sqlite3
from datetime import date
from pathlib import Path

import log

KEEP = 7
NAME = re.compile(r"nursery-\d{4}-\d\d-\d\d\.db")


def copies(folder):
    folder = Path(folder)
    return sorted(p for p in folder.iterdir() if NAME.fullmatch(p.name)) if folder.is_dir() else []


def copy_photos(source, target):
    for p in source.rglob("*"):
        to = target / p.relative_to(source)
        if p.is_file() and not (to.exists() and to.stat().st_size == p.stat().st_size):
            to.parent.mkdir(parents=True, exist_ok=True)
            part = to.with_name(to.name + ".part")          # a copy that is cut must not look finished
            shutil.copy2(p, part)
            part.replace(to)


def save(data, folder, day=None):
    """Works while the server runs. Returns the copy of the database."""
    data, folder = Path(data), Path(folder)
    if not (data / "nursery.db").exists():
        raise FileNotFoundError(f"no database in {data}")
    folder.mkdir(parents=True, exist_ok=True)
    out, part = folder / f"nursery-{day or date.today()}.db", folder / "nursery.db.part"
    part.unlink(missing_ok=True)
    a, b = sqlite3.connect(data / "nursery.db"), sqlite3.connect(part)
    try:
        a.backup(b)
        if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("the copy of the database is damaged")
    finally:
        a.close(), b.close()
    if (data / "photos").is_dir():
        copy_photos(data / "photos", folder / "photos")
    part.replace(out)                                       # last: a database in the folder means that its photos are there too
    for old in copies(folder)[:-KEEP]:
        old.unlink()
    return out


def restore(folder, data):
    folder, data = Path(folder), Path(data)
    if not copies(folder):
        raise FileNotFoundError(f"no copy in {folder}")
    if data.exists() and any(data.iterdir()):
        raise FileExistsError(f"{data} is not empty: nothing was changed")
    data.mkdir(parents=True, exist_ok=True)
    if (folder / "photos").is_dir():
        copy_photos(folder / "photos", data / "photos")
    shutil.copy2(copies(folder)[-1], data / "nursery.db")
    return copies(folder)[-1]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="where the copies are, on another disk")
    ap.add_argument("--restore", metavar="NEW", help="empty folder to fill with the last copy")
    a = ap.parse_args()
    data = Path(__file__).resolve().parent / "data"
    journal = log.Log(data / "logs")
    try:
        done = restore(a.folder, a.restore) if a.restore else save(data, a.folder)
    except Exception as e:
        journal.error("backup", e)
        raise SystemExit(1)
    journal.info("backup", f"{'Copie remise en place' if a.restore else 'Copie de sécurité faite'} : {done}")
