"""Ask the chatbot one question from the command line. The page is easier: python chatbot/test_page/app.py

    python chatbot/ask.py "Comment juges-tu ce mois ?"                                       # the files of chatbot/test_data
    python chatbot/ask.py "Pourquoi manque-t-il des plants à la commande 104 ?" --facts      # also show what the model receives
    python chatbot/ask.py "Comment juges-tu ce mois ?" --data prototype/server/data/nursery.db    # your own orders, read only
"""
import argparse
import sys
from pathlib import Path

import chat

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--data", type=Path, default=chat.HERE / "test_data", help="a folder of files, or a database of the website")
    ap.add_argument("--facts", action="store_true")
    a = ap.parse_args()
    if not a.data.exists():
        raise SystemExit(f"Not found: {a.data}")
    try:
        con = chat.read_folder(a.data) if a.data.is_dir() else chat.read_database(a.data)
    except chat.BadFile as e:
        raise SystemExit(str(e))
    subject, choices = chat.find(con, a.question)
    if choices:
        raise SystemExit("Plusieurs commandes correspondent, précisez le numéro :\n" + "\n".join(f"  {c['id']}  {c['name']}" for c in choices))
    if subject[0] in ("direct", "clarify"):
        print(subject[1])
        raise SystemExit(0)
    text, model = chat.facts(con, subject), chat.Model()
    print(f"[{chat.subject_name(con, subject)}]")
    if a.facts:
        print(text, "\n---")
    try:
        answer = model.ask(a.question, text)
    except RuntimeError as e:
        raise SystemExit(str(e))
    finally:
        model.stop()
    print(answer)
    odd = chat.unknown_numbers(answer, text, a.question)
    if odd:
        print("À vérifier, absent des données : " + ", ".join(odd))
