"""The chatbot, without any page: read the data, find what the question is about, ask the model, check its numbers.

    con = read_folder("chatbot/test_data")                    # or read_database("prototype/server/data/nursery.db")
    subject, choices = find(con, "Pourquoi manque-t-il des plants à la commande 104 ?")     # ("order", "CMD-2026-104"), []
    text = facts(con, subject)                                # the only thing the model knows
    answer = Model().ask("...", text)
    unknown_numbers(answer, text)                             # numbers that the model may have invented

The numbers come from prototype/server/reports.py, the same as the reports. The model only puts them into words.
"""
import calendar
import csv
import difflib
import json
import logging
import logging.handlers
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
MAX_CONTEXT_CHARS = 18000                               # ~6000 tokens, leaving room for RULES + 400-token answer inside 8192
LOG_FILE = HERE / "logs" / "chatbot.jsonl"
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


def _order_matches(orders, num_str):
    padded = f"{int(num_str):03d}"
    return [o for o in orders if o["id"].split("-")[-1] == padded or o["id"].endswith(f"-{num_str}")]


def _extract_periods(q, now):
    """Extract all period references in order of appearance: (pos, kind, value).
    Returns (periods_list, unsupported_reason_or_None).
    """
    months = [plain(m) for m in reports.MONTHS]
    month_pat = "|".join(months)
    found = []
    consumed_spans = []

    # 1. Ordinal week of a month: "1ère semaine de décembre", "2e semaine de novembre"
    for m in re.finditer(rf"\b(1ere?|premiere|2e|2eme|deuxieme|3e|3eme|troisieme|4e|4eme|quatrieme|derniere)\s+semaine\s+(?:de|d')\s*({month_pat})\b(?:\s+(\d{{4}}))?", q):
        consumed_spans.append((m.start(), m.end()))
        n = months.index(m[2]) + 1
        year = int(m[3]) if m[3] else now.year - (n > now.month)
        last_day = calendar.monthrange(year, n)[1]
        ord_txt = m[1]
        if ord_txt.startswith(("1", "prem")):
            d1, d2, label = 1, 7, f"1ère semaine de {reports.MONTHS[n - 1]} {year}"
        elif ord_txt.startswith(("2", "deux")):
            d1, d2, label = 8, 14, f"2e semaine de {reports.MONTHS[n - 1]} {year}"
        elif ord_txt.startswith(("3", "trois")):
            d1, d2, label = 15, 21, f"3e semaine de {reports.MONTHS[n - 1]} {year}"
        elif ord_txt.startswith(("4", "quat")):
            d1, d2, label = 22, min(28, last_day), f"4e semaine de {reports.MONTHS[n - 1]} {year}"
        else:
            d1, d2, label = max(1, last_day - 6), last_day, f"dernière semaine de {reports.MONTHS[n - 1]} {year}"
        found.append((m.start(), "range", (f"{year}-{n:02}-{d1:02}", f"{year}-{n:02}-{d2:02}", label)))

    # 2. Specific ISO week number: "la semaine 49", "semaine 49 2026"
    for m in re.finditer(r"\bsemaine\s+(\d{1,2})\b(?:\s+(\d{4}))?", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        consumed_spans.append((m.start(), m.end()))
        w = int(m[1])
        year = int(m[2]) if m[2] else now.year - (w > now.isocalendar()[1])
        try:
            date.fromisocalendar(year, w, 1)
        except ValueError:
            return [], f"La semaine {w} n'existe pas pour l'année {year}."
        found.append((m.start(), "period", f"{year}-W{w:02}"))

    # 3. "les N derniers mois"
    for m in re.finditer(r"\bles\s+(\d{1,2})\s+derniers?\s+mois\b", q):
        consumed_spans.append((m.start(), m.end()))
        k = int(m[1])
        if k < 1 or k > 24:
            return [], "Je peux couvrir entre 1 et 24 derniers mois."
        y, mo = now.year, now.month
        for _ in range(k - 1):
            mo -= 1
            if mo == 0:
                mo, y = 12, y - 1
        end_day = calendar.monthrange(now.year, now.month)[1]
        found.append((m.start(), "range", (f"{y}-{mo:02}-01", f"{now.year}-{now.month:02}-{end_day:02}", f"Les {k} derniers mois")))

    # 4. Named months / days: "novembre", "1er décembre", "janvier 2025"
    for m in re.finditer(rf"(?:\b(\d{{1,2}}|1er)\s+)?\b({month_pat})\b(?:\s+(\d{{4}}))?", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        consumed_spans.append((m.start(), m.end()))
        n = months.index(m[2]) + 1
        year = int(m[3]) if m[3] else now.year - (n > now.month)
        p = f"{year}-{n:02}" + (f"-{int(m[1].replace('er', '')):02}" if m[1] else "")
        found.append((m.start(), "period", p))

    # 5. Relative month / week / day
    for m in re.finditer(r"\bmois\s+(dernier|passe)\b", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        consumed_spans.append((m.start(), m.end()))
        d = now.replace(day=1) - timedelta(1)
        found.append((m.start(), "period", str(d)[:7]))
    for m in re.finditer(r"\bce\s+mois(?:-ci)?\b", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        consumed_spans.append((m.start(), m.end()))
        found.append((m.start(), "period", str(now)[:7]))
    for m in re.finditer(r"\b(?:cette\s+)?semaine(?:\s+(derniere|passee))?\b", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        consumed_spans.append((m.start(), m.end()))
        d = now - timedelta(7 * bool(m[1]))
        found.append((m.start(), "period", "{}-W{:02}".format(*d.isocalendar())))
    for m in re.finditer(r"\b(aujourd'hui|hier)\b", q):
        consumed_spans.append((m.start(), m.end()))
        found.append((m.start(), "period", str(now - timedelta(m[1] == "hier"))))

    # 6. Full year: "bilan 2025", "année 2026"
    for m in re.finditer(r"\b(?:bilan|annee|sur|en)\s+(\d{4})\b", q):
        if any(s <= m.start() < e for s, e in consumed_spans):
            continue
        y = int(m[1])
        found.append((m.start(), "range", (f"{y}-01-01", f"{y}-12-31", f"Année {y}")))

    # 7. Unsupported explicit period words (e.g. trimestre, semestre, quinquennat)
    if not found and re.search(r"\b(trimestre|semestre|decennie|ans|annees)\b", q):
        return [], "Cette période n'est pas prise en charge. Précisez un jour, une semaine (ex. semaine 49), un mois ou une année."

    found.sort(key=lambda x: x[0])
    out = []
    for _, k, v in found:
        if (k, v) not in out:
            out.append((k, v))
    return out, None


_STOPWORDS = set(
    "alors apres arbre arrosage attendue attendus aujourd avec avoir bilan bonjour bonsoir cause combien comment "
    "commande commandes compare comparer comparaison contre coucou dans depuis dernier derniere deux difference "
    "donc donne donnees douteuse douteuses elle elles encore ensemble entre espece especes etait etaient evolution "
    "faire fais faut graine graines hello hier historique humidite ils elles jamais jour jours juge juges laitue "
    "lequel laquelle lesquelles lesquels levee levees livre livree livres mais manque manquent meilleur meilleures "
    "moins mois nombre note notes notre nous numero orders passe passee pendant pepiniere petit petite peut "
    "plante plantes plant plateau plateaux plus plusieurs poivron pourquoi pour premier premiere pres proche "
    "quand quel quelle quelles quels question questions rapport rapports retard salut sans semaine seme semee semees "
    "sont sous suivie suivre surveiller temperature temps tomate toutes tout trop vide vides voir voulez".split()
)


def _find_orders(q, orders):
    """Find explicit order references (CMD-YYYY-NNN or 'la 104', 'commande 95'). Returns (subject, choices) or None."""
    order_hits, cmd_spans = [], []
    for m in re.finditer(r"\bcmd-\d{4}-\d{1,4}\b", q):
        oid = m.group(0).upper()
        cmd_spans.append((m.start(), m.end()))
        matched = [o for o in orders if o["id"] == oid]
        if not matched:
            return ("direct", f"Cette commande ({oid}) n'existe pas."), []
        order_hits.append((m.start(), matched))
    for m in re.finditer(r"\b(?:commande|numero|n°|no|la)\s*#?(\d{1,4})\b", q):
        if any(s <= m.start() < e for s, e in cmd_spans):
            continue
        matches = _order_matches(orders, m.group(1))
        if not matches:
            return ("direct", f"Cette commande (n° {m.group(1)}) n'existe pas."), []
        order_hits.append((m.start(), matches))
    if not order_hits:
        return None
    if len(order_hits) >= 2:
        unique_ids = []
        for _, ms in order_hits:
            if len(ms) == 1 and ms[0]["id"] not in unique_ids:
                unique_ids.append(ms[0]["id"])
        if len(unique_ids) >= 2:
            return ("compare_orders", tuple(unique_ids)), []
    _, matches = order_hits[0]
    if len(matches) == 1:
        return ("order", matches[0]["id"]), []
    return None, [dict(id=o["id"], name=f"{o['species'].capitalize()} pour {o['customer_name']}, semée le {reports.say_date(o['sown_on'])}",
                       delivered=bool(o["delivered_on"])) for o in matches]


def _find_periods(q, now):
    """Find period or 2-period comparison. Returns (periods_list, direct_subject_or_None)."""
    periods, err = _extract_periods(q, now)
    if err:
        return [], ("direct", err)
    is_compare = bool(re.search(r"\b(compar\w*|difference|entre|contre|par rapport)\b", q))
    if len(periods) >= 2 and all(k == "period" for k, _ in periods[:2]) and (is_compare or re.search(r"\bet\b", q)):
        return periods, ("compare_periods", (periods[0][1], periods[1][1]))
    return periods, None


def _find_customer_species(q, orders, periods):
    """Match customers and/or species (comparisons, customer+period, histories, choices)."""
    said = lambda name: re.search(rf"\b{re.escape(plain(name))}(s|x)?\b", q)
    is_compare = bool(re.search(r"\b(compar\w*|difference|entre|contre|par rapport)\b", q))
    is_history = bool(re.search(r"\b(historique|evolution|depuis|toutes les commandes|parcours)\b", q))
    matched_customers = sorted({o["customer_name"] for o in orders if said(o["customer_name"])}, key=lambda c: q.find(plain(c)))
    matched_species = sorted({o["species"] for o in orders if said(o["species"])}, key=lambda s: q.find(plain(s)))

    if is_compare and len(matched_customers) >= 2:
        return ("compare_customers", tuple(matched_customers[:2])), []
    if is_compare and len(matched_species) >= 2:
        return ("compare_species", tuple(matched_species[:2])), []

    if matched_customers:
        cname = matched_customers[0]
        if len(periods) == 1 and periods[0][0] == "period":
            return ("customer_period", (cname, periods[0][1])), []
        if is_history and not matched_species:
            return ("history_customer", cname), []
        fit = [o for o in orders if o["customer_name"] == cname]
        if matched_species:
            fit = [o for o in fit if o["species"] in matched_species] or fit
        if len(fit) == 1:
            return ("order", fit[0]["id"]), []
        if is_history:
            return ("history_customer", cname), []
        return None, [dict(id=o["id"], name=f"{o['species'].capitalize()} pour {o['customer_name']}, semée le {reports.say_date(o['sown_on'])}",
                           delivered=bool(o["delivered_on"])) for o in fit]

    if matched_species and not re.search(r"\b(mois|semaine|quelle espece|especes)\b", q):
        return ("history_species", matched_species[0]), []
    return None


def _find_followup(q, before):
    """Continue on the previous subject if the question is a short follow-up."""
    if before and before[0] not in ("direct", "clarify") and not re.search(r"\b(mois|commandes|especes|ensemble)\b", q):
        if re.search(r"\b(pourquoi|comment|note|notes|detail|details|graines?|lev[eé]e?|plants?|et\b)\b", q):
            return before, []
    return None


def _find_fallback(q, now, orders):
    """Handle greetings, help, typo suggestions, general current-month fallback, unclear, and off-topic."""
    if re.search(r"^(bonjour|salut|bonsoir|coucou|hello)\b", q) and len(q.split()) <= 5:
        return ("direct", "Bonjour ! Posez-moi une question sur une commande (ex. « la 104 »), un client, une espèce, ou une période (ex. « ce mois », « novembre »)."), []
    if re.search(r"\b(aide|help|que sais-tu faire|que peux-tu faire|comment ca marche)\b", q):
        return ("direct", "Je peux analyser une commande (« la 104 »), faire le bilan d'un jour, d'une semaine ou d'un mois, comparer deux commandes, deux mois, deux espèces ou deux clients, et tracer l'historique."), []

    all_species = sorted({o["species"] for o in orders})
    all_customers = sorted({o["customer_name"] for o in orders})
    cm = re.search(r"\bcli\w*\s+([a-z0-9]{1,20})\b", q)
    if cm:
        hit = difflib.get_close_matches(f"client {cm.group(1)}", [plain(c) for c in all_customers], n=1, cutoff=0.72)
        if hit:
            real = next(c for c in all_customers if plain(c) == hit[0])
            return ("clarify", f"Vouliez-vous dire « {real} » ?"), []
    for w in re.findall(r"[a-z]{4,}", q):
        if w in _STOPWORDS:
            continue
        for pool in (all_species, all_customers):
            hit = difflib.get_close_matches(w, [plain(x) for x in pool], n=1, cutoff=0.75)
            if hit:
                real = next(x for x in pool if plain(x) == hit[0])
                return ("clarify", f"Vouliez-vous dire « {real} » ?"), []

    if re.search(r"\b(mois|bilan|resume|commandes?|especes?|graines?|surveiller|probleme|retard|temperature|humidite|arrosage|ensemble|levee|plants?|plateaux?)\b", q):
        return ("period", str(now)[:7]), []
    if len(q.split()) <= 3 or re.search(r"^(pourquoi|comment|quoi|et|dis-moi)\b", q):
        return ("clarify", "Votre question est imprécise. Précisez une commande (ex. « la 104 »), une espèce, un client ou une période (ex. « ce mois »)."), []
    return ("direct", "Je réponds uniquement aux questions sur le suivi de germination de la pépinière (commandes, espèces, clients, bilans)."), []


def find(con, question, before=None):
    """Returns (subject, choices)."""
    q, now = plain(question).strip(), today(con)
    if not q or re.fullmatch(r"[?!.,;:\s]+", q):
        return ("clarify", "Votre question est vide ou incompréhensible. Précisez une commande (ex. « la 104 »), une espèce, un client ou une période."), []

    orders = con.execute(reports.ORDER + " ORDER BY o.id DESC").fetchall()
    if isinstance(before, list):
        before = tuple(tuple(x) if isinstance(x, list) else x for x in before)

    hit = _find_orders(q, orders)
    if hit is not None:
        return hit

    periods, period_subj = _find_periods(q, now)
    if period_subj is not None:
        return period_subj, []

    cs = _find_customer_species(q, orders, periods)
    if cs is not None:
        return cs

    if len(periods) == 1:
        return periods[0], []

    fu = _find_followup(q, before)
    if fu is not None:
        return fu

    return _find_fallback(q, now, orders)


def subject_name(con, subject):
    kind, what = subject
    if kind == "order":
        o = con.execute(reports.ORDER + " WHERE o.id = ?", (what,)).fetchone()
        return f"{o['species'].capitalize()} pour {o['customer_name']} ({what})"
    if kind == "compare_orders":
        return "Comparaison " + ", ".join(what)
    if kind == "compare_periods":
        return f"Comparaison {subject_name(con, ('period', what[0]))} et {subject_name(con, ('period', what[1]))}"
    if kind == "compare_species":
        return f"Comparaison {what[0]} et {what[1]}"
    if kind == "compare_customers":
        return f"Comparaison {what[0]} et {what[1]}"
    if kind == "customer_period":
        return f"{what[0]} — {subject_name(con, ('period', what[1]))}"
    if kind == "range":
        return what[2]
    if kind in ("history_species", "history_customer"):
        return f"Historique : {what}"
    if kind in ("direct", "clarify"):
        return "Assistant"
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


def _seed_comparison_line(con, now_orders, end_day, history_orders=None):
    """Compute a crystal-clear, server-side comparison between customer and nursery seeds (same species)."""
    if history_orders is None:
        history_orders = reports.lines(con, end_day)
    known = [l for l in history_orders if l["judged"] and l["rate"] is not None]
    lines_out = []
    for s in sorted({l["species"] for l in now_orders}):
        cust = [l for l in known if l["species"] == s and l["seed_source"] == "customer"]
        nurs = [l for l in known if l["species"] == s and l["seed_source"] == "nursery"]
        if not cust or not nurs:
            continue
        rc, rn = reports.average(cust), reports.average(nurs)
        verdict = (
            "graines du client meilleures" if rc - rn >= reports.GAP else
            "graines de la pépinière meilleures" if rn - rc >= reports.GAP else
            "pas de différence nette"
        )
        enough = len(cust) >= reports.ENOUGH and len(nurs) >= reports.ENOUGH
        sample = (f"({len(cust)} commandes client, {len(nurs)} pépinière)" if enough
                  else f"(trop peu de commandes pour conclure : {len(cust)} client, {len(nurs)} pépinière)")
        lines_out.append(f"Comparaison graines client contre pépinière ({s}) : client {rate(rc)}, pépinière {rate(rn)} — {verdict} {sample}.")
    return lines_out


def _order_facts(con, oid, now):
    r = reports.order_report(con, oid, now)
    l = r["line"]
    out = [one_line(l), f"Graines fournies par {'le client' if l['seed_source'] == 'customer' else 'la pépinière'}. Levée attendue pour cette espèce : {rate(l['expected_rate'])}.", f"Aujourd'hui : le {reports.say_date(str(now))}."]
    if l["judged"] and l["expected_rate"] and l["rate"] is not None:
        out.append("La levée est normale." if l["rate"] >= reports.LATE * l["expected_rate"] else "La levée est trop faible.")
    if l["reason"]:
        out.append("Cause la plus probable du manque : " + l["reason"])
    out += [f"{s['name']} : le {reports.say_date(s['day'])}, {'jour du semis' if not s['age_days'] else str(s['age_days']) + ' jours après le semis'}." for s in r["steps"]]
    days = con.execute("SELECT day, plants, rate FROM order_days WHERE order_id = ? AND plants IS NOT NULL ORDER BY day", (oid,)).fetchall()
    if days:
        out.append("Comptages : " + ", ".join(f"{reports.say_date(d['day'])} {d['plants']} plants ({rate(d['rate'])})" for d in days[::max(1, -(-len(days) // 8))] + days[-1:]) + ".")
    if l["score"]:
        out.append(f"Score donné par le superviseur : {l['score']} sur 5.")
    comment = con.execute("SELECT closing_note FROM orders WHERE id = ?", (oid,)).fetchone()[0]
    out += ["Commentaire à la livraison : " + comment] if comment else []
    extra = []
    if l["mismatch"] and not (l["reason"] and l["cells"] is not None and l["cells"] < l["seeds_planted"]):
        extra.append(f"{l['cells']} alvéoles vues pour {l['seeds_planted']} semées : vérifiez le nombre de graines ou les plateaux photographiés.")
    return dict(lines=out, reason=l["reason"], extra=extra, report=r)


def _period_facts(con, period, now):
    r = reports.period_report(con, period, now)
    t = r["totals"]
    if not t["orders"]:
        return dict(lines=[f"{subject_name(con, ('period', period))} : aucune commande et aucune donnée."], extra=[], report=r)
    out = [f"{subject_name(con, ('period', period))}. Nombre de commandes : {t['orders']}. Quantité atteinte : {t['reached']}. Loin de la quantité : {t['short']}. "
           f"Trop tôt pour juger : {t['growing']}. Sans donnée : {t['no_data']}. Taux de levée moyen : {rate(t['rate'])}."]
    if r["act"]:
        parts = [f"{i}. {reports.name(l)} ({l['order_id']}), il manque {l['missing']} plants sur {l['quantity']} — Cause : {l['reason'] or 'cause non déterminée'}"
                 for i, l in enumerate(r["act"], 1)]
        out.append("Commandes à surveiller, la plus grave en premier : " + " ; ".join(parts) + ".")
    else:
        out.append("Aucune commande jugée n'est loin de sa quantité.")
    out += ["Détail : " + one_line(l) for l in r["orders"]]
    out += [f"Espèce {s['name']} : taux de levée {rate(s['rate'])}, attendu {rate(s['expected_rate'])}." for s in r["species"]]
    gaps = [(s["rate"] - s["expected_rate"], s["name"]) for s in r["species"] if s["rate"] is not None and s["expected_rate"]]
    if len(gaps) > 1:
        out.append(f"Espèce la plus loin de son taux attendu : {min(gaps)[1]}. La plus proche ou au-dessus : {max(gaps)[1]}.")
    out += _seed_comparison_line(con, r["orders"], r["end"])
    return dict(lines=out, extra=[], report=r)


def facts(con, subject):
    """The report as short lines: a small model reads them better than JSON. The hard part, what matters most, is already said."""
    kind, what = subject
    if kind in ("direct", "clarify"):
        return what
    now = today(con)
    if kind == "order":
        data = _order_facts(con, what, now)
        out, says, r = data["lines"], data["extra"], data["report"]
        if r["line"]["judged"]:
            out += _seed_comparison_line(con, [r["line"]], str(now))
    elif kind == "period":
        data = _period_facts(con, what, now)
        out, says, r = data["lines"], data["extra"], data["report"]
    elif kind == "range":
        start, end, label = what
        ls = reports.lines(con, end, start)
        if not ls:
            return f"{label} : aucune commande et aucune donnée."
        judged = [l for l in ls if l["judged"]]
        bad = sorted((l for l in ls if l["level"] in ("short", "far")), key=lambda l: -l["missing"] / l["quantity"])
        out = [f"{label}. Nombre de commandes : {len(ls)}. Quantité atteinte : {sum(l['level'] == 'reached' for l in ls)}. "
               f"Loin de la quantité : {len(bad)}. Trop tôt pour juger : {sum(l['level'] == 'growing' for l in ls)}. "
               f"Sans donnée : {sum(l['level'] == 'no_data' for l in ls)}. Taux de levée moyen : {rate(reports.average(judged))}."]
        if bad:
            out.append("Commandes à surveiller : " + " ; ".join(
                f"{i}. {reports.name(l)} ({l['order_id']}), il manque {l['missing']} plants — Cause : {l['reason'] or 'cause non déterminée'}"
                for i, l in enumerate(bad, 1)) + ".")
        out += ["Détail : " + one_line(l) for l in ls]
        notes = reports.note_list(con, "n.day BETWEEN ? AND ?", start, end)
        out += [f"Note du {reports.say_date(n['day'])}{', ' + n['order_id'] if n['order_id'] else ', tournée'} : {n['text']}" for n in notes]
        return "\n".join(out)
    elif kind == "customer_period":
        cname, period = what
        rp = reports.period_report(con, period, now)
        ls = [l for l in rp["orders"] if plain(l["customer_name"]) == plain(cname)]
        pname = subject_name(con, ("period", period))
        if not ls:
            return f"{cname} en {pname} : aucune commande et aucune donnée."
        judged = [l for l in ls if l["judged"] and l["rate"] is not None]
        out = [f"{cname} — {pname} : {len(ls)} commandes, taux de levée moyen {rate(reports.average(judged))}."]
        out += ["Détail : " + one_line(l) for l in ls]
        notes = [n for n in rp["notes"] if n["order_id"] in {l["order_id"] for l in ls}]
        out += [f"Note du {reports.say_date(n['day'])}, {n['order_id']} : {n['text']}" for n in notes]
        return "\n".join(out)
    elif kind == "compare_orders":
        out = [f"Comparaison entre {', '.join(what)} :"]
        notes, rates = [], []
        for idx, oid in enumerate(what, 1):
            d = _order_facts(con, oid, now)
            r = d["report"]
            l = r["line"]
            out.append(f"Commande {idx} : " + d["lines"][0])
            if d["reason"]:
                out.append(f"Cause ({oid}) : {d['reason']}")
            if l["score"]:
                out.append(f"Score ({oid}) : {l['score']} sur 5.")
            notes.extend(r["notes"])
            rates.append((oid, l["rate"]))
        if len(rates) == 2 and all(rt is not None for _, rt in rates):
            diff = round(100 * (rates[0][1] - rates[1][1]))
            out.append(f"Écart de taux de levée ({rates[0][0]} par rapport à {rates[1][0]}) : {diff:+d} points.")
        out += [f"Note du {reports.say_date(n['day'])}, {n['order_id']} : {n['text']}" for n in notes]
        return "\n".join(out)
    elif kind == "compare_periods":
        p1, p2 = what
        r1, r2 = reports.period_report(con, p1, now), reports.period_report(con, p2, now)
        t1, t2 = r1["totals"], r2["totals"]
        n1, n2 = subject_name(con, ("period", p1)), subject_name(con, ("period", p2))
        out = [
            f"Comparaison entre {n1} et {n2} :",
            f"{n1} : {t1['orders']} commandes, {t1['reached']} quantités atteintes, {t1['short']} loin de la quantité, taux de levée moyen {rate(t1['rate'])}.",
            f"{n2} : {t2['orders']} commandes, {t2['reached']} quantités atteintes, {t2['short']} loin de la quantité, taux de levée moyen {rate(t2['rate'])}.",
        ]
        if t1["rate"] is not None and t2["rate"] is not None:
            diff = round(100 * (t2["rate"] - t1["rate"]))
            out.append(f"Évolution du taux de levée moyen ({n2} par rapport à {n1}) : {diff:+d} points.")
        for label, rp in ((n1, r1), (n2, r2)):
            if rp["act"]:
                out.append(f"Problèmes ({label}) : " + " ; ".join(f"{reports.name(l)} ({l['order_id']}, -{l['missing']} plants : {l['reason'] or 'cause non déterminée'})" for l in rp["act"]) + ".")
        return "\n".join(out)
    elif kind == "compare_species":
        all_lines = reports.lines(con, str(now))
        out, avgs = [f"Comparaison entre {what[0]} et {what[1]} :"], []
        for sp in what:
            ls = [l for l in all_lines if plain(l["species"]) == plain(sp)]
            judged = [l for l in ls if l["judged"] and l["rate"] is not None]
            avg = reports.average(judged)
            exp = ls[0]["expected_rate"] if ls else None
            out.append(f"{sp.capitalize()} : {len(ls)} commandes ({len(judged)} jugées), taux de levée moyen {rate(avg)}, attendu {rate(exp)}.")
            avgs.append((sp, avg))
        if all(a is not None for _, a in avgs):
            diff = round(100 * (avgs[0][1] - avgs[1][1]))
            out.append(f"Écart ({avgs[0][0]} par rapport à {avgs[1][0]}) : {diff:+d} points.")
        return "\n".join(out)
    elif kind == "compare_customers":
        all_lines = reports.lines(con, str(now))
        out, avgs = [f"Comparaison entre {what[0]} et {what[1]} :"], []
        for cu in what:
            ls = [l for l in all_lines if plain(l["customer_name"]) == plain(cu)]
            judged = [l for l in ls if l["judged"] and l["rate"] is not None]
            avg = reports.average(judged)
            short_n = sum(l["level"] in ("short", "far") for l in ls)
            out.append(f"{cu} : {len(ls)} commandes ({sum(l['level'] == 'reached' for l in ls)} quantités atteintes, {short_n} loin de la quantité), taux de levée moyen {rate(avg)}.")
            avgs.append((cu, avg))
        if all(a is not None for _, a in avgs):
            diff = round(100 * (avgs[0][1] - avgs[1][1]))
            out.append(f"Écart ({avgs[0][0]} par rapport à {avgs[1][0]}) : {diff:+d} points.")
        return "\n".join(out)
    elif kind in ("history_species", "history_customer"):
        all_lines = sorted(reports.lines(con, str(now)), key=lambda l: (l["sown_on"], l["order_id"]))
        if kind == "history_species":
            matched = [l for l in all_lines if plain(l["species"]) == plain(what)]
            title = f"Historique de l'espèce {what}"
        else:
            matched = [l for l in all_lines if plain(l["customer_name"]) == plain(what)]
            title = f"Historique du client {what}"
        if not matched:
            return f"{title} : aucune commande trouvée."
        judged = [l for l in matched if l["judged"] and l["rate"] is not None]
        out = [f"{title} ({len(matched)} commandes au total, taux de levée moyen sur commandes jugées : {rate(reports.average(judged))})."]
        for l in matched:
            out.append(f"Semée le {reports.say_date(l['sown_on'])} — " + one_line(l))
        notes = []
        for l in matched:
            notes.extend(reports.note_list(con, "n.order_id = ?", l["order_id"]))
        out += [f"Note du {reports.say_date(n['day'])}, {n['order_id']} : {n['text']}" for n in notes]
        return "\n".join(out)
    else:
        return "Aucune donnée."

    out += says
    out += [f"Note du {reports.say_date(n['day'])}{', ' + n['order_id'] if n['order_id'] else ', tournée'} : {n['text']}" for n in r["notes"]]
    if r["no_data_days"]:
        out.append("Jours sans aucune donnée : " + ", ".join(map(reports.say_date, r["no_data_days"])) + ".")
    out.append("La température, l'humidité et l'arrosage ne sont pas mesurés : aucune donnée.")
    return "\n".join(out)


_MONTH_PAT = "|".join(plain(m) for m in reports.MONTHS)
_UNITS = {
    "zero": 0, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
}
_TENS = {"vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}


def _french_words_to_numbers(text):
    """Extract numbers written in French words (e.g. 'vingt-cinq', 'deux cents', 'un plant')."""
    t = plain(text)
    found = []
    # "un/une" only when followed by a quantity unit or "seul/seule"
    for m in re.finditer(r"\bune?\s+(?:seule?\s+)?(?:plant|plants|graine|graines|commande|commandes|jour|jours|plateau|plateaux|alveole|alveoles|point|points|%)\b", t):
        found.append("1")
    num_word = r"(?:zero|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|quarante|cinquante|soixante|quatre-vingts?|cents?|mille|et)"
    for m in re.finditer(rf"\b{num_word}(?:[\s-]+{num_word})*\b", t):
        tokens = [w for w in re.split(r"[\s-]+", m.group(0)) if w and w != "et"]
        if not tokens:
            continue
        total, cur = 0, 0
        i = 0
        valid = False
        while i < len(tokens):
            w = tokens[i]
            if w in _UNITS:
                cur += _UNITS[w]; valid = True
            elif w in _TENS:
                cur += _TENS[w]; valid = True
            elif w == "quatre" and i + 1 < len(tokens) and tokens[i + 1].startswith("vingt"):
                cur += 80; valid = True; i += 1
            elif w.startswith("cent"):
                cur = (cur or 1) * 100; valid = True
            elif w == "mille":
                total += (cur or 1) * 1000; cur = 0; valid = True
            i += 1
        if valid:
            found.append(f"{total + cur:g}")
    return found


def _strip_ids_and_dates(text, keep_verbatim_from=None):
    """Remove order IDs and dates so they don't validate quantities."""
    t = text
    if keep_verbatim_from is not None:
        # In answer: only strip order IDs and dates that literally appear in known facts
        ref = plain(keep_verbatim_from)
        for m in list(re.finditer(r"\bCMD-\d{4}-\d{1,4}\b", t, flags=re.I)):
            if plain(m.group(0)) in ref:
                t = t.replace(m.group(0), " ")
        for m in list(re.finditer(rf"\b(?:\d{{1,2}}|1er)\s+(?:{_MONTH_PAT})\b(?:\s+\d{{4}})?", plain(t))):
            if m.group(0) in ref:
                t = re.sub(re.escape(m.group(0)), " ", plain(t))
    t = re.sub(r"\bCMD-\d{4}-\d{1,4}\b", " ", t, flags=re.I) if keep_verbatim_from is None else t
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", t)
    t = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", " ", t)
    if keep_verbatim_from is None:
        t = re.sub(rf"\b(?:\d{{1,2}}|1er)\s+(?:{_MONTH_PAT})\b(?:\s+\d{{4}})?", " ", plain(t))
    return t


def unknown_numbers(answer, *known):
    """Numbers of the answer that were not in the data: calculated or invented by the model."""
    def numbers(text):
        text = re.sub(r"(?<=\d)[ \u202f\xa0](?=\d{3}\b)", "", text)
        return [f"{float(n.replace(',', '.')):g}" for n in re.findall(r"\d+(?:[.,]\d+)?", text)]

    known_joined = "\n".join(known)
    have = set(numbers(_strip_ids_and_dates(known_joined)))
    ans_clean = _strip_ids_and_dates(answer, keep_verbatim_from=known_joined)
    ans_nums = numbers(ans_clean) + _french_words_to_numbers(ans_clean)
    return list(dict.fromkeys(n for n in ans_nums if n not in have))


# ------------------------------------------------------------------ logging & context budget
_LOGGERS = {}


def write_log(entry, path=LOG_FILE):
    """Append one JSON line to a rotating local log file (excluded from git)."""
    p = Path(path).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    key = str(p)
    if key not in _LOGGERS:
        lg = logging.getLogger(f"chatbot.{len(_LOGGERS)}")
        lg.setLevel(logging.INFO)
        lg.propagate = False
        h = logging.handlers.RotatingFileHandler(p, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(message)s"))
        lg.addHandler(h)
        _LOGGERS[key] = lg
    record = dict(at=datetime.now().isoformat(timespec="seconds"), **entry)
    _LOGGERS[key].info(json.dumps(record, ensure_ascii=False))


def close_logs():
    for lg in _LOGGERS.values():
        for h in list(lg.handlers):
            h.close()
            lg.removeHandler(h)
    _LOGGERS.clear()


def fit_context(facts_text, talk, question, max_chars=MAX_CONTEXT_CHARS):
    """Keep prompt within model context: trim oldest history first, then detail lines while keeping totals."""
    history = list(talk)
    budget = max(400, max_chars - len(question) - 250)

    def used(ft, hist):
        return len(ft) + sum(len(q) + len(a) + 20 for q, a in hist)

    while history and used(facts_text, history) > budget:
        history.pop(0)

    facts_budget = max(300, budget - sum(len(q) + len(a) + 20 for q, a in history))
    if len(facts_text) <= facts_budget:
        return facts_text, history, False

    lines = facts_text.splitlines()
    summary = [l for l in lines if not l.startswith("Détail : ")]
    details = [l for l in lines if l.startswith("Détail : ")]
    kept_details = []
    notice_tpl = "Note : contexte limité, {} lignes de détail omises (réponse partielle sur le détail, totaux et moyennes complets)."
    reserve = len(notice_tpl.format(len(details))) + 2
    base_len = sum(len(l) + 1 for l in summary) + reserve

    for d in details:
        if base_len + len(d) + 1 <= facts_budget:
            kept_details.append(d)
            base_len += len(d) + 1
    omitted = len(details) - len(kept_details)
    if omitted > 0:
        out_lines = summary + kept_details + [notice_tpl.format(omitted)]
    else:
        # Even summary alone exceeded budget: hard-trim trailing lines after totals
        out_lines = []
        cur = reserve
        for l in summary:
            if cur + len(l) + 1 <= facts_budget or not out_lines:
                out_lines.append(l)
                cur += len(l) + 1
        out_lines.append("Note : contexte limité, certaines lignes ont été omises (réponse partielle, totaux complets).")
    return "\n".join(out_lines), history, True


# ------------------------------------------------------------------ the model
class Model:
    """The language model, in its own program. Started at the first question; frees the graphics card after a pause."""

    def __init__(self):
        self.run, self.port, self.one = None, None, threading.Lock()

    def _drain_stderr(self, pipe):
        try:
            for raw in iter(pipe.readline, b""):
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    write_log({"llama_stderr": line})
        except Exception:
            pass
        finally:
            try:
                pipe.close()
            except Exception:
                pass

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
                                     "--sleep-idle-seconds", str(IDLE)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        threading.Thread(target=self._drain_stderr, args=(self.run.stderr,), daemon=True).start()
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
        trimmed_text, trimmed_before, _ = fit_context(text, before, question)
        talk = [m for q, a in trimmed_before for m in (dict(role="user", content=q), dict(role="assistant", content=a))]
        body = dict(messages=[dict(role="system", content=RULES + trimmed_text), *talk, dict(role="user", content=question)], temperature=.2, max_tokens=400)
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
