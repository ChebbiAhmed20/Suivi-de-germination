"""The numbers and the conclusions of the reports. The website shows them, and the chat will explain the same ones.

    period_report(con, "2026-12-24")     # one day; "2026-W52" = one week, "2026-12" = one month
    order_report(con, "CMD-2026-118")    # one order, from sowing to delivery

Nothing is stored: a report is calculated when someone asks for it. Sentences are in French, for the supervisor.
"""
import re
from datetime import date, timedelta

LATE = .90                                              # late = under 90 % of what the species should give at this age. To set with the nursery
SHORT, FAR = .05, .15                                   # part of the plants missing: from 5 % "short", from 15 % "far"
GAP = .05                                               # two germination rates closer than 5 points are called equal
ENOUGH = 5                                              # orders needed on each side to compare averages
ORDER = ("SELECT o.*, c.name AS species, c.expected_rate, c.expected_days, k.name AS customer_name, k.phone AS customer_phone,"
         " k.address AS customer_address FROM orders o JOIN crops c ON c.id = o.crop_id JOIN customers k ON k.id = o.customer_id")
MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
SEEDS = dict(customer="les graines du client", nursery="les graines de la pépinière")


def due(o, last):
    """Is the order old enough to be judged? last = its line of order_days."""
    if not last or last["rate"] is None:
        return False
    if o["expected_days"]:
        return last["age_days"] >= o["expected_days"]
    # unknown species: judge in the last week before the delivery
    return bool(o["due_on"]) and date.fromisoformat(o["due_on"]) - date.fromisoformat(last["day"]) <= timedelta(7)


def bounds(period):
    """First day, last day and kind of a period."""
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", period):
            d = date.fromisoformat(period)
            return d, d, "day"
        if re.fullmatch(r"\d{4}-W\d\d", period):
            d = date.fromisocalendar(int(period[:4]), int(period[6:]), 1)
            return d, d + timedelta(6), "week"
        if re.fullmatch(r"\d{4}-\d\d", period):
            d = date.fromisoformat(period + "-01")
            return d, (d + timedelta(31)).replace(day=1) - timedelta(1), "month"
    except ValueError:
        pass
    raise ValueError("write 2026-12-24, 2026-W52 or 2026-12")


def say_date(day):
    d = date.fromisoformat(day)
    return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]}{'' if d.year == date.today().year else f' {d.year}'}"


def say_rate(v):
    return f"{100 * v:.0f} %"


def name(l):
    return f"{l['species'].capitalize()} pour {l['customer_name']}"


def line(o, d, end):
    """One order at the end of a period. d = its last line of order_days in the period, or None."""
    delivered = bool(o["delivered_on"]) and o["delivered_on"] <= end
    counted = d and d["trays_counted"]
    whole = lambda v: round(v * d["trays_seen"] / d["trays_counted"]) if counted else None      # with the trays that were not counted
    got = o["delivered_quantity"] if delivered and o["delivered_quantity"] is not None else d["plants"] if counted else None
    judged = got is not None and (delivered or due(o, d))
    missing = None if got is None else max(0, o["quantity"] - got)
    part = (missing or 0) / o["quantity"]
    sown = o["seeds_planted"]                            # one seed per cell: also the number of cells sown
    cells = whole(d["visible"]) if counted else None
    r = dict(order_id=o["id"], species=o["species"], customer_name=o["customer_name"], seed_source=o["seed_source"], sown_on=o["sown_on"],
             due_on=o["due_on"], delivered_on=o["delivered_on"] if delivered else None, score=o["score"] if delivered else None,
             day=d["day"] if d else None, age_days=d["age_days"] if d else None, quantity=o["quantity"], seeds_planted=o["seeds_planted"],
             cells=cells, plants=d["plants"] if counted else None,
             empty=whole(d["visible"] - d["sprouted"] - d["unsure"]) if counted else None, unsure=whole(d["unsure"]) if counted else None,
             estimated=bool(counted) and d["trays_counted"] < d["trays_seen"], rate=d["rate"] if d else None, expected_rate=o["expected_rate"],
             missing=missing, judged=judged, mismatch=bool(cells and sown) and abs(cells - sown) > .05 * sown,
             level="no_data" if got is None else "growing" if not judged else "reached" if not missing else
             "near" if part < SHORT else "short" if part < FAR else "far")
    r["reason"] = reason(r)
    return r


def reason(l):
    """Why plants are missing, when the numbers can tell. Never more than a possible cause."""
    if not l["judged"] or not l["missing"]:
        return None
    if l["seeds_planted"] and l["expected_rate"] and l["seeds_planted"] * l["expected_rate"] < l["quantity"]:
        return f"Trop peu semé : même avec une levée normale, on attend environ {l['seeds_planted'] * l['expected_rate']:.0f} plants."
    if l["rate"] is not None and l["expected_rate"] and l["rate"] < LATE * l["expected_rate"]:
        return f"Levée faible : {say_rate(l['rate'])}, au lieu de {say_rate(l['expected_rate'])} attendus."
    if l["mismatch"] and l["cells"] < l["seeds_planted"]:
        return f"{l['cells']} alvéoles vues pour {l['seeds_planted']} semées : un plateau n’a peut-être pas été photographié."
    return None


def lines(con, end, start="0000"):
    """Every order that existed between two days, with its last count in between."""
    last = {r["order_id"]: r for r in con.execute("SELECT * FROM order_days WHERE day BETWEEN ? AND ? ORDER BY day", (start, end))}
    return [line(o, last.get(o["id"]), end) for o in con.execute(
        f"{ORDER} WHERE o.sown_on <= ? AND (o.delivered_on IS NULL OR o.delivered_on >= ?) ORDER BY o.id", (end, start)).fetchall()]


def average(ls):
    """Germination rate of several orders: every order counts the same."""
    v = [l["rate"] for l in ls if l["rate"] is not None]
    return sum(v) / len(v) if v else None


def compare_seeds(now, history):
    """Seeds of the customer against seeds of the nursery, always inside one species: a species that sprouts badly must
    not make a source look bad. Names a real order, or says that there is not enough data."""
    found, compared = [], False
    known = [l for l in history if l["judged"] and l["rate"] is not None]
    for s in sorted({l["species"] for l in now}):
        side = {k: [l for l in known if l["species"] == s and l["seed_source"] == k] for k in SEEDS}
        if not all(side.values()):
            continue
        compared = True
        if all(len(v) >= ENOUGH for v in side.values()):
            low, high = sorted(SEEDS, key=lambda k: average(side[k]))
            a, b = average(side[low]), average(side[high])
            text = (f"{s.capitalize()} : {SEEDS[high]} lèvent mieux, {say_rate(b)} en moyenne sur {len(side[high])} commandes, contre "
                    f"{say_rate(a)} pour {SEEDS[low]} sur {len(side[low])} commandes.")
        else:
            here = [l for l in now if l["species"] == s and l["judged"] and l["rate"] is not None]
            if not here:
                continue
            weak = min(here, key=lambda l: l["rate"])
            best = max(side["nursery" if weak["seed_source"] == "customer" else "customer"], key=lambda l: l["rate"])
            a, b = weak["rate"], best["rate"]
            text = (f"{name(weak)}, avec {SEEDS[weak['seed_source']]} : {say_rate(a)} de levée. La commande {best['order_id']}, semée le "
                    f"{say_date(best['sown_on'])} avec {SEEDS[best['seed_source']]}, a donné {say_rate(b)}. Trop peu de commandes pour dire que les graines en sont la cause.")
        if abs(b - a) >= GAP:
            found.append((abs(b - a), text))
    if found:
        return max(found)[1]
    return "Pas de différence nette entre les graines du client et celles de la pépinière." if compared else \
        "Pas assez de données pour comparer les graines du client et celles de la pépinière."


def by_species(ls):
    out = []
    for s in sorted({l["species"] for l in ls}):
        x = [l for l in ls if l["species"] == s]
        ready = [l for l in x if l["judged"] and l["rate"] is not None]
        out.append(dict(name=s, orders=len(x), judged=len(ready), rate=average(ready), expected_rate=x[0]["expected_rate"]))
    return out


def note_list(con, where, *a):
    return [dict(r) for r in con.execute("SELECT n.*, c.name AS species, k.name AS customer_name FROM notes n LEFT JOIN orders o ON o.id = n.order_id"
            f" LEFT JOIN crops c ON c.id = o.crop_id LEFT JOIN customers k ON k.id = o.customer_id WHERE {where} ORDER BY n.day, n.id", a)]


def without_round(con, first, last, oid=None):
    """Days between two dates with no usable count."""
    seen = {r[0] for r in con.execute("SELECT DISTINCT day FROM order_days WHERE ? IS NULL OR order_id = ?", (oid, oid))}
    return [str(d) for d in (first + timedelta(i) for i in range((last - first).days + 1)) if str(d) not in seen]


def period_report(con, period, today=None):
    start, end, kind = bounds(period)
    today = today or date.today()
    ls = lines(con, str(end), str(start))
    judged = [l for l in ls if l["judged"]]
    bad = sorted((l for l in ls if l["level"] in ("short", "far")), key=lambda l: -l["missing"] / l["quantity"])
    species, says = by_species(ls), []
    low = lambda l: l["expected_rate"] and l["rate"] is not None and l["rate"] <= l["expected_rate"] - GAP
    # one bad order is not a bad species: at least two, and more than half of its orders
    weak = [s for s in species if low(s) and (n := sum(bool(low(l)) for l in judged if l["species"] == s["name"])) > 1 and 2 * n > s["judged"]]
    if weak:
        s = min(weak, key=lambda s: s["rate"] - s["expected_rate"])
        says.append(f"{s['name'].capitalize()} lève moins bien que prévu : {say_rate(s['rate'])}, au lieu de {say_rate(s['expected_rate'])} attendus"
                    f" ({s['judged']} commandes).")
    little = [l for l in judged if (l["reason"] or "").startswith("Trop peu")]
    if little:
        says.append(f"{len(little)} commande{'s' if len(little) > 1 else ''} sans assez de graines semées pour la quantité demandée : "
                    + ", ".join(name(l) for l in little[:3]) + ".")
    if judged:
        says.append(compare_seeds(ls, lines(con, str(end))))
    # days before the first order, and days that have not come yet, are not "missing"
    first = max(start, min((date.fromisoformat(l["sown_on"]) for l in ls), default=start))
    until = end if kind == "day" else min(end, today - timedelta(1))
    q = "p.day BETWEEN ? AND ?"
    return dict(
        period=period, kind=kind, start=str(start), end=str(end), orders=ls, act=bad, species=species, conclusions=says,
        totals=dict(orders=len(ls), judged=len(judged), reached=sum(l["level"] == "reached" for l in ls), short=len(bad),
                    growing=sum(l["level"] == "growing" for l in ls), no_data=sum(l["level"] == "no_data" for l in ls),
                    delivered=sum(bool(l["delivered_on"]) for l in ls), rate=average(judged)),
        rounds=con.execute(f"SELECT COUNT(DISTINCT p.day) FROM passes p WHERE p.status <> 'rejected' AND {q}", (str(start), str(end))).fetchone()[0],
        to_check=[dict(r) for r in con.execute(f"SELECT p.order_id, p.day FROM passes p WHERE p.status = 'to_check' AND {q} ORDER BY p.day", (str(start), str(end)))],
        notes=note_list(con, "n.day BETWEEN ? AND ?", str(start), str(end)),
        no_data_days=without_round(con, first, until) if ls else [])


def order_report(con, oid, today=None):
    """The life of one order. None = unknown order."""
    today = today or date.today()
    o = con.execute(ORDER + " WHERE o.id = ?", (oid,)).fetchone()
    if o is None:
        return None
    days = con.execute("SELECT * FROM order_days WHERE order_id = ? ORDER BY day", (oid,)).fetchall()
    l = line(o, days[-1] if days else None, str(today))
    sown, stop = date.fromisoformat(o["sown_on"]), date.fromisoformat(l["delivered_on"]) if l["delivered_on"] else today
    counted = [d for d in days if d["plants"] is not None]
    reach = lambda n: next((d["day"] for d in counted if n and d["plants"] >= n), None)
    steps = [("Semée", o["sown_on"]), ("Premiers plants vus", reach(1)), ("La moitié de la commande levée", reach(o["quantity"] / 2)),
             ("Quantité commandée atteinte", reach(o["quantity"])),
             ("Levée normale attendue", str(sown + timedelta(o["expected_days"])) if o["expected_days"] else None),
             ("Livrée", l["delivered_on"]) if l["delivered_on"] else ("À livrer", o["due_on"])]
    says = [l["reason"]] if l["reason"] else []
    if l["mismatch"] and not (l["reason"] and "alvéoles vues" in l["reason"]):
        says.append(f"{l['cells']} alvéoles vues pour {l['seeds_planted']} semées : vérifiez le nombre de graines ou les plateaux photographiés.")
    if l["judged"]:
        says.append(compare_seeds([l], lines(con, str(stop))))
    return dict(line=l, steps=[dict(name=n, day=d, age_days=(date.fromisoformat(d) - sown).days) for n, d in sorted(
                    (x for x in steps if x[1]), key=lambda x: x[1])],
                conclusions=says, notes=note_list(con, "n.order_id = ?", oid),
                no_data_days=without_round(con, sown, min(stop, today - timedelta(1)), oid))
