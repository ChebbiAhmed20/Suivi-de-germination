"""python chatbot/test_chat.py    checks everything around the language model, without starting it (about a second)."""
import shutil
import sys
import tempfile
from pathlib import Path

import chat

FILES = chat.HERE / "test_data"


def broken(name, old, new, encoding="utf-8-sig"):
    """The message given when one file is changed."""
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(FILES, d, dirs_exist_ok=True)
        t = (Path(d) / name).read_text(encoding="utf-8-sig")
        assert old in t, old
        (Path(d) / name).write_text(t.replace(old, new, 1), encoding=encoding)
        try:
            return chat.read_folder(d)
        except chat.BadFile as e:
            return str(e)


def test_find():
    con = chat.read_folder(FILES)
    for q, want in {"Comment juges-tu ce mois ?": ("period", "2026-12"), "la commande 104 ?": ("order", "CMD-2026-104"), "CMD-2026-101": ("order", "CMD-2026-101"),
                    "la laitue du client E": ("order", "CMD-2026-107"), "Bilan de novembre": ("period", "2026-11"), "le 1er décembre": ("period", "2026-12-01"),
                    "la semaine dernière": ("period", "2026-W50"), "le mois dernier": ("period", "2026-11")}.items():
        assert chat.find(con, q) == (want, []), q
    assert chat.find(con, "tomate du Client C")[0] is None and len(chat.find(con, "tomate du Client C")[1]) == 3
    before = ("order", "CMD-2026-104")
    assert chat.find(con, "Et pourquoi ?", before)[0] == before
    assert chat.find(con, "Et ce mois ?", before)[0] == ("period", "2026-12")


def test_facts():
    con = chat.read_folder(FILES)
    month = chat.facts(con, ("period", "2026-12"))
    assert "Nombre de commandes : 9. Quantité atteinte : 6. Loin de la quantité : 2." in month and "1. Laitue pour Client E (CMD-2026-107)" in month
    assert "Trop peu semé" in chat.facts(con, ("order", "CMD-2026-107")) and "jamais comptée" in chat.facts(con, ("order", "CMD-2026-109"))
    assert "aucune donnée" in chat.facts(con, ("period", "2025-01"))


def test_numbers():
    assert chat.unknown_numbers("Il manque 1 570 plants le 5, soit 12,5 %", "1570 plants, 05/12") == ["12.5"]


def test_files_changed_by_excel():
    dates = broken("commandes.csv", "2026-12-01;2026-12-26", "01/12/2026;26/12/2026", "cp1252")
    assert chat.find(dates, "la commande 103")[0] == ("order", "CMD-2026-103")
    assert dates.execute("SELECT due_on FROM orders WHERE id = 'CMD-2026-103'").fetchone()[0] == "2026-12-26"


def test_mistakes_are_explained():
    for a, says in [(("comptages.csv", ";CMD-2026-107;", ";CMD-2026-999;"), "n’existe pas"), (("commandes.csv", "CMD-2026-096", "CMD-2026-095"), "deux fois"),
                    (("commandes.csv", ";440;520;", ";beaucoup;520;"), "nombre illisible"), (("notes.csv", "2026-12-14", "hier"), "date illisible"),
                    (("commandes.csv", "espece", "plante"), "colonne")]:
        got = broken(*a)
        assert isinstance(got, str) and says in got and a[0] in got, got


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok ", name)
