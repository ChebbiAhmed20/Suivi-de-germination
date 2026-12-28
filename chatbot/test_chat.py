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
                    "la 104": ("order", "CMD-2026-104"), "commande 95": ("order", "CMD-2026-095"),
                    "la laitue du client E": ("order", "CMD-2026-107"), "Bilan de novembre": ("period", "2026-11"), "le 1er décembre": ("period", "2026-12-01"),
                    "la semaine dernière": ("period", "2026-W50"), "le mois dernier": ("period", "2026-11"),
                    "bilan decembre": ("period", "2026-12"), "combien plants la 104": ("order", "CMD-2026-104")}.items():
        assert chat.find(con, q) == (want, []), q
    assert chat.find(con, "tomate du Client C")[0] is None and len(chat.find(con, "tomate du Client C")[1]) == 3
    assert chat.find(con, "104 plants")[0] != ("order", "CMD-2026-104")


def test_missing_and_duplicate_year_orders():
    con = chat.read_folder(FILES)
    subj, ch = chat.find(con, "la commande 999")
    assert subj[0] == "direct" and "n'existe pas" in subj[1].lower()
    # Add a second year with the same order number 104
    con.execute("INSERT INTO orders (id, qr_code, customer_id, crop_id, seed_source, quantity, seeds_planted, sown_on, expected_trays) "
                "VALUES ('CMD-2025-104', 'CMD-2025-104', 1, 1, 'nursery', 100, 120, '2025-12-01', 1)")
    subj, ch = chat.find(con, "la 104")
    assert subj is None and {c["id"] for c in ch} == {"CMD-2025-104", "CMD-2026-104"}


def test_greetings_help_offtopic_and_badly_worded():
    con = chat.read_folder(FILES)
    for q in ("Bonjour", "Salut !", "Aide", "Que sais-tu faire ?", "Quelle est la capitale de la France ?"):
        subj, ch = chat.find(con, q)
        assert subj is not None and subj[0] == "direct" and ch == [], (q, subj)
    # Badly worded real questions must still be answered, not rejected
    assert chat.find(con, "tomate ca va pas ?")[0][0] in ("history_species", "period")
    assert chat.find(con, "combien plants la 104")[0] == ("order", "CMD-2026-104")
    assert chat.find(con, "bilan decembre")[0] == ("period", "2026-12")


def test_unclear_and_typos():
    con = chat.read_folder(FILES)
    for q in ("?", "pourquoi ?", "dis-moi"):
        subj, ch = chat.find(con, q)
        assert subj is not None and subj[0] in ("direct", "clarify") and ch == [], (q, subj)
    for q, expected_word in [("où en est la tommatte ?", "tomate"), ("bilan du Cliient E", "Client E")]:
        subj, ch = chat.find(con, q)
        assert subj is not None and subj[0] == "clarify" and "Vouliez-vous dire" in subj[1] and expected_word in subj[1], (q, subj)


def test_compare_and_history():
    con = chat.read_folder(FILES)
    subj, _ = chat.find(con, "compare novembre et décembre")
    assert subj == ("compare_periods", ("2026-11", "2026-12")), subj
    text = chat.facts(con, subj)
    assert "Novembre 2026" in text and "Décembre 2026" in text, text

    subj, _ = chat.find(con, "compare la 104 et la 108")
    assert subj == ("compare_orders", ("CMD-2026-104", "CMD-2026-108")), subj
    text = chat.facts(con, subj)
    assert "CMD-2026-104" in text and "CMD-2026-108" in text, text

    subj, _ = chat.find(con, "historique de la tomate")
    assert subj == ("history_species", "tomate"), subj
    text = chat.facts(con, subj)
    assert "CMD-2026-096" in text and "CMD-2026-104" in text, text

    subj, _ = chat.find(con, "historique du Client C")
    assert subj == ("history_customer", "Client C"), subj
    text = chat.facts(con, subj)
    assert "CMD-2026-096" in text and "CMD-2026-099" in text, text


def test_followups():
    con = chat.read_folder(FILES)
    before = ("order", "CMD-2026-104")
    assert chat.find(con, "Et pourquoi ?", before)[0] == before
    assert chat.find(con, "Et ce mois ?", before)[0] == ("period", "2026-12")
    assert chat.find(con, "et la 105 ?", before)[0] == ("order", "CMD-2026-105")
    assert chat.find(con, "et le mois dernier ?", before)[0] == ("period", "2026-11")
    comp = ("compare_orders", ("CMD-2026-104", "CMD-2026-108"))
    assert chat.find(con, "et pourquoi ?", comp)[0] == comp
    assert chat.find(con, "et la 105 ?", comp)[0] == ("order", "CMD-2026-105")


def test_facts():
    con = chat.read_folder(FILES)
    month = chat.facts(con, ("period", "2026-12"))
    assert "Nombre de commandes : 9. Quantité atteinte : 6. Loin de la quantité : 2." in month and "1. Laitue pour Client E (CMD-2026-107)" in month
    assert "Trop peu semé" in month and "Levée faible" in month
    assert "Comparaison graines" in month and "93 %" in month and "67 %" in month
    assert "Trop peu semé" in chat.facts(con, ("order", "CMD-2026-107")) and "jamais comptée" in chat.facts(con, ("order", "CMD-2026-109"))
    assert "aucune donnée" in chat.facts(con, ("period", "2025-01"))


def test_numbers():
    assert chat.unknown_numbers("Il manque 1 570 plants le 5, soit 12,5 %", "1570 plants, 05/12") == ["12.5"]
    # Order IDs and dates must not validate quantities
    assert "104" in chat.unknown_numbers("Il manque 104 plants", "Tomate (CMD-2026-104) : 890 plants, le 14 décembre")
    assert "14" in chat.unknown_numbers("Il manque 14 plants", "Semée le 14 décembre (2026-12-14)")
    # French number words
    assert "25" in chat.unknown_numbers("Il manque vingt-cinq plants", "10 plants")
    assert "200" in chat.unknown_numbers("Il manque deux cents plants", "10 plants")
    # Valid order ID and date repeated verbatim in answer should not be flagged
    assert chat.unknown_numbers("CMD-2026-104 : il manque 193 plants le 14 décembre", "CMD-2026-104 : il manque 193 plants, 14 décembre") == []


def test_find_edge_cases():
    con = chat.read_folder(FILES)
    assert chat.find(con, "la semaine 49")[0] == ("period", "2026-W49")
    s_2025, _ = chat.find(con, "bilan 2025")
    assert s_2025[0] == "range" and s_2025[1][:2] == ("2025-01-01", "2025-12-31"), s_2025
    s_3m, _ = chat.find(con, "les 3 derniers mois")
    assert s_3m[0] == "range" and s_3m[1][0] == "2026-10-01", s_3m
    assert chat.find(con, "compare la tomate et la laitue")[0] == ("compare_species", ("tomate", "laitue"))
    assert chat.find(con, "compare le Client C et le Client A")[0] == ("compare_customers", ("Client C", "Client A"))
    assert chat.find(con, "Compare la 101, la 104 et la 108")[0] == ("compare_orders", ("CMD-2026-101", "CMD-2026-104", "CMD-2026-108"))
    assert chat.find(con, "bilan du client c en novembre")[0] == ("customer_period", ("Client C", "2026-11"))
    s_w1, _ = chat.find(con, "bilan de la 1ère semaine de décembre")
    assert s_w1[0] == "range" and s_w1[1][:2] == ("2026-12-01", "2026-12-07"), s_w1
    # Must not silently fall back to current month for unsupported period
    s_bad, _ = chat.find(con, "bilan du trimestre 2")
    assert s_bad != ("period", "2026-12"), s_bad


def test_app_memory():
    sys.path.insert(0, str(chat.HERE / "test_page"))
    import app as test_app
    from fastapi.testclient import TestClient

    seen = []

    class FakeModel:
        def ask(self, question, text, before=()):
            seen.append((question, list(before)))
            return "Réponse factice."

        def stop(self):
            pass

    orig = test_app.model
    test_app.model = FakeModel()
    try:
        client = TestClient(test_app.app)
        r1 = client.post("/ask", json={"question": "compare la 104 et la 108", "before": None, "talk": []})
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["subject"] == ["compare_orders", ["CMD-2026-104", "CMD-2026-108"]]

        r2 = client.post("/ask", json={"question": "et pourquoi ?", "before": d1["subject"], "talk": [["compare la 104 et la 108", d1["answer"]]]})
        assert r2.status_code == 200, r2.text
        assert len(seen) == 2 and seen[1][1] == [("compare la 104 et la 108", "Réponse factice.")], seen
    finally:
        test_app.model = orig


def test_logging():
    with tempfile.TemporaryDirectory() as d:
        log_path = Path(d) / "chatbot.jsonl"
        chat.write_log({"question": "la 104", "subject": ("order", "CMD-2026-104"), "seconds": 0.4, "error": None}, path=log_path)
        lines = log_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1 and "CMD-2026-104" in lines[0] and "0.4" in lines[0], lines
        chat.close_logs()


def test_context_budget():
    # Oldest history trimmed first; totals preserved when facts are huge
    talk = [("q1", "a1 " * 200), ("q2", "a2 " * 200), ("q3", "a3")]
    small_facts = "Total : 200 commandes, levée moyenne 88 %."
    trimmed_facts, trimmed_talk, partial = chat.fit_context(small_facts, talk, "pourquoi ?", max_chars=500)
    assert len(trimmed_talk) < len(talk) and trimmed_talk[-1] == ("q3", "a3"), trimmed_talk
    assert not partial

    huge_facts = "\n".join(["Décembre 2026. Nombre de commandes : 200. Taux de levée moyen : 88 %."] +
                           [f"Détail : Tomate pour Client {i} (CMD-2026-{i:03d}) : 100 plants." for i in range(1, 201)])
    trimmed_facts, trimmed_talk, partial = chat.fit_context(huge_facts, [], "bilan ?", max_chars=1500)
    assert partial and "partielle" in trimmed_facts.lower() and "Nombre de commandes : 200" in trimmed_facts, trimmed_facts
    assert len(trimmed_facts) <= 1500, len(trimmed_facts)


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
