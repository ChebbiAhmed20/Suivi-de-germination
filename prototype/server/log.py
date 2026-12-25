"""The log ("journal"): what happened, and every error with a clear message, what to do, and a number to find it again.

    journal = log.Log("data/logs")
    journal.info("vision", "Photo comptée", order="CMD-2026-104")
    try: ...
    except Exception as e: journal.error("vision", e, scan="12-3")      # returns the line, with its number

One line of JSON per event, in <folder>/journal.jsonl. Old lines go to journal.1.jsonl, then .2: never more than about 5 MB.
Uses nothing but Python, so that the cart (Raspberry Pi) can use the same file later.
NEVER write a name, a phone number, an address, a password or the content of a form here: only numbers of orders and trays.
"""
import json
import logging
import re
import secrets
import sys
import threading
import time
import traceback
from collections import deque
from datetime import datetime
from pathlib import Path

SIZE, FILES = 1_000_000, 5
REPEAT = 60                                             # seconds: the same error again is counted, not written again
LEVELS = dict(info=0, warning=1, error=2)

# code, what the technical text looks like, message for a person, what to do. The first that fits wins.
KNOWN = [(code, re.compile(pattern, re.I), message, advice) for code, pattern, message, advice in [
    # the round
    ("TOURNEE-1", r"^no order is open", "Aucune commande n’est ouverte.", "Photographiez d’abord le code QR d’une commande."),
    ("TOURNEE-2", r"^unknown QR code", "Ce code QR n’est pas celui d’une commande.", "Imprimez de nouveau le code depuis la page de la commande."),
    ("TOURNEE-3", r"was delivered on", "Cette commande est déjà livrée : son code QR ne marche plus.", "Retirez ce code QR de la table."),
    ("TOURNEE-4", r"trays seen, \d+ expected", "Le nombre de plateaux n’est pas le bon.", "Ouvrez la commande : gardez cette tournée, corrigez-la ou écartez-la."),
    ("TOURNEE-5", r"^no tray after this position", "Aucun plateau après cette position.", "Choisissez un numéro de plateau plus petit."),
    # photos
    ("PHOTO-1", r"larger than \d+ MB", "Photo trop lourde.", "Baissez la qualité dans l’appareil photo du téléphone."),
    ("PHOTO-2", r"^not a (photo|JPG)", "Cette photo n’est pas lisible.", "Reprenez-la, au format JPG ou PNG."),
    ("PHOTO-3", r"^photo not found", "Le fichier de cette photo n’est plus sur le disque.", "Cherchez-le dans la dernière copie (backup.py --restore)."),
    ("PHOTO-4", r"^Client ?Disconnect|error parsing the body", "L’envoi a été coupé avant la fin.", "Vérifiez le Wi-Fi, puis renvoyez la photo."),
    # the vision
    ("VISION-1", r"^no tray found", "Aucun plateau trouvé dans la photo.", "Reprenez-la d’en haut, avec le plateau entier et sans reflet."),
    ("VISION-2", r"^(grid|cells?|only the outline|a row may|a column may)\b(?!.*not in the grid)", "Le plateau est vu, mais ses rangées ne sont pas sûres : il n’a pas été compté.", "Reprenez la photo d’en haut, sans rien sur les bords du plateau."),
    ("VISION-3", r"^several trays", "Plusieurs plateaux dans la photo : seul le plus grand a été compté.", "Prenez un plateau par photo."),
    ("VISION-7", r"^tray_incomplete", "Le plateau est coupé par le bord de la photo : les alvéoles coupées ne sont pas comptées.", "Reprenez la photo avec le plateau entier."),
    ("VISION-4", r"out of memory|OutOfMemory", "La carte graphique est pleine.", "Fermez le chatbot et les autres programmes qui l’utilisent, puis reprenez la photo."),
    ("VISION-5", r"FileNotFound.*\.pt\b", "Un modèle de vision manque.", "Lancez git pull, puis python check_install.py."),
    ("VISION-6", r"^this tray was not counted|^counted tray not found", "Ce plateau n’a pas été compté : il n’y a pas d’alvéole à corriger.", "Reprenez sa photo à la prochaine tournée."),
    # orders and forms
    ("COMMANDE-1", r"already delivered", "Cette commande est déjà livrée.", "Elle ne peut plus être changée."),
    ("COMMANDE-2", r"^sown after its first round", "La date de semis est après la première tournée de cette commande.", "Corrigez la date de semis."),
    ("SAISIE-1", r"^wrong field", "Une valeur manque ou n’est pas possible.", "Corrigez le champ indiqué et recommencez."),
    ("SAISIE-2", r"^write \d", "Cette période n’existe pas.", "Écrivez par exemple 2026-12-24, 2026-W52 ou 2026-12."),
    ("SAISIE-3", r"cell is not in the grid", "Cette alvéole n’existe pas dans ce plateau.", "Rechargez la page."),
    # access
    ("ACCES-1", r"^password needed", "Mot de passe faux.", "Demandez-le à la personne qui a démarré le serveur."),
    ("ACCES-2", r"^request from another website", "Une demande venue d’un autre site a été bloquée.", "Si c’était vous, ouvrez l’adresse du serveur directement."),
    ("ACCES-3", r"^too many", "Trop de demandes en même temps.", "Attendez une minute."),
    # backup, before the disk and the database: its messages speak about both
    ("COPIE-1", r"^backup:.*(no database|no copy)", "Rien à copier ou à restaurer dans ce dossier.", "Vérifiez le nom du dossier."),
    ("COPIE-2", r"^backup:.*damaged", "La copie de la base de données est abîmée : elle a été refusée.", "Essayez un autre disque. Les anciennes copies sont gardées."),
    ("COPIE-3", r"^backup:.*not empty", "Le dossier choisi n’est pas vide : rien n’a été changé.", "Donnez le nom d’un dossier nouveau."),
    ("COPIE-4", r"^backup:", "La copie de sécurité n’a pas pu être faite.", "Vérifiez que le disque de copie est branché et qu’il a de la place."),
    # database and disk
    ("BASE-1", r"another version of the format", "Cette base de données vient d’une autre version du programme.", "Ne la supprimez pas. Gardez-la et démarrez avec un dossier data vide."),
    ("BASE-2", r"database is locked", "La base de données est occupée par un autre programme.", "Fermez les programmes qui l’ouvrent (par exemple DB Browser) et recommencez."),
    ("BASE-3", r"malformed|not a database", "La base de données est abîmée.", "Arrêtez le serveur et remettez la dernière copie (backup.py --restore)."),
    ("DISQUE-1", r"disk is full|No space left|Errno 28|WinError 112", "Le disque est plein.", "Libérez de la place : rien ne peut être enregistré."),
    ("DISQUE-2", r"readonly database|PermissionError|WinError 5\b|unable to open database", "Le programme n’a pas le droit d’écrire dans son dossier.", "Vérifiez que le dossier data n’est pas en lecture seule."),
    # starting
    ("DEPART-1", r"Errno 10048|address already in use|Errno 98\b", "Cette adresse est déjà prise : un serveur tourne sans doute déjà.", "Fermez l’autre fenêtre, ou ajoutez --port 8001."),
    ("DEPART-2", r"ModuleNotFoundError", "Un paquet Python manque.", "Activez l’environnement, puis lancez pip install -r requirements.txt."),
    # the pages
    ("PAGE-1", r"dynamically imported module|ChunkLoad", "Une nouvelle version du site est arrivée.", "Rechargez la page."),
    ("PAGE-2", r"^no answer from the server", "Le serveur n’a pas répondu.", "Vérifiez qu’il est allumé et que l’appareil est sur le bon Wi-Fi."),
    ("PAGE-3", r"^page:", "Une page du site a eu une erreur.", "Rechargez la page. Si cela recommence, prévenez la personne qui s’occupe du programme."),
    ("INTROUVABLE", r"not found", "Introuvable.", "Il a peut-être été supprimé. Revenez à la page précédente."),
]]


def explain(text):
    """(code, message, what to do) of a technical text."""
    for code, pattern, message, advice in KNOWN:
        if pattern.search(text):
            return code, message, advice
    return "INCONNUE", "Une erreur que le programme ne connaît pas.", "Recommencez. Si cela revient, prévenez la personne qui s’occupe du programme."


class Log:
    def __init__(self, folder=None, show=True):
        """folder = None: only in memory. show = also in the window of the program."""
        self.path = Path(folder) / "journal.jsonl" if folder else None
        self.show, self.lock, self.last, self.seen = show, threading.RLock(), deque(maxlen=300), {}

    # writing ------------------------------------------------------------------------------
    def info(self, where, message, **about):
        return self.write("info", where, message=message, **about)

    def warning(self, where, what, **about):
        return self.problem("warning", where, what, **about)

    def error(self, where, what, **about):
        return self.problem("error", where, what, **about)

    def problem(self, level, where, what, trace=None, **about):
        """what = an exception, or a technical text such as the detail of an answer."""
        if isinstance(what, BaseException):
            text = f"{type(what).__name__}: {what}".rstrip(": ")
            trace = "".join(traceback.format_exception(what))[-6000:]
        else:
            text = str(what)
        code, message, advice = explain(f"backup: {text}" if where == "backup" else text)
        with self.lock:
            key, now = (level, where, code, text[:200], str(about.get("path"))), time.monotonic()
            old = self.seen.get(key)
            if old and now - old["at"] < REPEAT:        # a page that asks every 2 seconds must not fill the file
                old["again"] += 1
                return old["line"]
            if old and old["again"]:
                about["again"] = old["again"]
            line = self.write(level, where, code=code, message=message, advice=advice, detail=text[:1000], trace=trace, **about)
            if len(self.seen) > 500:
                self.seen.clear()
            self.seen[key] = dict(at=now, again=0, line=line)
            return line

    def write(self, level, where, **fields):
        """Never fails: a log that breaks the program is worse than no log."""
        line = dict(id=secrets.token_hex(3).upper(), at=datetime.now().astimezone().isoformat(timespec="seconds"), level=level, where=where,
                    **{k: v for k, v in fields.items() if v is not None})
        with self.lock:
            self.last.append(line)
            try:
                if self.path:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    self.turn()
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
            except OSError as e:
                line["not_saved"] = str(e)
        if self.show:
            self.print(line)
        return line

    def turn(self):
        """The file is large enough: it becomes journal.1, and the oldest disappears."""
        if self.path.exists() and self.path.stat().st_size > SIZE:
            old = [self.path.with_name(f"journal.{i}.jsonl") for i in range(1, FILES)]
            for a, b in zip(old[-2::-1], old[:0:-1]):
                if a.exists():
                    a.replace(b)
            self.path.replace(old[0])

    def print(self, line):
        about = " ".join(str(line[k]) for k in ("order", "scan", "method", "path", "status") if k in line)
        text = f"{line['at'][11:19]} {dict(info='     ', warning='ALERTE', error='ERREUR')[line['level']]} [{line['where']}] {line['message']}" + (f" ({about})" if about else "")
        if line["level"] != "info":
            text += f"\n         n° {line['id']}, {line['code']} : {line['advice']}\n         {line['detail'].splitlines()[0] if line['detail'] else ''}"
        if "not_saved" in line:
            text += f"\n         le journal n'a pas pu être écrit : {line['not_saved']}"
        try:
            print(text, file=sys.stderr if line["level"] == "error" else sys.stdout, flush=True)
        except (UnicodeEncodeError, OSError, ValueError):       # an old window without accents, or no window
            try:
                print(text.encode("ascii", "replace").decode(), flush=True)
            except (OSError, ValueError):
                pass

    # reading ------------------------------------------------------------------------------
    def read(self, level="info", limit=200, id=None):
        """The last lines, newest first. level = the least serious to show."""
        with self.lock:
            files = [self.path, *(self.path.with_name(f"journal.{i}.jsonl") for i in range(1, FILES))] if self.path else []
            out, known = [], set()
            # memory first: it also holds what a full disk refused
            sources = [reversed(self.last)] + [self.lines(p) for p in files]
            for source in sources:
                for x in source:
                    if x["id"] in known or LEVELS.get(x["level"], 2) < LEVELS[level] or id and x["id"] != id.upper():
                        continue
                    known.add(x["id"])
                    out.append(x)
                    if len(out) >= limit:
                        return out
        return out

    @staticmethod
    def lines(path):
        try:
            rows = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return
        for row in reversed(rows):
            try:
                x = json.loads(row)
                if isinstance(x, dict) and {"id", "at", "level", "where", "message"} <= x.keys():
                    yield x
            except ValueError:                          # a line cut by a power failure
                pass


class Handler(logging.Handler):
    """Brings the errors of the libraries (uvicorn and others) into the same log."""

    def __init__(self, journal, where="server"):
        super().__init__(logging.WARNING)
        self.journal, self.where = journal, where

    def emit(self, record):
        try:
            what = record.exc_info[1] if record.exc_info and record.exc_info[1] else record.getMessage()
            self.journal.problem("error" if record.levelno >= logging.ERROR else "warning", self.where, what)
        except Exception:
            self.handleError(record)


def catch_all(journal, where="start"):
    """Nothing dies in silence: an error that nobody caught, in the program or in one of its threads, is written too."""
    def main(kind, e, tb):
        if issubclass(kind, KeyboardInterrupt):
            return sys.__excepthook__(kind, e, tb)
        journal.error(where, e)
    sys.excepthook = main
    threading.excepthook = lambda a: a.exc_type is SystemExit or journal.error(a.thread.name if a.thread else where, a.exc_value)
