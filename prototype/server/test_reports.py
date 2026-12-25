"""Check the numbers and conclusions of the reports: python prototype/server/test_reports.py"""
import tempfile
from datetime import date
from pathlib import Path

import reports
import simulate
import store

TODAY = date(2026, 12, 25)


def nursery(*orders):
    """orders: (id, species, source, quantity, planted, sown, [(day, sprouted, empty, unsure) of its single tray], more fields)"""
    con = store.connect(":memory:")
    con.execute("INSERT INTO devices VALUES ('phone','phone')")
    who = store.customer(con, "Test", "000")
    for oid, species, source, quantity, planted, sown, days, *more in orders:
        con.execute("INSERT OR IGNORE INTO crops (name, expected_rate, expected_days) VALUES (?,.9,8)", (species,))
        con.execute("INSERT INTO orders (id, qr_code, customer_id, crop_id, seed_source, quantity, seeds_planted, sown_on, expected_trays) VALUES (?,?,?,?,?,?,?,?,1)",
                    (oid, "QR-" + oid, who, store.crop(con, species), source, quantity, planted, sown))
        for day, *n in days:
            states = [s for s, k in zip(("sprouted", "empty", "unsure"), n) for _ in range(k)]
            r = dict(model_version="m", grid=dict(rows=1, cols=len(states)), thresholds=dict(empty=.3, sprouted=.7), cells=[
                dict(row=1, col=i + 1, score=.5, state=s) for i, s in enumerate(states)])
            p = store.open_pass(con, "QR-" + oid, "phone", day, day + "T07:00:00Z")
            store.add_scan(con, p, 1, day + "T07:00:01Z", r)
            store.close_pass(con, p, day + "T07:01:00Z")
        for k, v in (more[0] if more else {}).items():
            con.execute(f"UPDATE orders SET {k} = ? WHERE id = ?", (v, oid))
    return con


def report(con, period="2026-12"):
    return reports.period_report(con, period, TODAY)


def test_periods():
    assert [str(x) for x in reports.bounds("2026-W52")] == ["2026-12-21", "2026-12-27", "week"]
    assert [str(x) for x in reports.bounds("2026-02")] == ["2026-02-01", "2026-02-28", "month"]
    assert str(reports.bounds("2026-12")[1]) == "2026-12-31"
    for bad in ("2026", "2026-13", "2026-W54", "2026-02-30", "x"):
        try:
            reports.bounds(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_levels():
    con = nursery(*[(k, "tomato", "nursery", 100, 200, "2026-12-01", [("2026-12-20", n, 200 - n, 0)]) for k, n in
                    dict(reached=100, near=96, short=90, far=85).items()],
                  ("growing", "tomato", "nursery", 100, 200, "2026-12-18", [("2026-12-20", 1, 199, 0)]), ("no_data", "tomato", "nursery", 100, 200, "2026-12-01", []))
    r = report(con)
    assert all(l["order_id"] == l["level"] for l in r["orders"]), [(l["order_id"], l["level"]) for l in r["orders"]]
    assert [l["order_id"] for l in r["act"]] == ["far", "short"]                  # the worst first
    assert (r["totals"]["judged"], r["totals"]["reached"]) == (4, 1)


def test_numbers_of_an_order():
    con = nursery(("A", "tomato", "nursery", 100, 120, "2026-12-01", [("2026-12-20", 70, 25, 5)]))
    l = report(con)["orders"][0]
    assert (l["seeds_planted"], l["cells"], l["plants"], l["empty"], l["unsure"], l["missing"], l["mismatch"]) == (120, 100, 70, 25, 5, 30, True)


def test_why_plants_are_missing():
    say = lambda planted, sprouted, empty: report(nursery(("A", "tomato", "nursery", 100, planted, "2026-12-01", [("2026-12-20", sprouted, empty, 0)])))["orders"][0]["reason"]
    assert say(100, 85, 15).startswith("Trop peu semé") and say(120, 60, 60).startswith("Levée faible") and "photographié" in say(120, 85, 5) and say(120, 105, 15) is None


def test_seeds_are_compared_inside_a_species_only():
    d = "2026-12-20"
    pepper, lettuce = ("P", "pepper", "customer", 50, 100, "2026-12-01", [(d, 60, 40, 0)]), ("L", "lettuce", "nursery", 50, 100, "2026-12-01", [(d, 95, 5, 0)])
    assert "Pas assez de données" in report(nursery(pepper, lettuce))["conclusions"][-1]
    old = ("OLD", "pepper", "nursery", 50, 100, "2026-09-05", [("2026-09-25", 92, 8, 0)], dict(delivered_on="2026-10-01", delivered_quantity=50))
    says = report(nursery(pepper, lettuce, old))["conclusions"][-1]
    assert "OLD" in says and "5 septembre" in says and "92 %" in says and "Trop peu de commandes" in says
    many = [(f"{s}{i}", "pepper", s, 50, 100, "2026-12-01", [(d, n, 100 - n, 0)]) for s, n in (("customer", 70), ("nursery", 90)) for i in range(5)]
    assert "90 % en moyenne sur 5 commandes, contre 70 %" in report(nursery(*many))["conclusions"][-1]


def test_one_bad_order_is_not_a_bad_species():
    x = lambda k, n: (k, "tomato", "nursery", 50, 100, "2026-12-01", [("2026-12-20", n, 100 - n, 0)])
    assert not any("moins bien" in s for s in report(nursery(x("A", 90), x("B", 50)))["conclusions"])
    assert any("moins bien" in s for s in report(nursery(x("A", 60), x("B", 50)))["conclusions"])


def test_the_past_is_told_as_it_was():
    con = nursery(("A", "tomato", "nursery", 100, 200, "2026-11-10", [("2026-11-25", 50, 150, 0), ("2026-12-05", 100, 100, 0)], dict(delivered_on="2026-12-06", delivered_quantity=80, score=3)))
    nov, dec = report(con, "2026-11")["orders"][0], report(con)["orders"][0]
    assert (nov["missing"], nov["delivered_on"], nov["score"]) == (50, None, None) and (dec["missing"], dec["delivered_on"]) == (20, "2026-12-06")
    assert not report(con, "2026-10")["orders"]


def test_days_without_data():
    con = nursery(("A", "tomato", "nursery", 100, 200, "2026-12-20", [("2026-12-21", 1, 199, 0), ("2026-12-23", 1, 199, 0)]))
    assert report(con)["no_data_days"] == ["2026-12-20", "2026-12-22", "2026-12-24"]                 # not before sowing, not today, not the future
    assert reports.order_report(con, "A", TODAY)["no_data_days"] == ["2026-12-20", "2026-12-22", "2026-12-24"]
    assert reports.order_report(con, "nothing") is None


def test_simulated_nursery():
    with tempfile.TemporaryDirectory() as d:
        con = simulate.main(Path(d) / "s.db", history=True, sensors=False)
        assert con.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 0
        r = reports.period_report(con, "2026-12", date(2026, 12, 15))
        assert [l["order_id"] for l in r["act"]] == ["CMD-2026-104"] and len(r["conclusions"]) <= 3 and r["to_check"][0]["order_id"] == "CMD-2026-101"
        con.close()


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok ", name)
