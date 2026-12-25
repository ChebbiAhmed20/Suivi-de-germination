"""Check the server: python prototype/server/test_server.py           # quick, with a stand-in for the vision
                     python prototype/server/test_server.py --real a.jpg b.jpg   # the real models on your photos
                     python prototype/server/test_server.py test_round test_password   # only these tests
"""
import copy
import io
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

import backup
import server
import store

REAL = json.loads((store.HERE / "example_result.json").read_text(encoding="utf-8"))
ORDER = dict(customer=dict(name="Test Client", phone="00 000 000", address="1 Example Street"), species="Tomato", variety="Example",
             seed_source="customer", quantity=40, seeds_planted=80, wanted="Plants with 4 leaves", sown_on="2026-12-15", due_on="2027-01-10", expected_trays=2)


def fake(path):
    return copy.deepcopy(REAL), None, None


def tilted(png):
    """The QR code as a phone sees it: small, turned, in perspective, on a grey bench."""
    a = np.array(Image.open(io.BytesIO(png)).convert("RGB").resize((420, 420)))
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [420, 0], [420, 420], [0, 420]]), np.float32([[560, 330], [935, 390], [900, 790], [500, 720]]))
    return jpg(cv2.GaussianBlur(cv2.warpPerspective(a, H, (1600, 1200), borderValue=(120, 125, 118)), (3, 3), 0))


def jpg(a):
    out = io.BytesIO()
    Image.fromarray(a).save(out, "JPEG", quality=85)
    return out.getvalue()


TRAY = jpg(np.random.default_rng(0).integers(0, 255, (300, 400, 3), np.uint8))


def send(c, raw, **p):
    return c.post("/photos", files=dict(file=("x.jpg", raw)), params=p)


def wait(c, pid, seconds=30):
    for _ in range(seconds * 10):
        p = c.get(f"/passes/{pid}").json()
        if not any(t["waiting"] for t in p["trays"]):
            return p
        time.sleep(.1)
    raise AssertionError("the photos were not counted in time")


def client(count=fake, **k):
    return TestClient(server.make_app(tempfile.mkdtemp(), count=count, **k))


def test_round():
    with client() as c:
        assert send(c, TRAY).status_code == 409                                   # no order open yet
        a, b = c.post("/orders", json=ORDER).json(), c.post("/orders", json=ORDER | dict(expected_trays=1)).json()
        assert a["id"][-3:] == "001" and b["id"][-3:] == "002" and a["customer_id"] == b["customer_id"]
        assert (a["customer_name"], a["species"], a["seed_source"], a["quantity"], a["state"]) == ("Test Client", "tomato", "customer", 40, "never_scanned")
        qa, qb = (tilted(c.get(f"/orders/{o['id']}/qr.png").content) for o in (a, b))
        pa = send(c, qa, device="cart-01").json()
        assert pa["order_id"] == a["id"]
        assert send(c, TRAY, device="cart-01").json()["message"] == "tray 1 of 2"
        assert send(c, qa, device="cart-01").json()["pass_id"] == pa["pass_id"]   # the same QR code seen twice
        assert c.post("/readings", json=[dict(kind="air_temperature", value=22.5, unit="°C")]).json()["order_id"] == a["id"]
        send(c, TRAY, device="cart-01")
        assert send(c, TRAY, device="other").status_code == 409                   # another phone has its own round
        send(c, qb, device="cart-01"), send(c, TRAY, device="cart-01")
        assert c.post("/round/end", params=dict(device="cart-01")).json()["ok"]
        t = wait(c, pa["pass_id"])["trays"]
        assert [x["sprouted"] for x in t] == [REAL["count"]] * 2
        d = c.get(f"/orders/{a['id']}").json()["days"][-1]
        assert (d["air_temperature"], d["sprouted"], d["plants_missing"]) == (22.5, 2 * REAL["count"], max(0, 40 - 2 * REAL["count"]))
        s = c.get(f"/scans/{t[0]['scan_id']}").json()
        assert len(s["cells"]) == len(REAL["cells"]) and len(s["result"]["corners"]) == 4 and c.get(s["photo"]).content == TRAY
        x = next(k for k in s["cells"] if k["state"] == "empty")
        assert c.post(f"/scans/{s['id']}/cells", json=dict(row=x["row"], col=x["col"], state="sprouted")).status_code == 200
        assert c.get(f"/orders/{a['id']}").json()["days"][-1]["sprouted"] == 2 * REAL["count"] + 1
        assert c.post(f"/scans/{s['id']}/cells", json=dict(row=99, col=1, state="empty")).status_code == 422
        end = f"/orders/{a['id']}/deliver"
        assert [c.post(end, json=x).status_code for x in (dict(score=4), dict(delivered_quantity=40, score=6))] == [422, 422]
        o = c.post(end, json=dict(delivered_quantity=38, score=4, note=" good ")).json()
        assert (o["state"], o["delivered_quantity"], o["score"], o["closing_note"], o["closed_by"]) == ("delivered", 38, 4, "good", "local")
        assert c.post(end, json=dict(delivered_quantity=1, score=1)).status_code == 409             # never closed twice
        assert send(c, qa).status_code == 409                                     # its QR code no longer works
        assert [o["id"] for o in c.get("/orders").json()] == [b["id"]]


def test_missed_qr_code():
    with client() as c:
        a, b = c.post("/orders", json=ORDER).json(), c.post("/orders", json=ORDER | dict(expected_trays=1)).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()["pass_id"]
        for _ in range(3):
            send(c, TRAY)
        assert not c.post("/round/end").json()["ok"] and c.get(f"/orders/{a['id']}").json()["state"] == "to_check"
        wait(c, p)
        c.post(f"/passes/{p}/split", json=dict(after=2, qr_code=b["qr_code"])).raise_for_status()
        assert [c.get(f"/orders/{o['id']}").json()["last"]["trays_seen"] for o in (a, b)] == [2, 1]


def test_wrong_input():
    with client() as c:
        assert send(c, b"not a photo").status_code == 415
        for bad in (dict(seed_source="other"), dict(quantity=0), dict(customer=dict(name="", phone="1"))):
            assert c.post("/orders", json=ORDER | bad).status_code == 422
        assert c.get("/orders/nothing").status_code == 404


def test_late_order():
    with client() as c:
        c.put("/species/tomato", json=dict(expected_rate=1, expected_days=1))
        a = c.post("/orders", json=ORDER | dict(expected_trays=1)).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()["pass_id"]
        send(c, TRAY), c.post("/round/end"), wait(c, p)
        assert c.get("/orders").json()[0]["state"] == "late"
        c.put("/species/tomato", json=dict(expected_rate=REAL["emergence_rate"] + .02, expected_days=1))
        assert c.get("/orders").json()[0]["state"] == "short"                     # as expected, but 40 plants were ordered


def test_a_crash_of_the_vision_does_not_stop_the_server():
    n = []

    def breaks(path):
        n.append(1)
        if len(n) == 1:
            raise RuntimeError("wanted by the test")
        return fake(path)
    with client(breaks) as c:
        a = c.post("/orders", json=ORDER).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()["pass_id"]
        send(c, TRAY), send(c, TRAY)
        assert [t["counted"] for t in wait(c, p)["trays"]] == [0, 1]


def test_waiting_photos_survive_a_stop():
    d = tempfile.mkdtemp()
    with TestClient(server.make_app(d, count=fake)) as c:
        a = c.post("/orders", json=ORDER).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()["pass_id"]
        send(c, TRAY), wait(c, p)
    con = store.connect(Path(d) / "nursery.db")                                   # as if it stopped before counting
    with con:
        con.execute("DELETE FROM cells"), con.execute("DELETE FROM results")
    con.close()
    with TestClient(server.make_app(d, count=fake)) as c:
        assert wait(c, p)["trays"][0]["counted"] == 1


def test_supervisor():
    server.LIVE, before = .5, server.LIVE
    with client() as c:
        r = c.get("/round").json()
        assert r == dict(running=None, unfinished=None, last=None) and c.get("/days").json() == []
        a, b = c.post("/orders", json=ORDER).json(), c.post("/orders", json=ORDER | dict(expected_trays=1)).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content), device="cart-01").json()["pass_id"]
        c.post("/readings", json=[dict(kind="air_temperature", value=21, unit="°C"), dict(kind="plant_height", value=12, unit="mm")])
        send(c, TRAY, device="cart-01"), send(c, TRAY, device="cart-01")
        r = c.get("/round").json()["running"]
        assert (r["order"]["id"], r["tray"], r["trays"], r["video"], r["sensors"]["air_temperature"]) == (a["id"], 2, 2, False, 21)
        assert ([x["id"] for x in r["done"]], [x["id"] for x in r["next"]]) == ([], [b["id"]])
        assert c.get("/live/cart-01").status_code == 404 and c.post("/live", content=b"no").status_code == 415
        assert c.post("/live", content=TRAY).status_code == 204 and c.get("/round").json()["running"]["video"]
        v = c.get("/live/cart-01")                                                # ends by itself when the camera stops
        assert TRAY in v.content and v.headers["content-type"].startswith("multipart/x-mixed-replace")
        send(c, tilted(c.get(f"/orders/{b['id']}/qr.png").content), device="cart-01")
        assert [x["id"] for x in c.get("/round").json()["running"]["done"]] == [a["id"]]
        send(c, TRAY, device="cart-01"), c.post("/round/end", params=dict(device="cart-01"))
        wait(c, p), wait(c, p + 1)
        r = c.get("/round").json()
        t = r["last"]["totals"]
        assert r["running"] is None and len(r["last"]["rounds"]) == 1             # two orders, one round
        assert (t["orders"], t["trays"], t["not_counted"], t["new_plants"], t["air_temperature"]) == (2, 3, 0, 3 * REAL["count"], 21)
        day = r["last"]["day"]
        assert c.get("/days").json() == [dict(day=day, problem=False)] and c.get(f"/days/{day}").json()["totals"] == t
        o = c.get(f"/orders/{a['id']}").json()
        assert (o["last"]["plant_height"], o["last"]["new_plants"], len(o["trays"]), o["state"]) == (12, 2 * REAL["count"], 2, "growing")
        u = c.get(f"/orders/{a['id']}/unsure").json()
        assert u["total"] == 2 * REAL["unsure_cells"]
        x = u["cells"][0]
        assert Image.open(io.BytesIO(c.get(f"/scans/{x['scan_id']}/cells/{x['row']}/{x['col']}").content)).size == (240, 240)
        assert Image.open(io.BytesIO(c.get(f"/scans/{x['scan_id']}/picture?width=200").content)).width == 200
        c.post(f"/scans/{x['scan_id']}/cells", json=dict(row=x["row"], col=x["col"], state="sprouted"))
        assert c.get(f"/orders/{a['id']}/unsure").json()["total"] == u["total"] - 1
        assert c.get(f"/orders/{a['id']}").json()["last"]["plants"] == 2 * REAL["count"] + 1
        c.post(f"/orders/{a['id']}/deliver", json=dict(delivered_quantity=38, score=4))
        for period in (day[:7], day[:4]):
            s = c.get(f"/summary/{period}").json()
            assert (s["score"], s["months"], s["species"][0]["name"], s["rounds"]) == (4, {day[:7]: dict(orders=1, plants=38)}, "tomato", 1)
        assert c.get("/summary/x").status_code == 422
    server.LIVE = before


def test_a_forgotten_round_is_not_running():
    with client() as c:
        a = c.post("/orders", json=ORDER).json()
        send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content))
        server.SILENT, before = server.timedelta(0), server.SILENT
        r = c.get("/round").json()
        server.SILENT = before
        assert r["running"] is None and r["unfinished"]["device"] == "phone"


def test_a_tray_that_was_not_counted_is_estimated():
    n = []

    def second_refused(path):
        n.append(1)
        return fake(path) if len(n) == 1 else (None, "not sure", None)
    with client(second_refused) as c:
        a = c.post("/orders", json=ORDER).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()["pass_id"]
        send(c, TRAY), send(c, TRAY), c.post("/round/end"), wait(c, p)
        d = c.get(f"/orders/{a['id']}").json()["last"]
        assert (d["sprouted"], d["plants"], d["trays_counted"], d["trays_seen"]) == (REAL["count"], 2 * REAL["count"], 1, 2)
        assert c.get("/days").json()[0]["problem"]


def test_another_website_cannot_write():
    with client() as c:
        assert c.post("/orders", json=ORDER, headers=dict(Origin="http://bad.example")).status_code == 403
        assert c.post("/orders", json=ORDER, headers=dict(Origin="http://testserver")).status_code == 201


def test_password():
    with client(password="a-test-password") as c:
        assert [c.get(u).status_code for u in ("/", "/site/x.js", "/orders", "/round", "/live/cart-01", "/docs", "/openapi.json", "/scans/1-1/photo")] == [401] * 8
        assert c.get("/orders", auth=("me", "wrong")).status_code == 401 and c.get("/orders", auth=("me", "a-test-password")).status_code == 200


def scanned(c, order, trays=2):
    p = send(c, tilted(c.get(f"/orders/{order['id']}/qr.png").content)).json()["pass_id"]
    for _ in range(trays):
        send(c, TRAY)
    c.post("/round/end"), wait(c, p)


def test_correct_an_order():
    with client() as c:
        a = c.post("/orders", json=ORDER | dict(expected_trays=3)).json()
        scanned(c, a)
        assert c.get(f"/orders/{a['id']}").json()["state"] == "to_check"          # 2 trays seen, 3 typed by mistake
        new = ORDER | dict(customer=dict(name="Right Name", phone="111"), quantity=50, seeds_planted=90)
        assert c.put(f"/orders/{a['id']}", json=new | dict(sown_on="2999-01-01")).status_code == 409
        o = c.put(f"/orders/{a['id']}", json=new).json()
        assert (o["customer_name"], o["quantity"], o["seeds_planted"], o["qr_code"]) == ("Right Name", 50, 90, a["qr_code"]) and o["state"] != "to_check"
        assert c.get(f"/orders/{a['id']}").json()["now"]["seeds_planted"] == 90
        assert c.put("/orders/nothing", json=new).status_code == 404 and c.put(f"/orders/{a['id']}", json=new | dict(seeds_planted=0)).status_code == 422
        c.post(f"/orders/{a['id']}/deliver", json=dict(delivered_quantity=1, score=1))
        assert c.put(f"/orders/{a['id']}", json=new).status_code == 409


def test_notes_and_reports():
    with client() as c:
        day = str(server.date.today())
        assert c.get(f"/reports/{day}").json()["totals"]["orders"] == 0
        a = c.post("/orders", json=ORDER | dict(sown_on=day)).json()
        n = c.post(f"/orders/{a['id']}/notes", json=dict(text=" on the order ")).json()["id"]
        c.post(f"/days/{day}/notes", json=dict(text="on the round")).raise_for_status()
        assert c.post(f"/orders/{a['id']}/notes", json=dict(text="  ")).status_code == 422
        r = c.get(f"/reports/{day}").json()
        assert [x["text"] for x in r["notes"]] == ["on the order", "on the round"] and r["orders"][0]["level"] == "no_data" and r["no_data_days"] == [day]
        assert [x["text"] for x in c.get(f"/orders/{a['id']}").json()["notes"]] == ["on the order"] and len(c.get(f"/days/{day}").json()["notes"]) == 2
        assert c.delete(f"/notes/{n}").status_code == 204 and c.delete(f"/notes/{n}").status_code == 404
        scanned(c, a)
        x = c.get(f"/reports/{day[:7]}").json()["orders"][0]
        assert (x["plants"], x["level"], x["cells"]) == (2 * REAL["count"], "growing", 2 * REAL["visible_cells"])
        assert c.get(f"/orders/{a['id']}/report").json()["steps"][0]["name"] == "Semée"
        assert [c.get(u).status_code for u in ("/reports/2026-13", "/reports/2026-W60", "/reports/x", "/orders/x/report")] == [422, 422, 422, 404]


def test_backup_and_restore():
    d, copy, back = (Path(tempfile.mkdtemp()) for _ in range(3))
    with TestClient(server.make_app(d, count=fake, copy_to=copy / "auto")) as c:
        a = c.post("/orders", json=ORDER).json()
        scanned(c, a)
        for i in range(1, 10):
            backup.save(d, copy, f"2026-01-{i:02}")                               # while the server runs
        for _ in range(50):
            if backup.copies(copy / "auto"):
                break
            time.sleep(.1)
        assert backup.copies(copy / "auto")
    (copy / "my own file.db").write_text("x")
    backup.save(d, copy, "2026-01-10")
    assert len(backup.copies(copy)) == backup.KEEP and (copy / "my own file.db").exists()
    backup.restore(copy, back)
    try:
        backup.restore(copy, back)
        raise AssertionError("it replaced a folder that was not empty")
    except FileExistsError:
        pass
    with TestClient(server.make_app(back, count=fake)) as c:
        o = c.get(f"/orders/{a['id']}").json()
        assert o["last"]["sprouted"] == 2 * REAL["count"] and c.get(f"/scans/{o['trays'][0]['scan_id']}/photo").content == TRAY


def test_every_endpoint_is_in_the_documentation():
    text = (store.HERE.parent / "ARCHITECTURE.md").read_text(encoding="utf-8")
    written = {(m, re.sub(r"\{\w+\}", "{}", p)) for mark, m, p in re.findall(r"^\| (🟢|🟡|⚪) \| `(\w+) ([^`?]+)", text, re.M) if mark != "⚪"}
    real = {(m.upper(), re.sub(r"\{\w+\}", "{}", p)) for p, ways in server.make_app(tempfile.mkdtemp(), count=fake).openapi()["paths"].items() for m in ways}
    assert written == real, written ^ real
    marks = re.findall(r"^\| (🟢|🟡|⚪) \| `", text, re.M)
    assert "**Today: {} 🟢, {} 🟡, {} ⚪.**".format(*map(marks.count, "🟢🟡⚪")) in text, list(map(marks.count, "🟢🟡⚪"))


def real(photos):
    with TestClient(server.make_app(tempfile.mkdtemp())) as c:
        a = c.post("/orders", json=ORDER | dict(expected_trays=len(photos))).json()
        p = send(c, tilted(c.get(f"/orders/{a['id']}/qr.png").content)).json()
        print(p)
        t0 = time.time()
        for f in photos:
            print(send(c, Path(f).read_bytes()).json()["message"], f"{time.time() - t0:.1f} s")
        print(c.post("/round/end").json()["status"])
        for t in wait(c, p["pass_id"], 60)["trays"]:
            print({k: t[k] for k in ("position", "counted", "reason", "sprouted", "empty", "unsure")})
        print(f"counted after {time.time() - t0:.1f} s", {k: c.get(f"/orders/{a['id']}").json()["last"][k] for k in ("sprouted", "rate", "plants_missing", "trays_counted")})


if __name__ == "__main__":
    if sys.argv[1:2] == ["--real"]:
        real(sys.argv[2:])
    else:
        for name, f in list(globals().items()):
            if name.startswith("test_") and (not sys.argv[1:] or name in sys.argv[1:]):
                f()
                print("ok ", name)
