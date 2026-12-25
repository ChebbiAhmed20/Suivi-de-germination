"""The server: orders, QR codes, tray photos, sensors, and the website (folder ../interface, built with npm run build).

    python prototype/server/server.py                 # this PC only: http://127.0.0.1:8000
    python prototype/server/server.py --lan           # also phones on the same Wi-Fi; asks for a password
    python prototype/server/server.py --simulated     # with the invented orders of simulate.py
    python prototype/server/server.py --backup F:/copy   # also copies everything there once a day

The page /docs shows every function and lets you try it.
"""
import log                                              # first: an error in the lines below is written too

if __name__ == "__main__":
    log.catch_all(log.Log(log.Path(__file__).resolve().parent / "data" / "logs"))

import argparse
import asyncio
import hashlib
import io
import json
import logging
import os
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import qrcode
from fastapi import Depends, FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from PIL import UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as HTTPError
from starlette.requests import ClientDisconnect

import backup
import pictures
import reports
import store
import vision

SITE = store.HERE.parent / "interface" / "dist"
MAX_PHOTO = 30_000_000
MAX_LIVE = 3_000_000                                    # one picture of the live video
LIVE = 10                                               # seconds without a picture: the video has stopped
SILENT = timedelta(minutes=30)                          # a round with no news for so long is no longer running


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def mean(values):
    v = [x for x in values if x is not None]
    return sum(v) / len(v) if v else None


class Customer(BaseModel):
    name: str = Field(min_length=1)
    phone: str = Field(min_length=3)
    address: str | None = None


class NewOrder(BaseModel):
    customer: Customer
    species: str = Field(min_length=1, examples=["tomato"])
    variety: str | None = None
    seed_source: Literal["customer", "nursery"] = Field(description="who brought the seeds")
    quantity: int = Field(gt=0, description="number of plants ordered")
    seeds_planted: int = Field(gt=0, description="seeds sown, all trays together, one per cell")
    wanted: str | None = Field(None, description="what the customer wants to receive")
    sown_on: date
    due_on: date | None = None
    expected_trays: int = Field(gt=0)


class Crop(BaseModel):
    expected_rate: float = Field(gt=0, le=1)
    expected_days: int = Field(gt=0)


class Delivery(BaseModel):
    delivered_quantity: int = Field(ge=0, description="plants really given to the customer")
    score: int = Field(ge=1, le=5, description="1 very bad, 5 excellent")
    note: str | None = Field(None, max_length=2000)


class Note(BaseModel):
    text: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class Reading(BaseModel):
    kind: str = Field(examples=["air_temperature"])
    value: float
    unit: str = Field(examples=["°C"])
    measured_at: datetime | None = None


class Label(BaseModel):
    row: int
    col: int
    state: Literal["sprouted", "empty", "unsure"]


class PageError(BaseModel):
    """An error seen by a page or, later, by the cart."""
    text: str = Field(min_length=1, max_length=1000, description="technical text")
    trace: str | None = Field(None, max_length=6000)
    page: str | None = Field(None, max_length=200, description="address in the website")
    device: str | None = Field(None, max_length=60)
    at: datetime | None = Field(None, description="when it happened, if it is sent later")


class Split(BaseModel):
    after: int = Field(gt=0, description="last tray that really belongs to this order")
    qr_code: str


def make_app(data, password=None, count=vision.count, simulated=False, copy_to=None, journal=None):
    data = Path(data)
    journal = journal or log.Log(data / "logs", show=False)
    (data / "photos").mkdir(parents=True, exist_ok=True)
    db = data / "nursery.db"
    store.connect(db).close()
    work, stop = threading.Event(), threading.Event()
    live = {}                                           # device -> (time, last picture). Never written on the disk

    def worker():
        """Counts the waiting photos one by one: the graphics card holds one job at a time.
        The waiting list is the database itself, so nothing is lost when the server stops."""
        con = None
        while not stop.is_set():
            try:
                con = con or store.connect(db)
                if not next_photo(con):
                    work.wait(5)
                    work.clear()
            except Exception as e:                      # the database is busy or the disk is full: wait, never stop counting for good
                journal.error("vision", e)
                if con:
                    con.close()
                con = None
                stop.wait(5)
        if con:
            con.close()

    def next_photo(con):
        """Counts one photo. False = nothing is waiting."""
        s = con.execute("SELECT s.id, m.path FROM scans s JOIN media m ON m.id = s.photo_id WHERE NOT EXISTS"
                        " (SELECT 1 FROM results r WHERE r.scan_id = s.id) ORDER BY s.taken_at, s.id LIMIT 1").fetchone()
        if s is None:
            return False
        path, start = data / s["path"], time.monotonic()
        about = dict(scan=s["id"], order=path.name.split("_")[0])
        try:
            r, reason, straight = count(path)
            if straight is not None:
                straight.save(path.with_suffix(".straight.jpg"), quality=90)
        except Exception as e:                      # one bad photo must not stop the others
            line = journal.error("vision", e, **about)
            r, reason = None, f"error: {type(e).__name__} (n° {line['id']})"
        else:
            if r is None or r.get("flag_reason"):
                journal.warning("vision", reason or r["flag_reason"], **about)
            else:
                journal.info("vision", f"Photo comptée en {time.monotonic() - start:.1f} s", **about)
        with con:
            store.add_result(con, s["id"], now(), r, reason, vision.VERSION)
        return True

    def copier():
        """One copy a day. A disk that is not there is tried again every 10 minutes."""
        while not stop.is_set():
            try:
                if not any(p.stem.endswith(str(date.today())) for p in backup.copies(copy_to)):
                    journal.info("backup", f"Copie de sécurité faite : {backup.save(data, copy_to).name}")
            except Exception as e:
                journal.error("backup", e)
            stop.wait(600)

    @asynccontextmanager
    async def life(app):
        others = [logging.getLogger(n) for n in ("uvicorn.error", "asyncio", "py.warnings")]
        handler = log.Handler(journal)
        for x in others:
            x.addHandler(handler)
        journal.info("server", "Serveur démarré" + (" avec des commandes inventées" if simulated else ""))
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        if copy_to:
            threading.Thread(target=copier, daemon=True).start()
        yield
        stop.set(), work.set()
        t.join(30)
        journal.info("server", "Serveur arrêté")
        for x in others:
            x.removeHandler(handler)

    basic = HTTPBasic(auto_error=False)

    def person(c: HTTPBasicCredentials | None = Depends(basic)):
        if password and not (c and secrets.compare_digest(c.password.encode(), password.encode())):
            raise HTTPException(401, "password needed", {"WWW-Authenticate": "Basic"})
        return c.username if c else "local"

    def base():
        con = store.connect(db, any_thread=True)
        try:
            with con:                                   # everything is saved, or nothing when an error happens
                yield con
        finally:
            con.close()

    app = FastAPI(title="Germination", lifespan=life, dependencies=[Depends(person)], docs_url=None, redoc_url=None, openapi_url=None)

    def refuse(request, status, what, detail=None, headers=None, fields=None):
        """Every error leaves by here: one line in the log, and an answer with a clear message, what to do, and the number of the line.
        what = the exception or the technical text. detail = what programs read, unchanged."""
        path = request.url.path
        order = re.search(r"CMD-\d{4}-\d+", path)
        about = dict(method=request.method, path=path, status=status, order=order and order[0], fields=fields)
        first = status == 401 and "authorization" not in request.headers           # every browser asks once without the password
        quiet = first or request.method == "HEAD" or what == "no video now" or status == 404 and re.search(r"favicon|apple-touch|\.well-known|\.map$", path)
        if quiet:
            code, message, advice = log.explain(str(what))
            line = dict(id=None, code=code, message=message, advice=advice)
        else:
            line = (journal.error if status >= 500 else journal.warning)("server", what, **about)
        return JSONResponse(dict(detail=detail if detail is not None else "server error", code=line["code"], message=line["message"], advice=line["advice"],
                                 number=line["id"], fields=fields), status, headers)

    @app.exception_handler(HTTPError)
    async def known_error(request: Request, e: HTTPError):
        return refuse(request, e.status_code, str(e.detail), e.detail, e.headers)

    @app.exception_handler(RequestValidationError)
    async def wrong_field(request: Request, e: RequestValidationError):
        """The log gets the names of the fields, never what the person typed."""
        fields = [".".join(str(x) for x in d["loc"][1:]) or str(d["loc"][0]) for d in e.errors()]
        return refuse(request, 422, "wrong field: " + ", ".join(f"{f} ({d['type']})" for f, d in zip(fields, e.errors())),
                      jsonable_encoder([{k: d[k] for k in ("type", "loc", "msg")} for d in e.errors()]), fields=fields)

    @app.middleware("http")
    async def same_site(request: Request, call_next):
        """Another website open in the same browser must not be able to change anything here. And no error leaves without a line in the log."""
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD") and origin and origin.split("://")[-1] != request.headers.get("host"):
            return refuse(request, 403, "request from another website", "request from another website")
        try:
            return await call_next(request)
        except ClientDisconnect as e:
            return refuse(request, 400, f"ClientDisconnect {e}", "the sending was cut")
        except Exception as e:
            return refuse(request, 503 if "locked" in str(e) else 500, e)

    @app.get("/", include_in_schema=False)
    def website():
        if not (SITE / "index.html").exists():
            return RedirectResponse("/docs")            # the website is not built yet
        return FileResponse(SITE / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/site/{name}", include_in_schema=False)
    def website_file(name: str):
        path = SITE / "site" / name
        if path.parent != SITE / "site" or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, headers={"Cache-Control": "max-age=31536000, immutable"})

    @app.get("/openapi.json", include_in_schema=False)
    def schema():
        return app.openapi()

    @app.get("/docs", include_in_schema=False)
    def docs():
        from fastapi.openapi.docs import get_swagger_ui_html
        return get_swagger_ui_html(openapi_url="/openapi.json", title="Germination")

    def one(con, sql, *a, name):
        r = con.execute(sql, a).fetchone()
        if r is None:
            raise HTTPException(404, f"{name} not found")
        return dict(r)

    def tried(f, *a):
        try:
            return f(*a)
        except ValueError as e:
            raise HTTPException(409, str(e))

    ORDER = reports.ORDER

    def with_state(con, o, last=None):
        """Adds the last day and one word: delivered, to_check, never_scanned, growing (too young to judge), late (sprouts
        less than its species should), short (too few plants for the customer), normal."""
        last = last or con.execute("SELECT * FROM order_changes WHERE order_id = ? ORDER BY day DESC LIMIT 1", (o["id"],)).fetchone()
        check = con.execute("SELECT COUNT(*) FROM passes WHERE order_id = ? AND status = 'to_check'", (o["id"],)).fetchone()[0]
        o["last"] = dict(last) if last else None
        o["due"] = due = reports.due(o, last)
        late = due and o["expected_rate"] and last["rate"] < reports.LATE * o["expected_rate"]
        o["state"] = ("delivered" if o["delivered_on"] else "to_check" if check else "never_scanned" if not last else
                      "growing" if not due else "late" if late else "short" if last["plants_missing"] else "normal")
        return o

    def all_orders(con, where="", *a):
        last = {r["order_id"]: r for r in con.execute("SELECT * FROM order_changes ORDER BY day")}
        return [with_state(con, dict(r), last.get(r["id"])) for r in con.execute(f"{ORDER} {where} ORDER BY o.id DESC", a).fetchall()]

    # orders ---------------------------------------------------------------------------------
    def fields(con, n):
        """The columns that a person types."""
        return dict(customer_id=store.customer(con, n.customer.name.strip(), n.customer.phone.strip(), n.customer.address),
                    crop_id=store.crop(con, n.species.strip().lower()), variety=n.variety, seed_source=n.seed_source, quantity=n.quantity,
                    wanted=n.wanted, sown_on=str(n.sown_on), due_on=str(n.due_on) if n.due_on else None, expected_trays=n.expected_trays,
                    seeds_planted=n.seeds_planted)

    @app.post("/orders", status_code=201, tags=["orders"])
    def create_order(n: NewOrder, con=Depends(base)):
        """Creates the order and its QR code."""
        year = f"CMD-{date.today().year}-"
        con.execute("BEGIN IMMEDIATE")                  # two people at the same moment never get the same number
        last = con.execute("SELECT MAX(CAST(SUBSTR(id, ?) AS INTEGER)) FROM orders WHERE id LIKE ?", (len(year) + 1, year + "%")).fetchone()[0]
        oid = f"{year}{(last or 0) + 1:03}"
        con.execute("INSERT INTO orders (id, qr_code, customer_id, crop_id, variety, seed_source, quantity, wanted, sown_on, due_on,"
                    " expected_trays, seeds_planted) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (oid, f"{oid}:{secrets.token_hex(4)}", *fields(con, n).values()))
        journal.info("server", "Commande créée", order=oid)
        return with_state(con, one(con, ORDER + " WHERE o.id = ?", oid, name="order"))

    @app.put("/orders/{oid}", tags=["orders"])
    def correct_order(oid: str, n: NewOrder, con=Depends(base)):
        """Corrects an order that is not delivered yet. Its QR code stays the same."""
        if one(con, "SELECT delivered_on FROM orders WHERE id = ?", oid, name="order")["delivered_on"]:
            raise HTTPException(409, "this order is already delivered")
        first = con.execute("SELECT MIN(day) FROM passes WHERE order_id = ? AND status <> 'rejected'", (oid,)).fetchone()[0]
        if first and str(n.sown_on) > first:
            raise HTTPException(409, f"sown after its first round, {first}")
        store.update_order(con, oid, **fields(con, n))
        journal.info("server", "Commande corrigée", order=oid)
        return with_state(con, one(con, ORDER + " WHERE o.id = ?", oid, name="order"))

    @app.get("/orders", tags=["orders"])
    def list_orders(delivered: bool = False, con=Depends(base)):
        return all_orders(con, "" if delivered else "WHERE o.delivered_on IS NULL")

    @app.get("/orders/{oid}", tags=["orders"])
    def get_order(oid: str, con=Depends(base)):
        """The order, its germination day by day with temperature and humidity, and its passes."""
        o = with_state(con, one(con, ORDER + " WHERE o.id = ?", oid, name="order"))
        o["days"] = [dict(r) for r in con.execute("SELECT * FROM order_changes WHERE order_id = ? ORDER BY day", (oid,))]
        o["others_temperature"] = con.execute("SELECT AVG(air_temperature) FROM order_days WHERE day = ? AND order_id <> ?",
                                              (o["last"]["day"], oid)).fetchone()[0] if o["last"] else None
        o["trays"] = [dict(r) for r in con.execute(     # the last day, to show its photos
            "SELECT scan_id, position, counted, sprouted, unsure, visible FROM tray_counts WHERE pass_id = ? ORDER BY position",
            (o["last"]["pass_id"],))] if o["last"] else []
        o["passes"] = [dict(r) for r in con.execute(
            "SELECT p.*, COUNT(s.id) AS trays, SUM(s.id IS NOT NULL AND r.id IS NULL) AS waiting FROM passes p LEFT JOIN scans s ON s.pass_id = p.id"
            " LEFT JOIN results r ON r.scan_id = s.id AND r.is_current = 1 WHERE order_id = ? GROUP BY p.id ORDER BY p.id DESC", (oid,))]
        o["notes"] = reports.note_list(con, "n.order_id = ?", oid)
        o["now"] = reports.line(o, con.execute("SELECT * FROM order_days WHERE order_id = ? ORDER BY day DESC LIMIT 1", (oid,)).fetchone(), str(date.today()))
        return o

    @app.get("/orders/{oid}/report", tags=["reports"])
    def order_report(oid: str, con=Depends(base)):
        """The life of one order: its dates, the conclusions, the days without data."""
        r = reports.order_report(con, oid)
        if r is None:
            raise HTTPException(404, "order not found")
        return r

    @app.get("/reports/{period}", tags=["reports"])
    def period_report(period: str, con=Depends(base)):
        """2026-12-24 = one day, 2026-W52 = one week, 2026-12 = one month. Calculated now, nothing is stored."""
        try:
            return reports.period_report(con, period)
        except ValueError as e:
            raise HTTPException(422, str(e))

    @app.get("/orders/{oid}/qr.png", tags=["orders"])
    def qr(oid: str, con=Depends(base)):
        """The QR code to print and put in front of the trays."""
        out = io.BytesIO()
        code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, box_size=14, border=4)
        code.add_data(one(con, "SELECT qr_code FROM orders WHERE id = ?", oid, name="order")["qr_code"])
        code.make_image().save(out)
        return Response(out.getvalue(), media_type="image/png")

    @app.get("/orders/{oid}/unsure", tags=["orders"])
    def unsure(oid: str, limit: int = 6, con=Depends(base)):
        """The cells of the last day that the vision was not sure about and that nobody has decided yet."""
        rows = con.execute(
            "SELECT s.id AS scan_id, s.position, c.row, c.col FROM scans s JOIN results r ON r.scan_id = s.id AND r.is_current = 1 AND r.counted = 1"
            " JOIN cells c ON c.result_id = r.id LEFT JOIN cell_labels l ON l.scan_id = s.id AND l.row = c.row AND l.col = c.col"
            " AND l.rows = r.rows AND l.cols = r.cols WHERE COALESCE(l.state, c.state) = 'unsure' AND s.pass_id ="
            " (SELECT pass_id FROM order_days WHERE order_id = ? ORDER BY day DESC LIMIT 1) ORDER BY s.position, c.row, c.col", (oid,)).fetchall()
        return dict(total=len(rows), cells=[dict(r) for r in rows[:limit]])

    @app.post("/orders/{oid}/deliver", tags=["orders"])
    def deliver(oid: str, d: Delivery, con=Depends(base), who=Depends(person)):
        """The customer has the plants: the QR code stops working. The score and the note are kept to learn from them later."""
        one(con, "SELECT id FROM orders WHERE id = ?", oid, name="order")
        done = con.execute("UPDATE orders SET delivered_on = ?, delivered_quantity = ?, score = ?, closing_note = ?, closed_by = ?"
                           " WHERE id = ? AND delivered_on IS NULL",
                           (str(date.today()), d.delivered_quantity, d.score, (d.note or "").strip() or None, who, oid)).rowcount
        if not done:
            raise HTTPException(409, "this order is already delivered")
        for p in con.execute("SELECT id FROM passes WHERE order_id = ? AND status = 'open'", (oid,)).fetchall():
            close(con, p[0], oid)
        journal.info("server", "Commande livrée", order=oid)
        return with_state(con, one(con, ORDER + " WHERE o.id = ?", oid, name="order"))

    @app.post("/orders/{oid}/notes", status_code=201, tags=["orders"])
    def note(oid: str, n: Note, con=Depends(base), who=Depends(person)):
        one(con, "SELECT id FROM orders WHERE id = ?", oid, name="order")
        return dict(id=store.add_note(con, n.text.strip(), str(date.today()), now(), who, oid))

    @app.post("/days/{day}/notes", status_code=201, tags=["round"])
    def day_note(day: date, n: Note, con=Depends(base), who=Depends(person)):
        """A note on the round of this day, not on one order."""
        return dict(id=store.add_note(con, n.text.strip(), str(day), now(), who))

    @app.delete("/notes/{nid}", status_code=204, tags=["orders"])
    def delete_note(nid: int, con=Depends(base)):
        one(con, "SELECT id FROM notes WHERE id = ?", nid, name="note")
        con.execute("DELETE FROM notes WHERE id = ?", (nid,))

    @app.get("/species", tags=["orders"])
    def list_species(con=Depends(base)):
        return [dict(r) for r in con.execute("SELECT name, expected_rate, expected_days FROM crops ORDER BY name")]

    @app.put("/species/{name}", tags=["orders"])
    def species(name: str, c: Crop, con=Depends(base)):
        """What to expect of a species. Without it, an order is never called late."""
        con.execute("UPDATE crops SET expected_rate = ?, expected_days = ? WHERE id = ?",
                    (c.expected_rate, c.expected_days, store.crop(con, name.strip().lower())))

    # the round ------------------------------------------------------------------------------
    def close(con, pid, oid):
        ok = store.close_pass(con, pid, now())
        if not ok:
            journal.warning("round", con.execute("SELECT problem FROM passes WHERE id = ?", (pid,)).fetchone()[0], order=oid)
        return ok

    def current(con, device):
        return con.execute("SELECT * FROM passes WHERE device_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (device,)).fetchone()

    @app.post("/photos", tags=["round"])
    def photo(file: UploadFile, device: str = "phone", con=Depends(base)):
        """Send every photo here. A photo with a QR code starts its order; the next photos are its trays, one tray per photo."""
        raw = file.file.read(MAX_PHOTO + 1)
        if len(raw) > MAX_PHOTO:
            raise HTTPException(413, "photo larger than 30 MB")
        try:
            img = vision.load(io.BytesIO(raw))
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(415, "not a photo we can read (use JPG or PNG)")
        con.execute("BEGIN IMMEDIATE")
        con.execute("INSERT OR IGNORE INTO devices VALUES (?, ?)", (device, "cart" if device.startswith("cart") else "phone"))
        p, code = current(con, device), vision.read_qr(img)
        if code:
            o = con.execute("SELECT id FROM orders WHERE qr_code = ?", (code,)).fetchone()
            if p and o and p["order_id"] == o["id"]:
                return dict(kind="qr_code", order_id=o["id"], pass_id=p["id"], message="this order is already open")
            new = tried(store.open_pass, con, code, device, str(date.today()), now())
            if p:
                close(con, p["id"], p["order_id"])
            journal.info("round", "Code QR lu", order=o["id"], device=device)
            return dict(kind="qr_code", order_id=o["id"], pass_id=new, message="now photograph its trays")
        if p is None:
            raise HTTPException(409, "no order is open: photograph a QR code first")
        k = con.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM scans WHERE pass_id = ?", (p["id"],)).fetchone()[0]
        mid = secrets.token_hex(8)
        path = f"photos/{date.today()}/{p['order_id']}_{k:02}_{mid}.{'png' if raw[:4] == b'\x89PNG' else 'jpg'}"
        (data / path).parent.mkdir(exist_ok=True)
        (data / path).write_bytes(raw)
        con.execute("INSERT INTO media (id, kind, path, sha256, bytes, device_id, taken_at) VALUES (?,'photo',?,?,?,?,?)",
                    (mid, path, hashlib.sha256(raw).hexdigest(), len(raw), device, now()))
        scan = store.add_scan(con, p["id"], k, now(), None, mid)
        n = one(con, "SELECT expected_trays FROM orders WHERE id = ?", p["order_id"], name="order")["expected_trays"]
        con.commit()
        work.set()
        journal.info("round", f"Photo reçue : plateau {k} sur {n}", order=p["order_id"], scan=scan, device=device)
        return dict(kind="tray", order_id=p["order_id"], pass_id=p["id"], scan_id=scan, position=k, expected=n, message=f"tray {k} of {n}")

    @app.post("/round/end", tags=["round"])
    def end_round(device: str = "phone", con=Depends(base)):
        """After the last tray of the last order."""
        p = current(con, device)
        if p is None:
            raise HTTPException(409, "no order is open")
        ok = close(con, p["id"], p["order_id"])
        journal.info("round", "Tournée terminée", order=p["order_id"], device=device)
        return one(con, "SELECT * FROM passes WHERE id = ?", p["id"], name="pass") | dict(ok=ok)

    @app.post("/passes/{pid}/split", tags=["round"])
    def split(pid: int, s: Split, con=Depends(base)):
        """Repairs a missed QR code: the trays after `after` go to another order."""
        one(con, "SELECT id FROM passes WHERE id = ? AND status = 'to_check'", pid, name="pass to check")
        return dict(new_pass=tried(store.split_pass, con, pid, s.after, s.qr_code))

    @app.post("/passes/{pid}/decide", tags=["round"])
    def decide(pid: int, good: bool, con=Depends(base)):
        """A person looked at a pass with a wrong number of trays: keep it, or leave it out."""
        one(con, "SELECT id FROM passes WHERE id = ? AND status = 'to_check'", pid, name="pass to check")
        con.execute("UPDATE passes SET status = ? WHERE id = ?", ("checked" if good else "rejected", pid))

    @app.post("/readings", status_code=201, tags=["round"])
    def readings(rows: list[Reading], device: str = "cart-01", con=Depends(base)):
        """Sensors. On the cart they are linked to the open order; a fixed sensor sends its own device name."""
        con.execute("INSERT OR IGNORE INTO devices VALUES (?, ?)", (device, "cart" if device.startswith("cart") else "sensor"))
        p = current(con, device)
        for r in rows:
            at = r.measured_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if r.measured_at else now()
            store.add_reading(con, device, r.kind, r.value, r.unit, at, p["id"] if p else None)
        return dict(saved=len(rows), order_id=p["order_id"] if p else None)

    @app.post("/live", status_code=204, tags=["round"])
    async def live_in(request: Request, device: str = "cart-01"):
        """The camera sends its video here, one JPG after the other (2 to 5 a second are enough). Only the last one is kept."""
        raw = b""
        async for part in request.stream():
            raw += part
            if len(raw) > MAX_LIVE:
                raise HTTPException(413, "picture larger than 3 MB")
        if raw[:2] != b"\xff\xd8":
            raise HTTPException(415, "not a JPG")
        if device not in live and len(live) >= 20:
            raise HTTPException(429, "too many cameras")
        live[device] = (time.monotonic(), raw)

    def filming(device):
        return device in live and time.monotonic() - live[device][0] < LIVE

    @app.get("/live/{device}", tags=["round"])
    def live_out(device: str):
        """The video, for an <img>. It ends when the camera stops sending."""
        if not filming(device):
            raise HTTPException(404, "no video now")

        async def video():
            sent = 0
            while filming(device) and not stop.is_set():
                at, raw = live[device]
                if at != sent:
                    sent = at
                    yield b"--picture\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n" % (len(raw), raw)
                await asyncio.sleep(.1)
        return StreamingResponse(video(), media_type="multipart/x-mixed-replace; boundary=picture", headers={"Cache-Control": "no-store"})

    # what the supervisor sees ---------------------------------------------------------------
    def rounds(passes):
        """Groups the passes of one day: a round is a chain of QR codes read by the same device."""
        out = []
        for p in passes:
            r = next((r for r in reversed(out) if r["device"] == p["device_id"]), None)
            if r and r["ended_at"] and abs(when(p["started_at"]) - when(r["ended_at"])) < timedelta(minutes=1):
                r["ended_at"] = p["ended_at"]
                r["passes"].append(p)
            else:
                out.append(dict(device=p["device_id"], started_at=p["started_at"], ended_at=p["ended_at"], passes=[p]))
        return out

    def one_day(con, day):
        """What the rounds of this day saw: one line per order, and the totals."""
        passes = [dict(p) for p in con.execute(
            "SELECT p.*, o.expected_trays, c.name AS species, k.name AS customer_name, o.quantity, (SELECT COUNT(*) FROM scans WHERE pass_id = p.id) AS trays"
            " FROM passes p JOIN orders o ON o.id = p.order_id JOIN crops c ON c.id = o.crop_id JOIN customers k ON k.id = o.customer_id"
            " WHERE p.day = ? AND p.status <> 'rejected' ORDER BY p.started_at, p.id", (day,))]
        found = {r["order_id"]: dict(r) for r in con.execute("SELECT * FROM order_changes WHERE day = ?", (day,))}
        orders = {}
        for p in passes:                                # the last pass of an order wins
            orders[p["order_id"]] = dict(order_id=p["order_id"], species=p["species"], customer_name=p["customer_name"], quantity=p["quantity"],
                                         status=p["status"], trays=p["trays"], expected_trays=p["expected_trays"], day=found.get(p["order_id"]))
        d = [o["day"] for o in orders.values() if o["day"]]
        return dict(day=day, rounds=[{k: v for k, v in r.items() if k != "passes"} for r in rounds(passes)], orders=list(orders.values()),
                    totals=dict(orders=len(orders), trays=sum(p["trays"] for p in passes), to_check=sum(p["status"] == "to_check" for p in passes),
                                not_counted=sum(x["trays_seen"] - x["trays_counted"] for x in d), new_plants=sum(x["new_plants"] or 0 for x in d),
                                air_temperature=mean(x["air_temperature"] for x in d), air_humidity=mean(x["air_humidity"] for x in d)))

    @app.get("/round", tags=["supervisor"])
    def the_round(con=Depends(base)):
        """Is a round happening now? And what did the last finished one do?"""
        out = dict(running=None, unfinished=None, last=None)
        p = con.execute("SELECT * FROM passes WHERE status = 'open' ORDER BY id DESC LIMIT 1").fetchone()
        if p:
            tray = con.execute("SELECT id, position, taken_at FROM scans WHERE pass_id = ? ORDER BY position DESC LIMIT 1", (p["id"],)).fetchone()
            same = con.execute("SELECT * FROM passes WHERE device_id = ? AND day = ? ORDER BY started_at, id", (p["device_id"], p["day"])).fetchall()
            r = rounds([dict(x) for x in same])[-1]
            news = when(tray["taken_at"] if tray else p["started_at"])
            if filming(p["device_id"]) or datetime.now(timezone.utc) - news < SILENT:
                o = one(con, ORDER + " WHERE o.id = ?", p["order_id"], name="order")
                seen = list(dict.fromkeys(x["order_id"] for x in r["passes"][:-1]))
                short = {x["id"]: dict(id=x["id"], species=x["species"], customer_name=x["customer_name"])
                         for x in con.execute(ORDER + " WHERE o.delivered_on IS NULL ORDER BY o.id")}
                sensors = {k: v for k, v in con.execute("SELECT kind, value FROM readings WHERE pass_id = ? ORDER BY id", (p["id"],))}
                out["running"] = dict(device=p["device_id"], started_at=r["started_at"], order=dict(id=o["id"], species=o["species"], customer_name=o["customer_name"]),
                                      tray=tray["position"] if tray else 0, trays=o["expected_trays"], sensors=sensors,
                                      done=[short[x] for x in seen if x in short and x != o["id"]],
                                      next=[v for k, v in short.items() if k not in seen and k != o["id"]],
                                      video=filming(p["device_id"]), last_photo=tray["id"] if tray else None)
            else:
                out["unfinished"] = dict(device=p["device_id"], started_at=r["started_at"])
        for d in con.execute("SELECT DISTINCT day FROM passes WHERE status NOT IN ('open','rejected') ORDER BY day DESC LIMIT 2").fetchall():
            x = one_day(con, d["day"])
            if any(r["ended_at"] for r in x["rounds"]):
                out["last"] = x
                break
        return out

    @app.get("/days", tags=["supervisor"])
    def days(con=Depends(base)):
        """Every day with a round, for the calendar. problem = trays not counted, or a pass to check."""
        bad = {r["day"] for r in con.execute("SELECT DISTINCT day FROM order_days WHERE trays_counted < trays_seen")}
        return [dict(day=r["day"], problem=bool(r["bad"]) or r["day"] in bad) for r in con.execute(
            "SELECT day, SUM(status = 'to_check') AS bad FROM passes WHERE status <> 'rejected' GROUP BY day ORDER BY day")]

    @app.get("/days/{day}", tags=["supervisor"])
    def get_day(day: date, con=Depends(base)):
        return one_day(con, str(day)) | dict(notes=reports.note_list(con, "n.day = ?", str(day)), delivered=all_orders(con, "WHERE o.delivered_on = ?", str(day)))

    @app.get("/summary/{period}", tags=["supervisor"])
    def summary(period: str, con=Depends(base)):
        """2026-12 = one month, day by day. 2026 = one year, month by month."""
        if not (period.replace("-", "").isdigit() and len(period) in (4, 7)):
            raise HTTPException(422, "write 2026 or 2026-12")
        by_day = {}
        for r in con.execute("SELECT day, new_plants, air_temperature, air_humidity FROM order_changes WHERE day LIKE ? ORDER BY day", (period + "%",)):
            by_day.setdefault(r["day"], []).append(r)
        done = all_orders(con, "WHERE o.delivered_on LIKE ?", period + "%")
        months = {}
        for o in done:
            m = months.setdefault(o["delivered_on"][:7], dict(orders=0, plants=0))
            m["orders"], m["plants"] = m["orders"] + 1, m["plants"] + (o["delivered_quantity"] or 0)
        species = [dict(name=s, orders=len(x), rate=mean(o["last"]["rate"] for o in x if o["last"]), score=mean(o["score"] for o in x))
                   for s in sorted({o["species"] for o in done}) for x in [[o for o in done if o["species"] == s]]]
        return dict(period=period, delivered=done, months=months, species=species, score=mean(o["score"] for o in done),
                    rounds=con.execute("SELECT COUNT(DISTINCT day) FROM passes WHERE status <> 'rejected' AND day LIKE ?", (period + "%",)).fetchone()[0],
                    days=[dict(day=d, new_plants=sum(r["new_plants"] or 0 for r in x), air_temperature=mean(r["air_temperature"] for r in x),
                               air_humidity=mean(r["air_humidity"] for r in x)) for d, x in by_day.items()])

    # one tray -------------------------------------------------------------------------------
    @app.get("/passes/{pid}", tags=["trays"])
    def get_pass(pid: int, con=Depends(base)):
        p = one(con, "SELECT * FROM passes WHERE id = ?", pid, name="pass")
        p["trays"] = [dict(r) for r in con.execute(
            "SELECT s.id AS scan_id, s.position, t.counted, t.reason, t.sprouted, t.empty, t.unsure, t.visible, t.counted IS NULL AS waiting"
            " FROM scans s LEFT JOIN tray_counts t ON t.scan_id = s.id WHERE s.pass_id = ? ORDER BY s.position", (pid,))]
        return p

    @app.get("/scans/{sid}", tags=["trays"])
    def get_scan(sid: str, con=Depends(base)):
        """Everything needed to draw the tray: the corners in the photo, and each cell with its score."""
        s = one(con, "SELECT s.*, p.order_id, p.day FROM scans s JOIN passes p ON p.id = s.pass_id WHERE s.id = ?", sid, name="tray")
        r = con.execute("SELECT * FROM results WHERE scan_id = ? AND is_current = 1", (sid,)).fetchone()
        s["photo"] = f"/scans/{sid}/photo"
        s["result"] = dict(r) | dict(corners=json.loads(r["corners"] or "null")) if r else None
        s["cells"] = [dict(c) for c in con.execute(
            "SELECT c.row, c.col, c.score, c.state AS model_state, COALESCE(l.state, c.state) AS state, l.by_user AS corrected_by FROM cells c"
            " JOIN results r ON r.id = c.result_id LEFT JOIN cell_labels l ON l.scan_id = r.scan_id AND l.row = c.row AND l.col = c.col"
            " AND l.rows = r.rows AND l.cols = r.cols WHERE r.id = ? ORDER BY c.row, c.col", (r["id"],))] if r else []
        return s

    @app.get("/scans/{sid}/photo", tags=["trays"])
    def scan_photo(sid: str, con=Depends(base)):
        path = photo_file(con, sid)
        if path is None and simulated:
            return Response(pictures.jpg(grid_photo(con, sid)[0]), media_type="image/jpeg")
        if path is None:
            raise HTTPException(404, "photo not found")
        return FileResponse(path)

    def photo_file(con, sid):
        path = data / one(con, "SELECT m.path FROM scans s JOIN media m ON m.id = s.photo_id WHERE s.id = ?", sid, name="photo")["path"]
        straight = path.with_suffix(".straight.jpg")
        return straight if straight.exists() else path if path.exists() else None

    def grid_photo(con, sid):
        """The photo, the corners of its grid, rows, columns and cells. Invented orders get a drawing."""
        s = get_scan(sid, con)
        g, path = s["result"], photo_file(con, sid)
        known = g and g["counted"]
        if path is None and simulated:
            r, c = (g["rows"], g["cols"]) if known else (8, 13)
            return pictures.drawn(r, c, s["cells"]), pictures.drawn_corners(r, c) if known else None, r, c, s["cells"]
        img = pictures.read(path) if path else None
        if img is None:
            raise HTTPException(404, "photo not found")
        corners = (g["corners"] or simulated and pictures.drawn_corners(g["rows"], g["cols"])) if known else None
        return img, corners, *((g["rows"], g["cols"]) if known else (1, 1)), s["cells"]

    @app.get("/scans/{sid}/picture", tags=["trays"])
    def scan_picture(sid: str, width: int = 700, con=Depends(base)):
        """The photo with every cell outlined: green sprouted, red empty, orange not sure."""
        img, corners, rows, cols, cells = grid_photo(con, sid)
        out = pictures.tray(img, corners or [[0, 0], [1, 0], [1, 1], [0, 1]], rows, cols, cells if corners else [], min(max(width, 100), 2400))
        return Response(pictures.jpg(out), media_type="image/jpeg", headers={"Cache-Control": "no-cache"})

    @app.get("/scans/{sid}/cells/{row}/{col}", tags=["trays"])
    def cell_picture(sid: str, row: int, col: int, con=Depends(base)):
        img, corners, rows, cols, _ = grid_photo(con, sid)
        if not corners or not (1 <= row <= rows and 1 <= col <= cols):
            raise HTTPException(404, "this cell is not in the grid")
        return Response(pictures.jpg(pictures.cell(img, corners, rows, cols, row, col)), media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})

    @app.post("/scans/{sid}/cells", tags=["trays"])
    def correct(sid: str, c: Label, con=Depends(base), who=Depends(person)):
        """A person corrects a cell. The answer of the model is kept beside it, for a later training."""
        g = one(con, "SELECT rows, cols FROM results WHERE scan_id = ? AND is_current = 1 AND counted = 1", sid, name="counted tray")
        if not (1 <= c.row <= g["rows"] and 1 <= c.col <= g["cols"]):
            raise HTTPException(422, "this cell is not in the grid")
        store.label_cell(con, sid, c.row, c.col, c.state, who, now())

    # the log --------------------------------------------------------------------------------
    sent = []                                           # when the pages sent an error, to refuse a flood

    @app.get("/logs", tags=["maintenance"])
    def logs(level: Literal["info", "warning", "error"] = "info", limit: int = Query(200, ge=1, le=1000), number: str | None = None):
        """The last lines, newest first. level = the least serious to show; number = one error."""
        return journal.read(level, limit, number)

    @app.post("/logs", status_code=201, tags=["maintenance"])
    def page_error(e: PageError):
        """An error that happened in a page, on the PC or a phone: the server cannot see it alone."""
        t = time.monotonic()
        sent[:] = [x for x in sent if t - x < 60]
        if len(sent) >= 30:
            raise HTTPException(429, "too many errors sent by the pages")
        sent.append(t)
        text = e.text if e.text.startswith("no answer from the server") else f"page: {e.text}"
        line = journal.error("page", text, trace=e.trace, path=e.page, device=e.device, happened=e.at and e.at.astimezone().isoformat(timespec="seconds"))
        return dict(number=line["id"], message=line["message"], advice=line["advice"])

    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lan", action="store_true", help="also reachable by phones on the same Wi-Fi")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--simulated", action="store_true", help="use the invented orders")
    ap.add_argument("--sensors", action="store_true", help="with --simulated: also invent temperature and humidity, as the cart will send")
    ap.add_argument("--backup", metavar="FOLDER", help="copy the database and photos there once a day; use another disk")
    a = ap.parse_args()
    data, password = store.HERE / "data", os.environ.get("NURSERY_PASSWORD")
    if a.lan and not password:
        import getpass
        password = getpass.getpass("Password for the phones (it protects the customers' data): ")
    if a.lan and len(password) < 8:
        raise SystemExit("The password needs at least 8 characters.")
    if a.simulated:
        import simulate
        data = data / "simulated"
        log.catch_all(log.Log(data / "logs"))
        simulate.main(data / "nursery.db", start=date.today() - timedelta(simulate.DAYS - 1), history=True, sensors=a.sensors).close()
    import uvicorn
    extra = dict(count=simulate.count, simulated=True) if a.simulated else {}
    journal = log.Log(data / "logs")
    log.catch_all(journal)
    print(f"Open http://127.0.0.1:{a.port}    log: {journal.path}")
    uvicorn.run(make_app(data, password, copy_to=a.backup, journal=journal, **extra), access_log=False, host="0.0.0.0" if a.lan else "127.0.0.1", port=a.port)


if __name__ == "__main__":
    main()
