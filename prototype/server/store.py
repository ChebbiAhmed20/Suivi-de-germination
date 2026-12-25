"""Read and write the database. The only file that the vision, the server and the simulator share.

    con = connect("data/simulated.db")
    p = open_pass(con, "QR-118", "cart-01", "2026-12-24", "2026-12-24T07:30:00Z")
    add_scan(con, p, 1, "2026-12-24T07:30:12Z", result)      # result = JSON of count_auto.py, or None if refused
    close_pass(con, p, "2026-12-24T07:33:00Z")
"""
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent


FORMAT = 3                                                     # number of the format in schema.sql


def connect(path, any_thread=False):
    new = str(path) == ":memory:" or not Path(path).exists()
    con = sqlite3.connect(path, timeout=30, check_same_thread=not any_thread)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if new:
        con.execute("PRAGMA journal_mode = WAL")               # the website can read while a photo is being saved
        con.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
        con.execute(f"PRAGMA user_version = {FORMAT}")
    elif con.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
        con.close()
        raise RuntimeError(f"{path} was made with another version of the format: keep it, and convert it before using it")
    return con


def customer(con, name, phone, address=None):
    """The number of this customer; the same name and phone are the same customer."""
    con.execute("INSERT INTO customers (name, phone, address) VALUES (?,?,?) ON CONFLICT (name, phone)"
                " DO UPDATE SET address = COALESCE(excluded.address, address)", (name, phone, address))
    return con.execute("SELECT id FROM customers WHERE name = ? AND phone = ?", (name, phone)).fetchone()[0]


def crop(con, name):
    con.execute("INSERT OR IGNORE INTO crops (name) VALUES (?)", (name,))
    return con.execute("SELECT id FROM crops WHERE name = ?", (name,)).fetchone()[0]


def open_pass(con, qr_code, device, day, at):
    """The camera read a QR code: the trays that follow belong to this order."""
    o = con.execute("SELECT id, delivered_on FROM orders WHERE qr_code = ?", (qr_code,)).fetchone()
    if o is None:
        raise ValueError(f"unknown QR code: {qr_code}")
    if o["delivered_on"]:
        raise ValueError(f"order {o['id']} was delivered on {o['delivered_on']}")
    return con.execute("INSERT INTO passes (order_id, device_id, day, started_at) VALUES (?,?,?,?)",
                       (o["id"], device, day, at)).lastrowid


def add_scan(con, pass_id, position, at, result, photo_id=None, reason=None, model=None):
    scan = f"{pass_id}-{position}"
    con.execute("INSERT INTO scans (id, pass_id, position, photo_id, taken_at) VALUES (?,?,?,?,?)",
                (scan, pass_id, position, photo_id, at))
    if result or reason:                                       # neither: the photo waits for the vision
        add_result(con, scan, at, result, reason, model)
    return scan


def add_result(con, scan, at, result, reason=None, model=None):
    """Keep the answer of the vision. A newer model adds a line and becomes the current one; the old stays."""
    version = result["model_version"] if result else model
    con.execute("INSERT OR IGNORE INTO models (version, created_at) VALUES (?,?)", (version, at))
    con.execute("UPDATE results SET is_current = 0 WHERE scan_id = ?", (scan,))
    g, t = (result["grid"], result["thresholds"]) if result else ({}, {})
    r = con.execute("INSERT INTO results (scan_id, model_version, created_at, counted, reason, rows, cols, low, high,"
                    " corners, lens) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (scan, version, at, int(bool(result)), result.get("flag_reason") if result else reason,
                     g.get("rows"), g.get("cols"), t.get("empty"), t.get("sprouted"),
                     json.dumps(result.get("tray_corners")) if result else None, result.get("lens") or 0 if result else 0)).lastrowid
    if result:
        con.executemany("INSERT INTO cells VALUES (?,?,?,?,?)",
                        [(r, c["row"], c["col"], c["score"], c["state"]) for c in result["cells"]])
        recount(con, r)
    return r


def recount(con, result):
    """Write the totals of a tray beside its result, so that a page never has to read every cell again."""
    con.execute("UPDATE results SET (sprouted, empty, unsure) = (SELECT SUM(s = 'sprouted'), SUM(s = 'empty'), SUM(s = 'unsure') FROM"
                " (SELECT COALESCE(l.state, c.state) AS s FROM cells c JOIN results r ON r.id = c.result_id LEFT JOIN cell_labels l"
                " ON l.scan_id = r.scan_id AND l.row = c.row AND l.col = c.col AND l.rows = r.rows AND l.cols = r.cols"
                " WHERE c.result_id = ?1)) WHERE id = ?1", (result,))


def close_pass(con, pass_id, at):
    """The next QR code was read. A wrong number of trays usually means a QR code was missed: ask a person."""
    seen, expected = con.execute("SELECT (SELECT COUNT(*) FROM scans WHERE pass_id = p.id), o.expected_trays"
                                 " FROM passes p JOIN orders o ON o.id = p.order_id WHERE p.id = ?", (pass_id,)).fetchone()
    ok = seen == expected
    con.execute("UPDATE passes SET ended_at = ?, status = ?, problem = ? WHERE id = ?",
                (at, "ok" if ok else "to_check", None if ok else f"{seen} trays seen, {expected} expected", pass_id))
    return ok


def split_pass(con, pass_id, last_position, qr_code):
    """Repair a missed QR code: the trays after last_position belong to another order. Returns the new pass."""
    p = con.execute("SELECT * FROM passes WHERE id = ?", (pass_id,)).fetchone()
    first = con.execute("SELECT MIN(taken_at) FROM scans WHERE pass_id = ? AND position > ?", (pass_id, last_position)).fetchone()[0]
    if first is None:
        raise ValueError("no tray after this position")
    new = open_pass(con, qr_code, p["device_id"], p["day"], first)
    con.execute("UPDATE scans SET pass_id = ?, position = position - ? WHERE pass_id = ? AND position > ?",
                (new, last_position, pass_id, last_position))
    con.execute("UPDATE readings SET pass_id = ? WHERE pass_id = ? AND measured_at >= ?", (new, pass_id, first))
    close_pass(con, pass_id, first)
    close_pass(con, new, p["ended_at"])
    return new


def update_order(con, oid, **new):
    """Correct an order. Its rounds are checked again, because the number of trays may have changed."""
    old = con.execute("SELECT customer_id FROM orders WHERE id = ?", (oid,)).fetchone()[0]
    con.execute(f"UPDATE orders SET {', '.join(k + ' = ?' for k in new)} WHERE id = ?", (*new.values(), oid))
    con.execute("DELETE FROM customers WHERE id = ? AND id NOT IN (SELECT customer_id FROM orders)", (old,))     # a wrong name is not kept
    for p in con.execute("SELECT id, ended_at FROM passes WHERE order_id = ? AND status IN ('ok','to_check')", (oid,)).fetchall():
        close_pass(con, p["id"], p["ended_at"])


def add_note(con, text, day, at, author=None, order=None):
    return con.execute("INSERT INTO notes (order_id, day, author, text, at) VALUES (?,?,?,?,?)", (order, day, author, text, at)).lastrowid


def add_reading(con, device, kind, value, unit, at, pass_id=None):
    con.execute("INSERT INTO readings (device_id, pass_id, kind, value, unit, measured_at) VALUES (?,?,?,?,?,?)",
                (device, pass_id, kind, value, unit, at))


def label_cell(con, scan, row, col, state, user, at):
    """A person corrects a cell. The answer of the model is kept beside it."""
    g = con.execute("SELECT id, rows, cols FROM results WHERE scan_id = ? AND is_current = 1 AND counted = 1", (scan,)).fetchone()
    if g is None:
        raise ValueError("this tray was not counted: it has no grid to correct")
    con.execute("INSERT OR REPLACE INTO cell_labels VALUES (?,?,?,?,?,?,?,?)",
                (scan, row, col, g["rows"], g["cols"], state, user, at))
    recount(con, g["id"])
