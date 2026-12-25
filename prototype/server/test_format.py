"""Check the data format: python prototype/server/test_format.py"""
import copy
import json
import tempfile
from pathlib import Path

import simulate
import store

HERE = Path(__file__).resolve().parent
REAL = json.loads((HERE / "example_result.json").read_text(encoding="utf-8"))     # really made by count_auto.py
T = "2026-12-24T07:30:{:02}Z".format


def fails(f, *a):
    try:
        f(*a)
    except ValueError:
        return True
    return False


def small(fixed=1):
    con = store.connect(":memory:")
    con.execute("INSERT INTO devices VALUES ('phone','phone')")
    con.execute("INSERT INTO crops VALUES (1,'pepper',.85,11)")
    who = store.customer(con, "Test", "000")
    con.executemany("INSERT INTO orders (id, qr_code, customer_id, crop_id, seed_source, quantity, sown_on, expected_trays, fixed_positions)"
                    f" VALUES (?,?,{who},1,'nursery',50,'2026-12-20',?,?)",
                    [("A", "QR-A", 2, fixed), ("B", "QR-B", 1, fixed)])
    return con


def one_pass(con, qr, day, trays):
    p = store.open_pass(con, qr, "phone", day, day + "T07:30:00Z")
    for i, r in enumerate(trays, 1):
        store.add_scan(con, p, i, f"{day}T07:30:{i:02}Z", r, reason="not sure", model="x")
    store.close_pass(con, p, day + "T07:31:00Z")
    return p


def all_as(state, version=None):
    r = copy.deepcopy(REAL)
    for c in r["cells"]:
        if c["state"] != "cut":
            c["state"] = state
    r["model_version"] = version or r["model_version"]
    return r


def test_real_result():
    con = small()
    one_pass(con, "QR-A", "2026-12-24", [REAL, REAL])
    d = con.execute("SELECT * FROM order_days").fetchone()
    assert (d["sprouted"], d["unsure"], d["visible"]) == (2 * REAL["count"], 2 * REAL["unsure_cells"], 2 * REAL["visible_cells"])
    assert d["age_days"] == 4 and abs(d["rate"] - REAL["emergence_rate"]) < .001


def test_qr_codes():
    con = small()
    assert fails(one_pass, con, "QR-?", "2026-12-24", [])
    con.execute("UPDATE orders SET delivered_on = '2026-12-23' WHERE id = 'B'")
    assert fails(one_pass, con, "QR-B", "2026-12-24", [])


def test_missed_qr_code():
    con = small()
    p = one_pass(con, "QR-A", "2026-12-24", [REAL, REAL, all_as("empty")])
    assert con.execute("SELECT status FROM passes").fetchone()[0] == "to_check"
    assert not con.execute("SELECT * FROM order_days").fetchall()                 # wrong numbers are never shown
    store.split_pass(con, p, 2, "QR-B")
    assert {r["order_id"]: (r["trays_seen"], r["sprouted"]) for r in con.execute("SELECT * FROM order_days")} == \
        {"A": (2, 2 * REAL["count"]), "B": (1, 0)}


def test_refused_tray_does_not_change_the_comparison():
    for fixed, change in ((1, 0), (0, None)):
        con = small(fixed)
        one_pass(con, "QR-A", "2026-12-23", [all_as("sprouted"), all_as("empty")])
        one_pass(con, "QR-A", "2026-12-24", [all_as("sprouted"), None])
        r = con.execute("SELECT * FROM order_changes ORDER BY day DESC").fetchone()
        assert r["rate"] == 1 and r["rate_change"] == change                      # 50 % -> 100 % would be false


def test_new_model():
    con = small()
    one_pass(con, "QR-A", "2026-12-23", [all_as("empty", "m1")] * 2)
    one_pass(con, "QR-A", "2026-12-24", [all_as("sprouted", "m2")] * 2)
    last = "SELECT * FROM order_changes ORDER BY day DESC"
    assert con.execute(last).fetchone()["comparable"] == 0
    for s in con.execute("SELECT id FROM scans WHERE taken_at < '2026-12-24'").fetchall():      # count the old photos again
        store.add_result(con, s[0], T(50), all_as("empty", "m2"))
    assert con.execute(last).fetchone()["comparable"] == 1
    assert con.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 6                        # nothing was lost


def test_correction_survives_a_new_model():
    con = small()
    p = one_pass(con, "QR-B", "2026-12-24", [all_as("empty", "m1")])
    c = next(c for c in REAL["cells"] if c["state"] != "cut")
    store.label_cell(con, f"{p}-1", c["row"], c["col"], "sprouted", "me", T(40))
    store.add_result(con, f"{p}-1", T(50), all_as("empty", "m2"))
    assert con.execute("SELECT sprouted FROM order_days").fetchone()[0] == 1


def test_customer_and_quantity():
    con = small()
    assert store.customer(con, "Test", "000", "1 Example Street") == 1 and store.customer(con, "Test", "111") == 2
    assert con.execute("SELECT address FROM customers WHERE id = 1").fetchone()[0] == "1 Example Street"
    one_pass(con, "QR-A", "2026-12-24", [REAL, REAL])
    assert con.execute("SELECT plants_missing FROM order_days").fetchone()[0] == 50 - 2 * REAL["count"]


def test_nothing_shown_before_every_photo_is_counted():
    con = small()
    p = store.open_pass(con, "QR-A", "phone", "2026-12-24", T(0))
    store.add_scan(con, p, 1, T(1), REAL)
    store.add_scan(con, p, 2, T(2), None)
    store.close_pass(con, p, T(3))
    assert not con.execute("SELECT * FROM order_days").fetchall()
    store.add_result(con, f"{p}-2", T(4), REAL)
    assert con.execute("SELECT trays_counted FROM order_days").fetchone()[0] == 2


def test_simulation():
    with tempfile.TemporaryDirectory() as d:
        con = simulate.main(Path(d) / "s.db")
        assert [tuple(r) for r in con.execute("SELECT order_id, problem FROM passes WHERE status = 'to_check'")] == \
            [("CMD-2026-101", "18 trays seen, 10 expected")]
        temp = {r[0]: r[1] for r in con.execute("SELECT order_id, AVG(air_temperature) FROM order_days GROUP BY 1")}
        assert temp["CMD-2026-104"] < temp["CMD-2026-101"] - 3
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        con.close()


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok ", name)
