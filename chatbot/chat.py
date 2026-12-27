"""The chatbot, without any page: read the data, find what the question is about, ask the model, check its numbers.

    con = read_folder("chatbot/test_data")                    # or read_database("prototype/server/data/nursery.db")
    subject, choices = find(con, "Pourquoi manque-t-il des plants à la commande 104 ?")     # ("order", "CMD-2026-104"), []
    text = facts(con, subject)                                # the only thing the model knows
    answer = Model().ask("...", text)
    unknown_numbers(answer, text)                             # numbers that the model may have invented

The numbers come from prototype/server/reports.py, the same as the reports. The model only puts them into words.
"""
import csv
import difflib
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


def _order_matches(orders, num_str):
    padded = f"{int(num_str):03d}"
    return [o for o in orders if o["id"].split("-")[-1] == padded or o["id"].endswith(f"-{num_str}")]


def _extract_periods(q, now):
    """Extract all period references in order of appearance."""
    months = [plain(m) for m in reports.MONTHS]
    found = []
    for m in re.finditer(rf"(?:\b(\d{{1,2}}|1er)\s+)?\b({'|'.join(months)})\b(?:\s+(\d{{4}}))?", q):
        n = months.index(m[2]) + 1
        year = int(m[3]) if m[3] else now.year - (n > now.month)
        p = f"{year}-{n:02}" + (f"-{int(m[1].replace('er', '')):02}" if m[1] else "")
        found.append((m.start(), p))
    for m in re.finditer(r"\bmois\s+(dernier|passe)\b", q):
        d = now.replace(day=1) - timedelta(1)
        found.append((m.start(), str(d)[:7]))
    for m in re.finditer(r"\bce\s+mois(?:-ci)?\b", q):
        found.append((m.start(), str(now)[:7]))
    for m in re.finditer(r"\bsemaine(?:\s+(derniere|passee))?\b", q):
        d = now - timedelta(7 * bool(m[1]))
        found.append((m.start(), "{}-W{:02}".format(*d.isocalendar())))
    for m in re.finditer(r"\b(aujourd'hui|hier)\b", q):
        found.append((m.start(), str(now - timedelta(m[1] == "hier"))))
    found.sort(key=lambda x: x[0])
    out = []
    for _, p in found:
        if p not in out:
            out.append(p)
    return out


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


def find(con, question, before=None):
    """Returns (subject, choices).
    Subject can be ("order", id), ("period", "..."), ("compare_orders", (id1, id2)),
    ("compare_periods", (p1, p2)), ("history_species", name), ("history_customer", name),
    ("direct", reply), or ("clarify", prompt).
    """
    q, now = plain(question).strip(), today(con)
    if not q or re.fullmatch(r"[?!.,;:\s]+", q):
        return ("clarify", "Votre question est vide ou incompréhensible. Précisez une commande (ex. « la 104 »), une espèce, un client ou une période."), []

    orders = con.execute(reports.ORDER + " ORDER BY o.id DESC").fetchall()
    said = lambda name: re.search(rf"\b{re.escape(plain(name))}(s|x)?\b", q)
    if isinstance(before, list):
        before = tuple(tuple(x) if isinstance(x, list) else x for x in before)

    # 1. Explicit order references (full IDs like CMD-2026-104 or prefixed numbers like "la 104", "commande 95")
    order_hits, cmd_spans = [], []
    for m in re.finditer(r"\bcmd-\d{4}-\d{1,4}\b", q):
        oid = m.group(0).upper()
        cmd_spans.append((m.start(), m.end()))
        if any(o["id"] == oid for o in orders):
            order_hits.append((m.start(), [o for o in orders if o["id"] == oid], oid))
        else:
            return ("direct", f"Cette commande ({oid}) n'existe pas."), []
    for m in re.finditer(r"\b(?:commande|numero|n°|no|la)\s*#?(\d{1,4})\b", q):
        if any(s <= m.start() < e for s, e in cmd_spans):
            continue
        matches = _order_matches(orders, m.group(1))
        if not matches:
            return ("direct", f"Cette commande (n° {m.group(1)}) n'existe pas."), []
        order_hits.append((m.start(), matches, m.group(1)))

    if len(order_hits) >= 2:
        _, m1, _ = order_hits[0]
        _, m2, _ = order_hits[1]
        if len(m1) == 1 and len(m2) == 1 and m1[0]["id"] != m2[0]["id"]:
            return ("compare_orders", (m1[0]["id"], m2[0]["id"])), []
    if len(order_hits) == 1:
        _, matches, _ = order_hits[0]
        if len(matches) == 1:
            return ("order", matches[0]["id"]), []
        return None, [dict(id=o["id"], name=f"{o['species'].capitalize()} pour {o['customer_name']}, semée le {reports.say_date(o['sown_on'])}",
                           delivered=bool(o["delivered_on"])) for o in matches]

    # 2. Periods (including 2-period comparisons)
    periods = _extract_periods(q, now)
    is_compare = bool(re.search(r"\b(compar\w*|difference|entre|contre|par rapport)\b", q))
    if len(periods) >= 2 and (is_compare or re.search(r"\bet\b", q)):
        return ("compare_periods", (periods[0], periods[1])), []
    if len(periods) == 1 and (not any(said(o["customer_name"]) for o in orders) or not is_compare):
        # If customer is also named, let customer logic handle unless it's clearly a period question
        if not any(said(o["customer_name"]) for o in orders):
            return ("period", periods[0]), []

    # 3. Customer & species matching (including history)
    is_history = bool(re.search(r"\b(historique|evolution|depuis|toutes les commandes|parcours)\b", q))
    matched_customers = sorted({o["customer_name"] for o in orders if said(o["customer_name"])})
    matched_species = sorted({o["species"] for o in orders if said(o["species"])})

    if matched_customers:
        cname = matched_customers[0]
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
        # e.g. "historique de la tomate" or "tomate ca va pas ?"
        return ("history_species", matched_species[0]), []

    # 4. Follow-up on previous subject
    if before and before[0] not in ("direct", "clarify") and not re.search(r"\b(mois|commandes|especes|ensemble)\b", q):
        if re.search(r"\b(pourquoi|comment|note|notes|detail|details|graines?|lev[eé]e?|plants?|et\b)\b", q):
            return before, []

    # 5. Greetings & help
    if re.search(r"^(bonjour|salut|bonsoir|coucou|hello)\b", q) and len(q.split()) <= 5:
        return ("direct", "Bonjour ! Posez-moi une question sur une commande (ex. « la 104 »), un client, une espèce, ou une période (ex. « ce mois », « novembre »)."), []
    if re.search(r"\b(aide|help|que sais-tu faire|que peux-tu faire|comment ca marche)\b", q):
        return ("direct", "Je peux analyser une commande (« la 104 »), faire le bilan d'un jour, d'une semaine ou d'un mois, comparer deux commandes ou deux mois, et tracer l'historique d'une espèce ou d'un client."), []

    # 6. Typo suggestions for mistyped customer or species names
    all_species = sorted({o["species"] for o in orders})
    all_customers = sorted({o["customer_name"] for o in orders})
    # Check "client X" pattern first
    cm = re.search(r"\bcli\w*\s+([a-z0-9]{1,20})\b", q)
    if cm:
        cand = f"client {cm.group(1)}"
        hit = difflib.get_close_matches(cand, [plain(c) for c in all_customers], n=1, cutoff=0.72)
        if hit:
            real = next(c for c in all_customers if plain(c) == hit[0])
            return ("clarify", f"Vouliez-vous dire « {real} » ?"), []
    for w in re.findall(r"[a-z]{4,}", q):
        if w in _STOPWORDS:
            continue
        hit_s = difflib.get_close_matches(w, [plain(s) for s in all_species], n=1, cutoff=0.75)
        if hit_s:
            real = next(s for s in all_species if plain(s) == hit_s[0])
            return ("clarify", f"Vouliez-vous dire « {real} » ?"), []
        hit_c = difflib.get_close_matches(w, [plain(c) for c in all_customers], n=1, cutoff=0.75)
        if hit_c:
            real = next(c for c in all_customers if plain(c) == hit_c[0])
            return ("clarify", f"Vouliez-vous dire « {real} » ?"), []

    # 7. General nursery period questions -> current month
    if re.search(r"\b(mois|bilan|resume|commandes?|especes?|graines?|surveiller|probleme|retard|temperature|humidite|arrosage|ensemble|levee|plants?|plateaux?)\b", q):
        return ("period", str(now)[:7]), []

    # 8. Very short/unclear vs off-topic
    if len(q.split()) <= 3 or re.search(r"^(pourquoi|comment|quoi|et|dis-moi)\b", q):
        return ("clarify", "Votre question est imprécise. Précisez une commande (ex. « la 104 »), une espèce, un client ou une période (ex. « ce mois »)."), []
    return ("direct", "Je réponds uniquement aux questions sur le suivi de germination de la pépinière (commandes, espèces, clients, bilans)."), []


def subject_name(con, subject):
    kind, what = subject
    if kind == "order":
        o = con.execute(reports.ORDER + " WHERE o.id = ?", (what,)).fetchone()
        return f"{o['species'].capitalize()} pour {o['customer_name']} ({what})"
    if kind == "compare_orders":
        return f"Comparaison {what[0]} et {what[1]}"
    if kind == "compare_periods":
        return f"Comparaison {subject_name(con, ('period', what[0]))} et {subject_name(con, ('period', what[1]))}"
    if kind == "history_species":
        return f"Historique : {what}"
    if kind == "history_customer":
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
    says = [s for s in r["conclusions"] if s != l["reason"] and "graines du client" not in s and "graines de la pépinière" not in s]
    return out, says, r


def _period_facts(con, period, now):
    r = reports.period_report(con, period, now)
    t = r["totals"]
    if not t["orders"]:
        return [f"{subject_name(con, ('period', period))} : aucune commande et aucune donnée."], [], r
    out = [f"{subject_name(con, ('period', period))}. Nombre de commandes : {t['orders']}. Quantité atteinte : {t['reached']}. Loin de la quantité : {t['short']}. "
           f"Trop tôt pour juger : {t['growing']}. Sans donnée : {t['no_data']}. Taux de levée moyen : {rate(t['rate'])}."]
    if r["act"]:
        parts = []
        for i, l in enumerate(r["act"], 1):
            cause = l["reason"] or "cause non déterminée"
            parts.append(f"{i}. {reports.name(l)} ({l['order_id']}), il manque {l['missing']} plants sur {l['quantity']} — Cause : {cause}")
        out.append("Commandes à surveiller, la plus grave en premier : " + " ; ".join(parts) + ".")
    else:
        out.append("Aucune commande jugée n'est loin de sa quantité.")
    out += ["Détail : " + one_line(l) for l in r["orders"]]
    out += [f"Espèce {s['name']} : taux de levée {rate(s['rate'])}, attendu {rate(s['expected_rate'])}." for s in r["species"]]
    gaps = [(s["rate"] - s["expected_rate"], s["name"]) for s in r["species"] if s["rate"] is not None and s["expected_rate"]]
    if len(gaps) > 1:
        out.append(f"Espèce la plus loin de son taux attendu : {min(gaps)[1]}. La plus proche ou au-dessus : {max(gaps)[1]}.")
    says = [s for s in r["conclusions"] if "graines du client" not in s and "graines de la pépinière" not in s]
    out += _seed_comparison_line(con, r["orders"], r["end"])
    return out, says, r


def facts(con, subject):
    """The report as short lines: a small model reads them better than JSON. The hard part, what matters most, is already said."""
    kind, what = subject
    if kind in ("direct", "clarify"):
        return what
    now = today(con)
    if kind == "order":
        out, says, r = _order_facts(con, what, now)
        if r["line"]["judged"]:
            out += _seed_comparison_line(con, [r["line"]], str(now))
    elif kind == "period":
        out, says, r = _period_facts(con, what, now)
    elif kind == "compare_orders":
        o1, s1, r1 = _order_facts(con, what[0], now)
        o2, s2, r2 = _order_facts(con, what[1], now)
        out = [f"Comparaison entre {what[0]} et {what[1]} :"]
        out += ["Commande 1 : " + o1[0]] + [x for x in o1[1:] if "Cause" in x or "Graines" in x or "Score" in x]
        out += ["Commande 2 : " + o2[0]] + [x for x in o2[1:] if "Cause" in x or "Graines" in x or "Score" in x]
        l1, l2 = r1["line"], r2["line"]
        if l1["rate"] is not None and l2["rate"] is not None:
            diff = round(100 * (l1["rate"] - l2["rate"]))
            out.append(f"Écart de taux de levée ({what[0]} par rapport à {what[1]}) : {diff:+d} points.")
        says = list(dict.fromkeys(s1 + s2))
        notes = r1["notes"] + r2["notes"]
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
