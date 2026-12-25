# The prototype

**The phone is the camera and the PC runs everything.** It proves the whole idea before anything is bought: photo, count, follow-up, report. The final version, with the cart, is in [`final_architecture/`](../final_architecture/README.md).

The supervisor sees every order of the nursery on a PC or phone: plants counted against plants ordered, growth curves, temperature and humidity, alerts, photos, and a report in PDF. A second page, for the phone, is used to photograph the trays.

![First page of the website](images/today.png)

*First page, with invented orders.*

| Folder or file | Content |
|---|---|
| [`interface/`](interface/) | The pages (React) |
| [`server/`](server/) | The server, the database, the reports, the backup and the invented data |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | **How it works inside:** the parts, the database, the rules, every endpoint |

## Try it

From the main folder. Needs Python and Node.js ([links and graphics card](../INSTALL.md#a-website-and-counting)).

```powershell
pip install -r requirements.txt
npm --prefix prototype/interface install
npm --prefix prototype/interface run build
python prototype/server/server.py --simulated
```

The first three lines are needed once; build again after each change of the pages. Then open:

| Address | For |
|---|---|
| <http://127.0.0.1:8000> | The supervisor |
| <http://127.0.0.1:8000/#/tournee> | The person who does the round with a phone |
| <http://127.0.0.1:8000/docs> | Every endpoint, with a button to try it (this page needs internet) |

| Other command | What it does |
|---|---|
| `python prototype/server/simulate.py --cart` | In a second window: an invented cart does a round, with live video |
| `python prototype/server/server.py` | Your own orders, empty at first |
| `python prototype/server/server.py --backup F:/copy` | The same, and copies the database and photos to another disk once a day |
| `python prototype/server/backup.py F:/copy --restore NEW` | Brings the last copy back, in an empty folder |
| `python prototype/server/server.py --simulated --sensors` | Invented orders with temperature and humidity, as the cart will send |
| `python prototype/server/server.py --lan` | Also for phones on the same Wi-Fi, with a password |
| `npm --prefix prototype/interface run dev` | To change the pages and see the result at once, with the server running |

**The simulated data is invented**, also the link between temperature and sprouting: never draw conclusions from it.

## Use it, step by step

1. **New order:** Commandes, "Nouvelle commande". Type the customer, the plants ordered and the seeds planted, one per cell.
2. **Print the QR code** and put it in front of the trays of this order.
3. **Do the round with the phone:** start the server with `--lan`, open `http://<address of the PC>:8000/#/tournee`, photograph the QR code, then each tray, one per photo. The phone and the PC must be on the same Wi-Fi or hotspot.
4. **Look at the order:** plants sprouted, empty cells, what is missing. Decide the cells the program is not sure about.
5. **Make a report:** Rapports, choose a day, week, month or order.
6. **Deliver:** "Terminer la commande". Its QR code stops working.

## When something goes wrong

The page shows a short sentence: what happened and what to do. The full error is not on the website. To see it:

| Where | How |
|---|---|
| **Browser** | Right click on the page, "Inspecter", tab "Console". In red the errors, in yellow the alerts. Click a line to unfold its details |
| **Window of the server** | Each error is written there with its number (for example `n° 3F9A1C`) |
| **File** | `prototype/server/data/logs/journal.jsonl` (`data/simulated/logs/` with `--simulated`). It keeps the older ones |

The errors of the photo counting, the backup and the phones are there too. The log contains no customer name or phone number, so a line can be sent to the person who repairs the program. How it works: [errors and the log](ARCHITECTURE.md#errors-and-the-log).

## Check that it works

```powershell
python prototype/server/test_format.py     # the database
python prototype/server/test_reports.py    # the reports
python prototype/server/test_server.py     # the server
python prototype/server/test_log.py        # causes real errors, and checks their messages
```

## What we did

| Page | Content |
|---|---|
| Aujourd’hui | Is a round running, last round, orders in progress, calendar (each day opens its data) |
| Tournée en direct | Video of the cart, or its last photo, and the order it is at |
| Commandes, Nouvelle commande, Code QR | List and search, new order, QR code to print |
| Commande | Plants counted against ordered, alert, curves, photos, cells to decide, a round to repair |
| Commande, Jour | Notes on an order or on the round of a day; correcting an order |
| Rapports | A report on a day, a week, a month or an order, made on a click and not stored: orders far short and why, seeds planted, sprouted and empty cells, species, seeds of the customer against the nursery, notes, days without data |
| Terminer | Plants delivered, score and note, kept to train an advice model later |
| Bilan | By day, month, year |
| Tournée (phone) | Photograph the QR code, then each tray |

**Checked on 24/12/2026:** every page on PC and phone size, a full simulated round of 50 trays, and the real models on 2 public tray photos. **On 25/12/2026:** the new pages, 43 automatic checks (10 of them cause real errors), and the reports printed on 2 pages. **Not checked yet:** a real round in the nursery.

**Choices**

- The supervisor does not start a round: it starts when the first QR code is read. After 30 minutes without news it is no longer shown as running.
- The whole order is compared from day to day, not one tray or one cell.
- A tray that could not be counted is estimated from the other trays of the order, and the page says so.
- Everything runs on our own PC, without a paid service.

## What's left

| Priority | To do |
|---|---|
| **1** | Try it for real: a phone on the Wi-Fi, a printed QR code, our own trays |
| **1** | The chat as a page of the website, then on the supervisor's documents. It already works on its [test page](../chatbot/README.md#the-test-page) |
| 2 | One account per person (today: one password for all) |
| 2 | Alerts by email, settings page (limits, who receives alerts) |
| 2 | Page to correct any cell of a tray |
| 3 | Real sensors and the camera of the cart. The prototype has none, and the pages say so. Plant height needs a distance sensor or a camera on the side |

The endpoint of each one is in [`ARCHITECTURE.md`](ARCHITECTURE.md).

**Names, phones and addresses are personal data.** They stay in `server/data/`, which is not in git.
