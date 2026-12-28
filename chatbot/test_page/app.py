"""A small page to test the chatbot alone, on the files of chatbot/test_data.

    python chatbot/test_page/app.py                    # opens http://127.0.0.1:8022
    python chatbot/test_page/app.py --port 9000 --no-browser

The files are read again at every question: change them in Excel, save, ask. The website and its orders are never touched.
Needs the language model (INSTALL.md, part B). Only this PC can open the page.
"""
import argparse
import sys
import threading
import time
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chat                                             # noqa: E402

DATA = HERE.parent / "test_data"
model = chat.Model()


@asynccontextmanager
async def life(app):
    yield
    model.stop()


app = FastAPI(title="Test of the chatbot", docs_url=None, redoc_url=None, lifespan=life)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    order: str | None = None                            # chosen by the person when several orders fit
    before: list[Any] | tuple[Any, ...] | None = None   # subject of the last question (can hold nested subjects for comparisons)
    talk: list[tuple[str, str]] = []                    # the last questions and answers


def read():
    try:
        return chat.read_folder(DATA)
    except chat.BadFile as e:
        raise HTTPException(422, str(e))


@app.get("/")
def page():
    return FileResponse(HERE / "page.html")


@app.get("/data")
def data():
    """What the page shows beside the chat: the files, and the questions with their expected answer."""
    read().close()                                      # says at once if a file has a mistake
    return {n: [r for _, r in chat.table(DATA / f"{n}.csv")] for n in ("commandes", "comptages", "notes", "questions") if (DATA / f"{n}.csv").exists()}


def _norm(v):
    return tuple(_norm(x) for x in v) if isinstance(v, (list, tuple)) else v


@app.post("/ask")
def ask(q: Question):
    con = read()
    try:
        if q.order:
            if not con.execute("SELECT 1 FROM orders WHERE id = ?", (q.order,)).fetchone():
                raise HTTPException(404, f"La commande {q.order} n’est plus dans commandes.csv.")
            subject, choices = ("order", q.order), []
        else:
            subject, choices = chat.find(con, q.question, q.before)
        if choices:
            chat.write_log({"question": q.question, "subject": "choices", "seconds": 0.0, "error": None})
            return dict(choices=choices)
        if subject[0] in ("direct", "clarify"):
            chat.write_log({"question": q.question, "subject": subject, "seconds": 0.0, "error": None})
            return dict(answer=subject[1], subject=subject, name=chat.subject_name(con, subject), facts=subject[1], seconds=0.0, unknown=[])
        try:
            text = chat.facts(con, subject)
        except ValueError:
            raise HTTPException(422, "Cette date n’existe pas.")
        name, start = chat.subject_name(con, subject), time.time()
    finally:
        con.close()
    try:
        answer = model.ask(q.question, text, q.talk[-3:] if _norm(subject) == _norm(q.before) else ())
    except (RuntimeError, OSError) as e:
        msg = str(e) if isinstance(e, RuntimeError) else "Le modèle n’a pas répondu. Posez la question encore une fois."
        chat.write_log({"question": q.question, "subject": subject, "seconds": round(time.time() - start, 2), "error": msg})
        raise HTTPException(503, msg)
    seconds = round(time.time() - start, 1)
    chat.write_log({"question": q.question, "subject": subject, "seconds": seconds, "error": None})
    return dict(answer=answer, subject=subject, name=name, facts=text, seconds=seconds,
                unknown=chat.unknown_numbers(answer, text, q.question, *[x for t in q.talk[-3:] for x in t]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8022)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not a.no_browser:
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{a.port}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
