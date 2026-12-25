"""Make a database full of invented orders, to build the website and the AI advice without real data.

    python prototype/server/simulate.py           # writes data/simulated.db (about 2 seconds)
    python prototype/server/simulate.py --cart    # plays a round of the cart, in front of server.py --simulated

6 orders over 14 days, one pass a day. On purpose: a cold order that is late, a missed QR code, trays that are
not counted, a correction by a person, and a change of model on day 10.
EVERYTHING HERE IS INVENTED: the link between temperature and sprouting is a formula, not a finding.
"""
import random
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import store

OUT = Path(__file__).resolve().parent / "data" / "simulated.db"
START, DAYS, NEW_MODEL_DAY = date(2026, 12, 1), 14, 10
#          order, customer, crop, sown (days after START), trays, rows, cols, degrees against the others
ORDERS = [("CMD-2026-101", "Client A", "tomate", -2, 10, 8, 13, 0), ("CMD-2026-102", "Client B", "poivron", -1, 8, 8, 13, 0),
          ("CMD-2026-103", "Client A", "laitue", 0, 12, 10, 15, 0), ("CMD-2026-104", "Client C", "tomate", 0, 10, 8, 13, -8),
          ("CMD-2026-105", "Client D", "concombre", 2, 4, 6, 12, 0), ("CMD-2026-106", "Client B", "laitue", 4, 6, 10, 15, 0)]
CROPS = {"tomate": (.90, 8), "poivron": (.85, 11), "laitue": (.92, 5), "concombre": (.93, 5)}
#      the same, then: days until delivery, plants missing at delivery, score, closing note
OLD = [("CMD-2026-095", "Client D", "concombre", -92, 4, 6, 12, 0, 21, 0, 4, None),
       ("CMD-2026-096", "Client C", "tomate", -80, 5, 8, 13, 0, 26, 0, 4, "Plants bien réguliers."),
       ("CMD-2026-097", "Client A", "laitue", -66, 4, 10, 15, 0, 22, 0, 5, "Levée rapide et régulière. Client très satisfait."),
       ("CMD-2026-098", "Client B", "poivron", -52, 4, 8, 13, 0, 29, 0, 4, "Bonne qualité, arrosage à surveiller."),
       ("CMD-2026-099", "Client C", "tomate", -37, 5, 8, 13, -3, 26, 20, 2, "Il manquait des plants : table trop froide."),
       ("CMD-2026-100", "Client A", "laitue", -25, 4, 10, 15, 0, 23, 0, 5, None)]


def tray(rng, sprout_day, rows, cols, age, model):
    """The JSON that count_auto.py would give, with the fields the database uses."""
    cells = []
    for i, d in enumerate(sprout_day):
        true = age >= d
        s = rng.betavariate(12, 1.2) if true else rng.betavariate(1, 14)
        if true and age - d < 1 and rng.random() < .35:
            s = rng.uniform(.2, .8)                              # a very young shoot is hard to see
        cells.append(dict(row=i // cols + 1, col=i % cols + 1, score=round(s, 2),
                          state="sprouted" if s > .7 else "empty" if s < .3 else "unsure"))
    return dict(model_version=model, grid=dict(rows=rows, cols=cols), thresholds=dict(empty=.3, sprouted=.7),
                flag_reason=None, cells=cells)


def main(out=OUT, seed=0, start=START, history=False, sensors=True):
    """start = first of the 14 days. history = also 6 orders already delivered, to fill the calendar and the summaries.
    sensors = temperature and humidity: the prototype has none, the cart will."""
    rng = random.Random(seed)
    out.parent.mkdir(parents=True, exist_ok=True)
    for end in ("", "-wal", "-shm"):
        Path(f"{out}{end}").unlink(missing_ok=True)
    con = store.connect(out)
    for i, who in enumerate(dict.fromkeys(o[1] for o in ORDERS)):
        store.customer(con, who, f"00 000 00{i}", f"{i + 1} rue Exemple")
    con.executemany("INSERT INTO devices VALUES (?,?)", [("cart-01", "cart"), ("greenhouse-01", "sensor")])
    con.executemany("INSERT INTO crops (name, expected_rate, expected_days) VALUES (?,?,?)", [(k, *v) for k, v in CROPS.items()])
    seeds = {}

    def new(oid, who, crop, sown, n, r, c, cold, life=25):
        oid = f"CMD-{start.year}-{oid[-3:]}"
        con.execute("INSERT INTO orders (id, qr_code, customer_id, crop_id, seed_source, quantity, wanted, sown_on, due_on, expected_trays, seeds_planted)"
                    " VALUES (?,?,(SELECT id FROM customers WHERE name = ?),(SELECT id FROM crops WHERE name = ?),?,?,?,?,?,?,?)",
                    (oid, "QR-" + oid[-3:], who, crop, "customer" if who == "Client B" else "nursery",
                     round(n * r * c * CROPS[crop][0] * .95, -1), "Plants de 2 à 4 feuilles, livrés dans leurs plateaux",
                     str(start + timedelta(sown)), str(start + timedelta(sown + life)), n, n * r * c))
        rate, days = CROPS[crop]
        slow = 1 - .15 * cold                                    # invented: 15 % slower per degree missing
        seeds[oid] = [[rng.gauss(days * .6, days * .17) * slow if rng.random() < rate else 1e9 for _ in range(r * c)]
                      for _ in range(n)]
        return oid, who, crop, sown, n, r, c, cold

    def one_round(d, orders, model, missed_order=None):
        day = start + timedelta(d)
        at = datetime(day.year, day.month, day.day, 7, 30)
        weather, p, k = rng.gauss(22, 1.2), None, 0
        for h in range(24 if sensors else 0):                                    # the sensor that never moves
            t = datetime(day.year, day.month, day.day, h).isoformat() + "Z"
            v = weather + 3 * (1 - abs(h - 14) / 7)
            store.add_reading(con, "greenhouse-01", "air_temperature", round(v + rng.gauss(0, .2), 1), "°C", t)
            store.add_reading(con, "greenhouse-01", "air_humidity", round(70 - 2 * (v - 22) + rng.gauss(0, 1.5), 1), "%", t)
        for oid, _, crop, sown, n, r, c, cold in orders:
            if d < sown:
                continue
            if oid != missed_order:                              # not read: the trays go to the order before
                if p:
                    store.close_pass(con, p, at.isoformat() + "Z")
                p, k = store.open_pass(con, "QR-" + oid[-3:], "cart-01", str(day), at.isoformat() + "Z"), 0
            for sprout in seeds[oid]:
                k, at = k + 1, at + timedelta(seconds=12)
                t = at.isoformat() + "Z"
                photo = f"{p}-{k}"
                con.execute("INSERT INTO media (id, kind, path, device_id, taken_at) VALUES (?,'photo',?,'cart-01',?)",
                            (photo, f"photos/{day}/{oid}_{k:02}.jpg", t))
                refused = rng.random() < .02
                store.add_scan(con, p, k, t, None if refused else tray(rng, sprout, r, c, d - sown, model), photo,
                               "a row may be missing, left" if refused else None, model)
                if not sensors:
                    continue
                store.add_reading(con, "cart-01", "air_temperature", round(weather + cold + rng.gauss(0, .3), 1), "°C", t, p)
                store.add_reading(con, "cart-01", "air_humidity", round(70 - 2 * (weather + cold - 22) + rng.gauss(0, 1.5), 1), "%", t, p)
        if p:
            store.close_pass(con, p, at.isoformat() + "Z")

    if history:
        old = [new(*o[:9]) for o in OLD]
        for d in range(min(o[3] for o in OLD), 0):
            if (start + timedelta(d)).weekday() != 6:            # no round on Sunday
                one_round(d, [o for o, x in zip(old, OLD) if d <= x[3] + x[8]], "sim-0")
        for o, x in zip(old, OLD):
            con.execute("UPDATE orders SET delivered_on = due_on, delivered_quantity = quantity - ?, score = ?, closing_note = ?,"
                        " closed_by = 'superviseur' WHERE id = ?", (*x[9:], o[0]))
    orders = [new(*o) for o in ORDERS]
    for d in range(DAYS):
        one_round(d, orders, "sim-1" if d < NEW_MODEL_DAY else "sim-2", orders[1][0] if d == 6 else None)
    last, cold = str(start + timedelta(DAYS - 1)), orders[3][0]
    x = con.execute("SELECT s.id, c.row, c.col FROM scans s JOIN results r ON r.scan_id = s.id JOIN cells c ON c.result_id = r.id"
                    " WHERE c.state = 'unsure' ORDER BY s.taken_at DESC LIMIT 1").fetchone()
    store.label_cell(con, *x, "sprouted", "technician", f"{last}T09:00:00Z")
    store.add_note(con, "Table près de la porte, froide la nuit", last, f"{last}T09:00:00Z", "technicien", cold)
    store.add_note(con, "Deux photos reprises : trop de reflets", last, f"{last}T09:05:00Z", "technicien")
    con.commit()
    return con


def count(path):
    """In place of the vision when the server runs with --simulated: the last count of this tray, a little older."""
    path = Path(path)
    order, position = path.name.split("_")[:2]
    con = store.connect(path.parents[2] / "nursery.db")
    r = con.execute("SELECT r.* FROM results r JOIN scans s ON s.id = r.scan_id JOIN passes p ON p.id = s.pass_id WHERE p.order_id = ?"
                    " AND s.position = ? AND r.counted = 1 AND r.is_current = 1 ORDER BY p.id DESC LIMIT 1", (order, int(position))).fetchone()
    if r is None:
        con.close()
        return None, "no tray found", None
    cells = [dict(c) for c in con.execute("SELECT row, col, score, state FROM cells WHERE result_id = ?", (r["id"],))]
    con.close()
    for c in cells:
        if c["state"] == "unsure" and random.random() < .5:
            c.update(state="sprouted", score=.95)
    return dict(model_version=r["model_version"], grid=dict(rows=r["rows"], cols=r["cols"]), thresholds=dict(empty=.3, sprouted=.7),
                flag_reason=None, cells=cells), None, None


def cart(url="http://127.0.0.1:8000", pause=1.5):
    """Plays the cart in front of a server started with --simulated: QR codes, tray photos, sensors, live pictures."""
    import httpx
    def refused(r):
        """The clear message of the server, in place of a technical one."""
        if r.is_error:
            r.read()
            x = r.json() if "json" in r.headers.get("content-type", "") else {}
            raise SystemExit(f"{x.get('message') or r.text[:200]} {x.get('advice') or ''} (n° {x.get('number')}, {r.status_code}, {r.request.url.path})")
    c = httpx.Client(base_url=url, timeout=30, params=dict(device="cart-01"), event_hooks=dict(response=[refused]))
    pause = float(pause)                                        # seconds per tray
    todo = [o for o in c.get("/orders").raise_for_status().json() if o["last"]]
    for o in todo:
        c.post("/photos", files=dict(file=("qr.png", c.get(f"/orders/{o['id']}/qr.png").content))).raise_for_status()
        print(o["id"], o["species"])
        for t in c.get(f"/passes/{o['last']['pass_id']}").json()["trays"]:
            photo = c.get(f"/scans/{t['scan_id']}/photo").content
            for _ in range(max(1, round(pause / .5))):
                c.post("/live", content=photo).raise_for_status()
                time.sleep(min(pause, .5))
            c.post("/readings", json=[dict(kind=k, value=o["last"][k], unit=u) for k, u in
                                      (("air_temperature", "°C"), ("air_humidity", "%")) if o["last"][k] is not None]).raise_for_status()
            print("  ", c.post("/photos", files=dict(file=("tray.jpg", photo))).raise_for_status().json()["message"])
    print(c.post("/round/end").json()["status"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--cart"]:
        import httpx
        try:
            sys.exit(cart(*sys.argv[2:4]))
        except httpx.TransportError as e:
            sys.exit(f"Le serveur ne répond pas : démarrez-le d'abord avec server.py --simulated. ({type(e).__name__})")
    con = main()
    print({t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("orders", "passes", "scans", "cells", "readings")})
    print("to check:", [tuple(r) for r in con.execute("SELECT order_id, day, problem FROM passes WHERE status = 'to_check'")])
    for oid in ("CMD-2026-101", "CMD-2026-104"):
        print(oid)
        for r in con.execute("SELECT * FROM order_changes WHERE order_id = ? ORDER BY day", (oid,)):
            f = lambda v, s: "   -  " if v is None else format(v, s)
            print(f"  {r['day']} age {r['age_days']:2}  {r['rate']:6.1%} ({f(r['rate_change'], '+6.1%')})  {r['air_temperature']:.1f} °C "
                  f"({f(r['temperature_change'], '+.1f')})  {r['air_humidity']:.0f} %  { {1: '', 0: 'another model', None: 'nothing to compare'}[r['comparable']]}")
