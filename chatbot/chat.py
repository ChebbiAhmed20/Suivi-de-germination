"""The chatbot, without any page: read the data, find what the question is about, ask the model, check its numbers.

    con = read_folder("chatbot/test_data")                    # or read_database("prototype/server/data/nursery.db")
    subject, choices = find(con, "Pourquoi manque-t-il des plants à la commande 104 ?")     # ("order", "CMD-2026-104"), []
    text = facts(con, subject)                                # the only thing the model knows
    answer = Model().ask("...", text)
    unknown_numbers(answer, text)                             # numbers that the model may have invented

The numbers come from prototype/server/reports.py, the same as the reports. The model only puts them into words.
"""
import csv
import json
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "prototype" / "server"))
import reports                                          # noqa: E402
import store                                            # noqa: E402

RULES = ("Tu aides le superviseur d'une pépinière. Réponds en français simple, en 2 à 4 phrases courtes, sans liste. Commence par la réponse. Utilise seulement les données ci-dessous : "
         "n'invente et ne calcule aucun chiffre. Si l'information demandée n'y est pas, réponds : « Je n'ai aucune donnée là-dessus. » "
         "Ne présente jamais une cause possible comme certaine. /no_think\n\nDonnées :\n")
IDLE = 300                                              # seconds without a question before the graphics card is freed
WORDS = dict(no_data="aucune donnée", growing="trop tôt pour juger", reached="quantité atteinte")


# ------------------------------------------------------------------ data
class BadFile(ValueError):
    """A mistake in a file, said so that a person can correct it."""


def table(path):
    """The lines of a CSV file, as Excel writes it: ; or , between the cells, accents in either way."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    lines = text.splitlines()
    sep = ";" if lines and ";" in lines[0] else ","
    for i, r in enumerate(csv.DictReader(lines, delimiter=sep), 2):
        r = {(k or "").strip(): (v or "").strip() if isinstance(v, str) or v is None else "" for k, v in r.items()}
        if any(r.values()):
            yield i, r


def read_folder(folder):
    """The three files of test_data, in a database in memory: exactly the format of the website, so the same calculations work."""
    folder, con = Path(folder), store.connect(":memory:", any_thread=True)
    where = ""

    def day(v):
        for f in ("%Y-%m-%d", "%d/%m/%Y"):              # Excel likes to rewrite the dates
            try:
                return datetime.strptime(v, f).date().isoformat()
            except ValueError:
                pass
        raise ValueError(f"date illisible « {v} », écrivez 2026-12-14")

    def number(v, name):
        try:
            return round(float(v.replace(",", ".").replace("\u202f", "").replace("\xa0", "").replace(" ", "")))
        except ValueError:
            raise ValueError(f"nombre illisible « {v} » dans la colonne {name}") from None

    maybe = lambda v, how, *a: how(v, *a) if v else None
    try:
        con.execute("INSERT INTO models (version) VALUES ('test')")
        where = "commandes.csv"
        for i, r in table(folder / "commandes.csv"):
            where = f"commandes.csv, ligne {i}"
            c = store.crop(con, r["espece"].lower())
            rate = maybe(r["levee_attendue_%"], number, "levee_attendue_%")
            con.execute("UPDATE crops SET expected_rate = ?, expected_days = ? WHERE id = ?", (rate and rate / 100, maybe(r["jours_attendus"], number, "jours_attendus"), c))
            con.execute("INSERT INTO orders (id, qr_code, customer_id, crop_id, seed_source, quantity, seeds_planted, sown_on, due_on, delivered_on,"
                        " delivered_quantity, score, closing_note, expected_trays) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
                        (r["commande"], r["commande"], store.customer(con, r["client"], "-"), c, "customer" if r["graines_de"].lower() == "client" else "nursery",
                         number(r["plants_commandes"], "plants_commandes"), maybe(r["graines_semees"], number, "graines_semees"), day(r["semee_le"]),
                         maybe(r["a_livrer_le"], day), maybe(r["livree_le"], day), maybe(r["plants_livres"], number, "plants_livres"),
                         maybe(r["score_sur_5"], number, "score_sur_5"), r["commentaire"] or None))
        where = "comptages.csv"
        for i, r in table(folder / "comptages.csv"):
            where = f"comptages.csv, ligne {i}"
            d = day(r["jour"])
            n = {k: number(r[k], k) for k in ("plateaux_vus", "plateaux_comptes", "levees", "vides", "douteuses")}
            if not 0 <= n["plateaux_comptes"] <= n["plateaux_vus"]:
                raise ValueError("plus de plateaux comptés que de plateaux vus")
            p = con.execute("INSERT INTO passes (order_id, day, started_at, status) VALUES (?,?,?,'ok')", (r["commande"], d, d)).lastrowid
            for k in range(n["plateaux_vus"]):          # the totals are put on the first tray: only their sum is used
                con.execute("INSERT INTO scans (id, pass_id, position, taken_at) VALUES (?,?,?,?)", (f"{p}-{k}", p, k + 1, d))
                got = k < n["plateaux_comptes"]
                v = (n["levees"], n["vides"], n["douteuses"]) if k == 0 else (0, 0, 0)
                con.execute("INSERT INTO results (scan_id, model_version, created_at, counted, sprouted, empty, unsure) VALUES (?,'test',?,?,?,?,?)",
                            (f"{p}-{k}", d, int(got), *(v if got else (None,) * 3)))
        where = "notes.csv"
        for i, r in table(folder / "notes.csv"):
            where = f"notes.csv, ligne {i}"
            store.add_note(con, r["texte"], day(r["jour"]), day(r["jour"]), order=r["commande"] or None)
        con.commit()
    except FileNotFoundError as e:
        raise BadFile(f"Fichier introuvable : {Path(e.filename).name}") from e
    except KeyError as e:
        raise BadFile(f"{where} : la colonne {e} manque. Ne changez pas la première ligne.") from e
    except sqlite3.IntegrityError as e:
        raise BadFile(f"{where} : " + ("cette commande n’existe pas dans commandes.csv" if "FOREIGN" in str(e) else "cette commande est écrite deux fois" if "UNIQUE" in str(e)
                                       else "une valeur est impossible ou manque")) from e
    except ValueError as e:
        raise BadFile(f"{where} : {e}") from e
    return con


def read_database(path):
    """The orders of the website. Read only: the chat changes nothing."""
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


# ------------------------------------------------------------------ what is the question about?
def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)).replace("’", "'")


def today(con):
    """The last day with a count: "this month" is the month of this day, also in files that are not recent."""
    d = con.execute("SELECT MAX(day) FROM passes").fetchone()[0]
    return date.fromisoformat(d) if d else date.today()


def find(con, question, before=None):
    """Returns (subject, choices). Subject = ("order", id) or ("period", "2026-12"). When several orders fit,
    subject is None and choices holds them: the person says which one. before = subject of the last question."""
    q, now = plain(question), today(con)
    orders = con.execute(reports.ORDER + " ORDER BY o.id DESC").fetchall()
    said = lambda name: re.search(rf"\b{re.escape(plain(name))}(s|x)?\b", q)
    for o in orders:
        if plain(o["id"]) in q or re.search(rf"\b(commande|numero|n°|no)\s*{o['id'][-3:]}\b", q):
            return ("order", o["id"]), []
    if any(said(o["customer_name"]) for o in orders):
        fit = [o for o in orders if said(o["customer_name"])]
        fit = [o for o in fit if said(o["species"])] or fit
        if len(fit) == 1:
            return ("order", fit[0]["id"]), []
        return None, [dict(id=o["id"], name=f"{o['species'].capitalize()} pour {o['customer_name']}, semée le {reports.say_date(o['sown_on'])}",
                           delivered=bool(o["delivered_on"])) for o in fit]
    months = [plain(m) for m in reports.MONTHS]
    m = re.search(rf"(?:\b(\d{{1,2}}|1er)\s+)?\b({'|'.join(months)})\b(?:\s+(\d{{4}}))?", q)
    if m:
        n = months.index(m[2]) + 1
        year = int(m[3]) if m[3] else now.year - (n > now.month)
        return ("period", f"{year}-{n:02}" + (f"-{int(m[1].replace('er', '')):02}" if m[1] else "")), []
    if "semaine" in q:
        d = now - timedelta(7 * ("derniere" in q or "passee" in q))
        return ("period", "{}-W{:02}".format(*d.isocalendar())), []
    if re.search(r"aujourd'hui|\bhier\b", q):
        return ("period", str(now - timedelta("hier" in q))), []
    if before and not re.search(r"\bmois\b|\bcommandes\b|\bespeces?\b|\bensemble\b", q) and not any(said(o["species"]) for o in orders):
        return before, []                               # "et pourquoi ?" goes on with the same subject
    d = now.replace(day=1) - timedelta("mois" in q and ("dernier" in q or "passe" in q))
    return ("period", str(d)[:7]), []


def subject_name(con, subject):
    kind, what = subject
    if kind == "order":
        o = con.execute(reports.ORDER + " WHERE o.id = ?", (what,)).fetchone()
        return f"{o['species'].capitalize()} pour {o['customer_name']} ({what})"
    a, b, k = reports.bounds(what)
    return f"{reports.MONTHS[a.month - 1].capitalize()} {a.year}" if k == "month" else f"Semaine du {reports.say_date(str(a))}" if k == "week" else f"Journée du {reports.say_date(str(a))}"


# ------------------------------------------------------------------ what the model receives
def rate(v):
    return "inconnue" if v is None else reports.say_rate(v)


def one_line(l):
    count = "jamais comptée." if l["plants"] is None else f"{l['plants']} levées, {l['empty']} vides, {l['unsure']} douteuses, taux de levée {rate(l['rate'])}."
    result = WORDS.get(l["level"]) or f"il manque {l['missing']} plants"
    return (f"{reports.name(l)} ({l['order_id']}) : {l['quantity']} plants commandés, {l['seeds_planted'] or 'nombre inconnu de'} graines semées, {count}"
            f" Résultat : {result}. {l['reason'] or ''}").strip()


def facts(con, subject):
    """The report as short lines: a small model reads them better than JSON. The hard part, what matters most, is already said."""
    kind, what = subject
    now = today(con)
    if kind == "order":
        r = reports.order_report(con, what, now)
        l = r["line"]
        out = [one_line(l), f"Graines fournies par {'le client' if l['seed_source'] == 'customer' else 'la pépinière'}. Levée attendue pour cette espèce : {rate(l['expected_rate'])}.", f"Aujourd'hui : le {reports.say_date(str(now))}."]
        if l["judged"] and l["expected_rate"] and l["rate"] is not None:
            out.append("La levée est normale." if l["rate"] >= reports.LATE * l["expected_rate"] else "La levée est trop faible.")
        if l["reason"]:
            out.append("Cause la plus probable du manque : " + l["reason"])
        out += [f"{s['name']} : le {reports.say_date(s['day'])}, {'jour du semis' if not s['age_days'] else str(s['age_days']) + ' jours après le semis'}." for s in r["steps"]]
        days = con.execute("SELECT day, plants, rate FROM order_days WHERE order_id = ? AND plants IS NOT NULL ORDER BY day", (what,)).fetchall()
        if days:
            out.append("Comptages : " + ", ".join(f"{reports.say_date(d['day'])} {d['plants']} plants ({rate(d['rate'])})" for d in days[::max(1, -(-len(days) // 8))] + days[-1:]) + ".")
        if l["score"]:
            out.append(f"Score donné par le superviseur : {l['score']} sur 5.")
        comment = con.execute("SELECT closing_note FROM orders WHERE id = ?", (what,)).fetchone()[0]
        out += ["Commentaire à la livraison : " + comment] if comment else []
        says = [s for s in r["conclusions"] if s != l["reason"]]
    else:
        r = reports.period_report(con, what, now)
        t = r["totals"]
        if not t["orders"]:
            return f"{subject_name(con, subject)} : aucune commande et aucune donnée."
        out = [f"{subject_name(con, subject)}. Nombre de commandes : {t['orders']}. Quantité atteinte : {t['reached']}. Loin de la quantité : {t['short']}. "
               f"Trop tôt pour juger : {t['growing']}. Sans donnée : {t['no_data']}. Taux de levée moyen : {rate(t['rate'])}."]
        if r["act"]:
            out.append("Commandes à surveiller, la plus grave en premier : " + " ; ".join(
                f"{i}. {reports.name(l)} ({l['order_id']}), il manque {l['missing']} plants sur {l['quantity']}" for i, l in enumerate(r["act"], 1)) + ".")
        else:
            out.append("Aucune commande jugée n'est loin de sa quantité.")
        out += ["Détail : " + one_line(l) for l in r["orders"]]
        out += [f"Espèce {s['name']} : taux de levée {rate(s['rate'])}, attendu {rate(s['expected_rate'])}." for s in r["species"]]
        gaps = [(s["rate"] - s["expected_rate"], s["name"]) for s in r["species"] if s["rate"] is not None and s["expected_rate"]]
        if len(gaps) > 1:
            out.append(f"Espèce la plus loin de son taux attendu : {min(gaps)[1]}. La plus proche ou au-dessus : {max(gaps)[1]}.")
        says = r["conclusions"]
    compared = [s for s in says if "graines du client" in s or "graines de la pépinière" in s]
    out += [s for s in says if s not in compared] + ["Les graines du client sont-elles meilleures ou moins bonnes que celles de la pépinière ? " + s for s in compared]
    out += [f"Note du {reports.say_date(n['day'])}{', ' + n['order_id'] if n['order_id'] else ', tournée'} : {n['text']}" for n in r["notes"]]
    if r["no_data_days"]:
        out.append("Jours sans aucune donnée : " + ", ".join(map(reports.say_date, r["no_data_days"])) + ".")
    out.append("La température, l'humidité et l'arrosage ne sont pas mesurés : aucune donnée.")
    return "\n".join(out)


def unknown_numbers(answer, *known):
    """Numbers of the answer that were not in the data: calculated or invented by the model."""
    def numbers(text):
        text = re.sub(r"(?<=\d)[ \u202f\xa0](?=\d{3}\b)", "", text)
        return [f"{float(n.replace(',', '.')):g}" for n in re.findall(r"\d+(?:[.,]\d+)?", text)]
    have = {n for k in known for n in numbers(k)}
    return list(dict.fromkeys(n for n in numbers(answer) if n not in have))


# ------------------------------------------------------------------ the model
class Model:
    """The language model, in its own program. Started at the first question; frees the graphics card after a pause."""

    def __init__(self):
        self.run, self.port, self.one = None, None, threading.Lock()

    def start(self):
        if self.run and self.run.poll() is None:
            return
        try:
            place = json.loads((HERE / "local.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise RuntimeError("Le fichier chatbot/local.json manque : il dit où est le modèle. Voir INSTALL.md, partie B.") from None
        for file in (place["program"], place["model"]):
            if not Path(file).is_file():
                raise RuntimeError(f"Introuvable : {file}. Corrigez chatbot/local.json.")
        with socket.socket() as s:                      # a free port
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.run = subprocess.Popen([place["program"], "-m", place["model"], "-ngl", "99", "-c", "8192", "-np", "1", "--host", "127.0.0.1", "--port", str(self.port),
                                     "--sleep-idle-seconds", str(IDLE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(180):
            if self.run.poll() is not None:
                raise RuntimeError("Le modèle n’a pas démarré. La carte graphique est peut-être déjà pleine.")
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2)
                return
            except OSError:
                time.sleep(.5)
        self.stop()
        raise RuntimeError("Le modèle met trop de temps à démarrer.")

    def ask(self, question, text, before=()):
        """before = earlier (question, answer) on the same subject."""
        talk = [m for q, a in before for m in (dict(role="user", content=q), dict(role="assistant", content=a))]
        body = dict(messages=[dict(role="system", content=RULES + text), *talk, dict(role="user", content=question)], temperature=.2, max_tokens=400)
        with self.one:
            self.start()
            r = urllib.request.Request(f"http://127.0.0.1:{self.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=180) as a:
                got = json.load(a)["choices"][0]["message"]["content"]
        return re.sub(r"<think>.*?</think>", "", got, flags=re.S).strip()

    def stop(self):
        if self.run and self.run.poll() is None:
            self.run.terminate()
            self.run.wait(15)
        self.run = None
