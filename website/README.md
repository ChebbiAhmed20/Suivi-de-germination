# The website

The supervisor sees every order of the nursery on a PC or phone: plants counted against plants ordered, growth curves, temperature and humidity, alerts, photos, and a report in PDF. A second page, for the phone, is used to photograph the trays.

![First page of the website](images/today.png)

*First page, with invented orders.*

| Folder or file | Content |
|---|---|
| [`interface/`](interface/) | The pages (React) |
| [`server/`](server/) | The server, the database and the simulated data: [README](server/README.md) |
| [`ENDPOINTS.md`](ENDPOINTS.md) | **Architecture, and every endpoint**: working, in development, or only an idea |

## Try it

From the main folder. Needs Python and Node.js.

```powershell
pip install fastapi uvicorn python-multipart qrcode opencv-python pillow numpy ultralytics
npm --prefix website/interface install
npm --prefix website/interface run build
python website/server/server.py --simulated
```

The first three lines are needed once; build again after each change of the pages. Then open:

| Address | For |
|---|---|
| <http://127.0.0.1:8000> | The supervisor |
| <http://127.0.0.1:8000/#/tournee> | The person who does the round with a phone |
| <http://127.0.0.1:8000/docs> | Every endpoint, with a button to try it (this page needs internet) |

| Other command | What it does |
|---|---|
| `python website/server/simulate.py --cart` | In a second window: an invented cart does a round, with live video |
| `python website/server/server.py` | Your own orders, empty at first |
| `python website/server/server.py --lan` | Also for phones on the same Wi-Fi, with a password |
| `npm --prefix website/interface run dev` | To change the pages and see the result at once, with the server running |

**The simulated data is invented**, also the link between temperature and sprouting: never draw conclusions from it.

## What we did

| Page | Content |
|---|---|
| Aujourd’hui | Is a round running, last round, orders in progress, calendar (each day opens its data) |
| Tournée en direct | Video of the cart, or its last photo, and the order it is at |
| Commandes, Nouvelle commande, Code QR | List and search, new order, QR code to print |
| Commande | Plants counted against ordered, alert, curves, photos, cells to decide, a round to repair |
| Rapport | The same on 2 pages, to save as PDF |
| Terminer | Plants delivered, score and note, kept to train an advice model later |
| Bilan | By day, month, year |
| Tournée (phone) | Photograph the QR code, then each tray |

**Checked on 24/12/2026:** every page on PC and phone size, a full simulated round of 50 trays, 20 automatic checks, and the real models on 2 public tray photos.

**Choices**

- The supervisor does not start a round: it starts when the first QR code is read. After 30 minutes without news it is no longer shown as running.
- The whole order is compared from day to day, not one tray or one cell.
- A tray that could not be counted is estimated from the other trays of the order, and the page says so.
- Everything runs on our own PC, without a paid service.

## What's left

| Priority | To do |
|---|---|
| **1** | Try it for real: a phone on the Wi-Fi, a printed QR code, our own trays |
| **1** | Automatic backup of the database and photos, correcting an order |
| 2 | One account per person (today: one password for all) |
| 2 | Alerts by email, settings page (limits, who receives alerts) |
| 2 | Page to correct any cell of a tray, notes on an order |
| 3 | Real sensors and the camera of the cart. **Plant height is invented today**: a camera looking down cannot measure it, it needs a distance sensor or a camera on the side |
| 3 | AI advice on our PC, once there are guides and real data |

The endpoint of each one is in [`ENDPOINTS.md`](ENDPOINTS.md).

**Names, phones and addresses are personal data.** They stay in `server/data/`, which is not in git.
