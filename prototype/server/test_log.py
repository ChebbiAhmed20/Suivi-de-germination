"""python prototype/server/test_log.py    causes real errors, and checks that each one is written with a clear message."""
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import log
import server
import store
from test_server import ORDER, TRAY, fake, send, tilted, wait
from fastapi.testclient import TestClient


def start(**k):
    folder = Path(tempfile.mkdtemp())
    return folder, TestClient(server.make_app(folder, **dict(dict(count=fake), **k)))


def codes(c, **k):
    return [x.get("code") for x in c.get("/logs", params=k).json()]


def open_order(c):
    o = c.post("/orders", json=ORDER | dict(expected_trays=1)).json()
    return o, send(c, tilted(c.get(f"/orders/{o['id']}/qr.png").content)).json()["pass_id"]


def until(test, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return
        time.sleep(.1)
    raise AssertionError("it did not happen in time")


def test_known_errors():
    folder, c = start()
    with c:
        for answer, status, code in [(send(c, TRAY), 409, "TOURNEE-1"), (send(c, b"not a photo"), 415, "PHOTO-2"), (c.get("/orders/CMD-2026-999"), 404, "INTROUVABLE"),
                                     (c.get("/reports/hello"), 422, "SAISIE-2"), (c.get("/nothing/here"), 404, "INTROUVABLE"),
                                     (c.post("/round/end", headers=dict(origin="http://evil.example")), 403, "ACCES-2")]:
            x = answer.json()
            assert (answer.status_code, x["code"]) == (status, code) and x["message"] and x["advice"], x
            line = c.get("/logs", params=dict(number=x["number"])).json()
            assert len(line) == 1 and line[0]["status"] == status and line[0]["level"] == "warning"
        n = len(codes(c))
        assert c.get("/favicon.ico").status_code == 404 and c.get("/live/cart-01").status_code == 404 and len(codes(c)) == n      # normal, not errors


def test_nothing_personal_is_written():
    folder, c = start(password="secret-word")
    with c:
        assert c.get("/orders").status_code == 401 and not (folder / "logs" / "journal.jsonl").read_text(encoding="utf-8").count("ACCES-1")     # a browser always asks once
        assert c.get("/orders", auth=("Someone", "bad-word")).json()["code"] == "ACCES-1"
        c.auth = ("x", "secret-word")
        bad = c.post("/orders", json=ORDER | dict(quantity=0, customer=dict(name="Very Private Name", phone="1"))).json()
        assert bad["code"] == "SAISIE-1" and bad["fields"] == ["customer.phone", "quantity"], bad
        o = c.post("/orders", json=ORDER | dict(customer=dict(name="Very Private Name", phone="12 345 678"))).json()
        c.post(f"/orders/{o['id']}/notes", json=dict(text=""))
    text = (folder / "logs" / "journal.jsonl").read_text(encoding="utf-8")
    assert "Commande créée" in text and not [w for w in ("Private", "345", "secret-word", "bad-word", "Someone") if w in text]


def test_unexpected_error():
    folder, c = start()
    old, server.vision.load = server.vision.load, lambda f: 1 / 0
    try:
        with c:
            r = send(c, TRAY)
            assert r.status_code == 500 and r.json()["code"] == "INCONNUE"
            line = c.get("/logs", params=dict(level="error", number=r.json()["number"])).json()[0]
            assert "ZeroDivisionError" in line["detail"] and "test_log.py" in line["trace"] and line["path"] == "/photos"
    finally:
        server.vision.load = old


def test_a_photo_that_fails():
    def full(path):
        raise RuntimeError("CUDA out of memory. Tried to allocate 20 MiB")
    folder, c = start(count=full)
    with c:
        o, p = open_order(c)
        send(c, TRAY)
        reason = wait(c, p)["trays"][0]["reason"]
        line = next(x for x in c.get("/logs").json() if x.get("code") == "VISION-4")
        assert line["id"] in reason and line["order"] == o["id"] and "chatbot" in line["advice"]
        send(c, TRAY), c.post("/round/end")
        assert "TOURNEE-4" in codes(c, level="warning")                          # two trays, one expected
    folder, c = start(count=lambda path: (None, "no tray found", None))
    with c:
        o, p = open_order(c)
        send(c, TRAY), wait(c, p)
        assert "VISION-1" in codes(c)


def test_counting_goes_on_after_a_database_error():
    folder, c = start()
    real, times = store.add_result, []

    def busy(*a):
        times.append(1)
        if len(times) == 1:
            raise sqlite3.OperationalError("database is locked")
        return real(*a)
    store.add_result = busy
    try:
        with c:
            o, p = open_order(c)
            send(c, TRAY)
            assert wait(c, p)["trays"][0]["counted"] == 1 and "BASE-2" in codes(c, level="error")
    finally:
        store.add_result = real


def test_backup_that_fails():
    file = Path(tempfile.mkdtemp()) / "a file"
    file.write_text("x")
    folder, c = start(copy_to=file / "copies")                                   # a folder inside a file cannot exist
    with c:
        until(lambda: "COPIE-4" in codes(c, level="error"))


def test_errors_of_the_pages():
    folder, c = start()
    with c:
        r = c.post("/logs", json=dict(text="x is not a function", trace="at Order.jsx:12", page="#/commande/CMD-2026-101", device="phone-ab", at="2026-12-25T10:00:00Z"))
        assert r.status_code == 201
        line = c.get("/logs", params=dict(number=r.json()["number"])).json()[0]
        assert (line["code"], line["device"], line["trace"]) == ("PAGE-3", "phone-ab", "at Order.jsx:12") and line["happened"]
        got = [c.post("/logs", json=dict(text=f"error {i}")).status_code for i in range(40)]
        assert got.count(201) == 29 and got[-1] == 429


def test_every_known_text_has_a_message():
    """Each reason of the vision and each refusal of the server, read in their code: none may be "unknown"."""
    here = Path(server.__file__).parent
    vision = (here.parents[1] / "computer_vision/modele/v2/tray_v2.py").read_text(encoding="utf-8")
    texts = re.findall(r'(?:reason|\["why"\]) ?= ?f?"([^"]+)"', vision) + ["tray_incomplete", "no tray found", "several trays in the photo, only the largest was counted"]
    many = re.search(r'g\["why"\] = \((.*?)\)\n', vision, re.S)[1]
    texts += re.findall(r'"([a-z][a-z ]{7,})"', many)
    code = "".join((here / f).read_text(encoding="utf-8") for f in ("server.py", "store.py", "reports.py"))
    texts += re.findall(r'HTTPException\(\d+, f?"([^"]+)"', code) + re.findall(r'(?:ValueError|RuntimeError)\(f?"([^"]+)"', code)
    assert len(texts) > 25, texts
    texts = [re.sub(r"\{[^{}]*\}", "row", t) for t in texts]                        # f"a {x} may be missing"
    unknown = [t for t in texts if log.explain(t)[0] == "INCONNUE" and t != "no video now"]
    assert not unknown, unknown


def test_the_file():
    folder = Path(tempfile.mkdtemp())
    j = log.Log(folder, show=False)
    a, b = j.error("server", "database is locked"), j.error("server", "database is locked")
    assert a["id"] == b["id"] and len(j.read()) == 1                             # the same error again is only counted
    for i in range(9000):
        j.info("server", "x" * 600, n=i)
    files = sorted(folder.iterdir())
    assert len(files) == log.FILES and sum(f.stat().st_size for f in files) < 1.1 * log.SIZE * log.FILES
    with open(j.path, "a", encoding="utf-8") as f:
        f.write('{"id": "cut by a power fail')
    assert log.Log(folder, show=False).read(limit=3)[0]["n"] == 8999
    blocked = folder / "file"
    blocked.write_text("x")
    k = log.Log(blocked, show=False)                                             # nothing can be written there
    assert "not_saved" in k.error("server", "anything") and len(k.read()) == 1


def test_start_that_fails():
    """The real program, in its own window: old database, address already taken."""
    here = Path(server.__file__).parent
    old = Path(tempfile.mkdtemp())
    sqlite3.connect(old / "nursery.db").execute("CREATE TABLE x (a)").connection.close()
    code = f"import sys; sys.path.insert(0, {str(here)!r}); import log, server; j = log.Log({str(old / 'logs')!r}); log.catch_all(j); "
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code + f"server.make_app({str(old)!r}, journal=j)"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode and "BASE-1" in r.stderr and "Traceback" not in r.stderr, r.stderr
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        new = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", code + f"import uvicorn; uvicorn.run(server.make_app({new!r}, journal=j), port={s.getsockname()[1]}, log_level='warning')"],
                           capture_output=True, text=True, encoding="utf-8")
    assert r.returncode and "DEPART-1" in r.stderr, r.stderr


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for name, f in list(globals().items()):
        if name.startswith("test_") and (not sys.argv[1:] or name in sys.argv[1:]):
            f()
            print("ok ", name)
