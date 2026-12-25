# Architecture of the prototype

How the website, the server and the database work together, and every endpoint. What it is for and how to start it: [README](README.md).

1. [The parts](#the-parts)
2. [How a photo becomes a result](#how-a-photo-becomes-a-result)
3. [The database](#the-database)
4. [How a round works](#how-a-round-works)
5. [Reports](#reports-how-they-decide)
6. [Errors and the log](#errors-and-the-log)
7. [Endpoints](#endpoints)

## The parts

```mermaid
flowchart LR
  PHONE["Phone<br/>photographs the QR code, then the trays"] -->|"each photo, at once"| API
  subgraph PC["PC: runs everything"]
    API["Server"] --> VIS["Vision models"]
    VIS --> DB[("Database<br/>and photos")]
    DB --> REP["Reports, on a click"]
    DB --> CHAT["Chat, local model"]
    DOCS["Documents added<br/>by the supervisor"] --> CHAT
  end
  REP --> WEB["Website"]
  CHAT --> WEB
  DB --> WEB
```

The chat and the documents are not in the website yet: see [`chatbot/`](../chatbot/README.md).

| Part | Tool | Where |
|---|---|---|
| Pages | React 19 and Vite, in plain JavaScript. Own style and charts, no other library | [`interface/src/`](interface/src/) |
| Server | Python, FastAPI. It also sends the pages, so there is one address and one program | [`server/server.py`](server/server.py) |
| Database | SQLite: one file, nothing to install | [`server/schema.sql`](server/schema.sql) |
| Reading and writing the database | The functions shared by the server and the simulator | [`server/store.py`](server/store.py) |
| Reports | Numbers and conclusions, by fixed rules | [`server/reports.py`](server/reports.py) |
| Vision | The only door to [`computer_vision/`](../computer_vision/README.md), so the models can change without touching the website | [`server/vision.py`](server/vision.py) |
| Pictures | A tray with its cells outlined, one cell | [`server/pictures.py`](server/pictures.py) |
| Log | Every error and event, with a clear message | [`server/log.py`](server/log.py) |
| Backup | Database (last 7 copies) and photos, to another disk and back | [`server/backup.py`](server/backup.py) |
| Invented data | 6 orders in progress and 6 delivered, with one late order, one missed QR code, trays not counted | [`server/simulate.py`](server/simulate.py) |
| Photos | A folder beside the database. The original photo is kept, to count again with a better model | `server/data/` (not in git) |

**The pages ask again to stay up to date:** every 2 s in live view, 5 s for the round on the first page, 30 to 60 s elsewhere ([`interface/src/api.js`](interface/src/api.js)).

## How a photo becomes a result

```mermaid
sequenceDiagram
  participant P as Phone or cart
  participant S as Server
  participant V as Vision
  participant W as Supervisor's page
  P->>S: POST /photos (QR code)
  S-->>P: order found, photograph its trays
  P->>S: POST /photos (tray)
  S-->>P: tray 1 of 10
  S->>V: count this photo
  V-->>S: cells, scores
  P->>S: POST /round/end
  S-->>P: right number of trays, or "to check"
  W->>S: GET /orders/{id}
  S-->>W: plants counted, curves, alert
```

- **Photos wait in the database itself**, and are counted one by one because the graphics card holds one job at a time. Nothing is lost when the server stops.
- **One bad photo does not stop the others:** it is marked "not counted" with a reason.
- **An order shows nothing new until all its photos are counted**, so nobody reads half a result.

## The database

One SQLite file. Every table and field is explained in [`schema.sql`](server/schema.sql).

```mermaid
erDiagram
  customers ||--o{ orders : places
  crops ||--o{ orders : "is the species of"
  orders ||--o{ passes : "is seen in"
  orders ||--o{ notes : has
  devices ||--o{ passes : makes
  passes ||--o{ scans : contains
  media ||--o| scans : "is the photo of"
  scans ||--o{ results : "is counted in"
  models ||--o{ results : gives
  results ||--o{ cells : contains
  scans ||--o{ cell_labels : "is corrected by"
  passes ||--o{ readings : "is measured by"
```

| Table | One line is |
|---|---|
| `customers` | A customer. **Personal data:** never in git, never sent online |
| `crops` | A species, with the germination rate and days expected |
| `orders` | An order: quantity, seeds planted (one per cell), who brought the seeds, dates, QR code, then the delivery and its score |
| `devices` | A phone, later a cart or a sensor |
| `passes` | One order seen in one round, from its QR code to the next |
| `scans` | One tray in this pass |
| `media` | A photo: where the file is, its size and fingerprint |
| `models` | A version of the vision model |
| `results` | What one version of the model answered for one tray. A newer model adds a line, nothing is overwritten |
| `cells` | One cell: score and state |
| `cell_labels` | A correction by a person. It wins over the model |
| `readings` | One measure of a sensor. Empty in the prototype |
| `notes` | A note on an order, or on the round of a day when it has no order |
| `alerts` | Not used yet |

**Three views do the calculations**, so that every page gives the same number:

| View | Gives |
|---|---|
| `tray_counts` | The current count of each tray |
| `order_days` | One line per order and day: plants, rate, plants missing. Trays that were not counted are estimated from the others |
| `order_changes` | The same, compared with the scan before |

**The format has a number** (`FORMAT` in [`store.py`](server/store.py)). A database made with another number is refused, never changed silently.

### Today against yesterday

`order_changes` gives, per order and day: germination rate, temperature, humidity, and the change of each since the scan before. It avoids two false changes:

- **A tray that was not counted today:** it is left out of both days, so the order is compared with itself.
- **A new version of the model:** `comparable = 0`. Count the old photos again with the new model and it becomes 1. **This is why the original photos must be kept.**

Temperature and germination moving together does not prove that one causes the other: watering, crop and age count too. Write what was done in `notes`.

**Plant height** is stored as a sensor reading (`plant_height`, in mm). Nothing measures it today: a camera looking down cannot.

## How a round works

1. The camera reads the **QR code of an order**. This opens a *pass*.
2. Every tray after it is a *scan* of this order: 1st, 2nd, 3rd...
3. The next QR code closes the pass. **The number of trays must be the number expected.** If not, a QR code was probably missed: the pass is marked "to check" and its numbers are not shown until a person repairs it (`split_pass`).
4. **One photo = one tray.** If the photo shows several, only the largest is counted, with a warning.
5. A delivered order's QR code is refused.

**The comparison is made on the whole order** (decided 24/12/2026): one germination rate per order and day, all its trays together. Single trays and cells are not compared from day to day; they are kept to show the photo, to correct a count and to train later. The trays stay in place until delivery (`fixed_positions = 1`), which only serves to leave out, on both days, a tray that could not be counted on one of them.

**The state of an order** is one word: `growing` (too early to judge), `normal`, `late` (under 90 % of what the species should give at this age), `short` (too few plants for the customer), `to_check`, `never_scanned`, `delivered`. The expected rate of a species is set in the order form; without it an order is never called late.

## Reports: how they decide

A report is calculated when someone clicks, and is never stored. The limits are at the top of [`reports.py`](server/reports.py), to set with the nursery.

- **An order is judged only when its species should have sprouted**, or once delivered. Before that, it is "too early".
- **Short:** 5 % or more of the plants are missing. **Far:** 15 % or more.
- **Germination rate** = cells sprouted / cells seen.
- **Seeds of the customer against the nursery** are compared inside one species only. Under 5 orders on each side, the report names one real order instead of an average, and says that this is too little to conclude.
- **A species is called weak** only if at least two of its orders are, and more than half of them.
- **A past month is told as it was at its end**, but a corrected cell changes it: reports are calculated again each time.

## Errors and the log

**The log is not on the website.** The page only shows a short sentence when an action fails. Every error, with what happened, what to do, a number and all its details, is in three places: the console of the browser, the window of the server, and the log file.

```mermaid
flowchart LR
  A["Requests"] --> L["log.py"]
  B["Photo counting"] --> L
  C["Daily backup"] --> L
  D["Pages, PC and phone"] -->|"POST /logs"| L
  E["Start, threads,<br/>libraries"] --> L
  L --> F["data/logs/<br/>journal.jsonl"]
  L --> G["Window of<br/>the server"]
  F -->|"GET /logs,<br/>every 5 seconds"| H["Console of<br/>the browser"]
```

| Where the error happens | What happens to it |
|---|---|
| **A request** (wrong form, missing order, failure of the program) | Written, and answered with the message |
| **Counting a photo** | Written with the order and tray. The other photos go on |
| **The database is busy or the disk is full** while counting | Written, then tried again every 5 seconds. Before, the counting stopped until the next start |
| **The backup** | Written, tried again 10 minutes later |
| **A page breaks** | The page says so, the menu still works, the error is sent to the server |
| **No network on the phone** | The photo is kept, to send again. The error waits in the browser, and leaves when the server answers |
| **The server does not start** (address taken, old database, missing package) | Message in the window, and in the log |

| Level | Meaning |
|---|---|
| `error` | Something failed and needs a person |
| `warning` | Refused or doubtful: unreadable photo, tray not found, wrong number of trays |
| `info` | Normal life: photo received, counted, order created, round ended |

- **Read it in the browser:** right click, "Inspecter", tab "Console". The last 100 lines are there, then the new ones as they happen, also those of the photo counting, the backup and the phones. Unfold a line to see its details.
- **Read it elsewhere:** the window where the server runs, or the file, with one line of JSON per event.
- **The known errors** are the list `KNOWN` in [`log.py`](server/log.py): code, technical text, message, what to do. **To add one, add a line there.** An unknown error is written too, with all its details and the code `INCONNUE`.
- **It stays small:** 5 files of 1 MB, the oldest is deleted. The same error within a minute is counted, not written again.
- **Nothing personal:** no name, phone number, address or password, and for a wrong form only the names of the fields. Order numbers are written.
- **Normal answers are not errors:** the first request without a password, or no live video.

## Endpoints

| Mark | Meaning |
|---|---|
| 🟢 **Works** | Written, used by the website, tested with invented data. Not tried in the greenhouse yet |
| 🟡 **In development** | The server part exists, but a real device or a page is still missing |
| ⚪ **Idea** | Nothing is written. The address and content can still change |

**Today: 26 🟢, 7 🟡, 11 ⚪.**

The endpoints planned elsewhere: [final version](../final_architecture/ARCHITECTURE.md#endpoints), [chatbot](../chatbot/ARCHITECTURE.md#endpoints), [training of the vision model](../computer_vision/ARCHITECTURE.md#endpoints).

**Rules for every endpoint**

- Data is sent and received as JSON, except photos and pictures. Dates are `2026-12-24`, times are UTC (`2026-12-24T07:30:00Z`).
- **Every error has the same form:** `detail` (technical), `code`, `message` and `advice` (French, for a person), `number` (its line in the [log](#errors-and-the-log)). The HTTP code is a normal one: 401 password, 404 not found, 409 not possible now (for example an order already delivered), 413 photo too big, 415 not a photo, 422 wrong field.
- Another website cannot change anything (403). With `--lan`, everything asks for the password.
- All the details of the existing endpoints: open `/docs` on the running server.

### Orders

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟢 | `GET /orders?delivered=true` | List of orders, with state and last count | Aujourd’hui, Commandes |
| 🟢 | `POST /orders` | New order, with its QR code | Nouvelle commande |
| 🟢 | `GET /orders/{id}` | One order: day by day, trays, rounds, notes | Commande, Rapport |
| 🟢 | `GET /orders/{id}/qr.png` | QR code to print | Code QR |
| 🟢 | `POST /orders/{id}/deliver` | Ends the order: plants delivered, score 1 to 5, note | Terminer |
| 🟢 | `GET /species` | Species with the days and rate expected | Nouvelle commande |
| 🟢 | `PUT /species/{name}` | Sets what is expected of a species | Nouvelle commande |
| 🟢 | `PUT /orders/{id}` | Corrects an order that is not delivered yet. The QR code stays the same | Corriger |
| 🟢 | `POST /orders/{id}/notes` | Adds a note on an order | Commande |
| 🟢 | `DELETE /notes/{id}` | Removes a note | Commande, Jour |
| ⚪ | `POST /orders/{id}/cancel` | Cancels an order without calling it delivered | |
| ⚪ | `GET /customers` | Customers and their past orders | |
| ⚪ | `DELETE /customers/{id}` | Removes a person's name, phone and address, keeps the numbers | |
| ⚪ | `GET /export/orders.csv` | Orders and results for Excel | |

### Round

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟡 | `POST /photos?device=` | A QR code opens its order, the next photos are its trays. **To try with a real phone and real trays** | Tournée |
| 🟡 | `POST /round/end?device=` | Ends the round and checks the number of trays. **Same** | Tournée |
| 🟢 | `POST /days/{day}/notes` | Adds a note on the round of a day | Jour |
| 🟢 | `POST /passes/{id}/split` | Repairs a QR code that was missed | Commande |
| 🟢 | `POST /passes/{id}/decide?good=` | Keeps or ignores a round with a wrong number of trays | Commande |
| 🟡 | `POST /readings?device=` | Temperature, humidity, plant height. **No real sensor yet** | |
| 🟡 | `POST /live?device=` | The camera sends its video. **No real camera yet** | |
| 🟡 | `GET /live/{device}` | Shows the video. **Same** | Tournée en direct |

### Supervisor

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟢 | `GET /round` | Is a round running, where is it, what did the last one do | Aujourd’hui, Tournée en direct |
| 🟢 | `GET /days` | Days with a round, and those with a problem | Calendar, Bilan |
| 🟢 | `GET /days/{day}` | Everything seen that day | Jour, Bilan |
| 🟢 | `GET /summary/{period}` | One month (`2026-12`) or one year (`2026`) | Bilan |
| ⚪ | `GET /alerts` | Late orders, missing plants, failed round, silent sensor | |
| ⚪ | `POST /alerts/{id}/seen` | Someone has taken care of it | |
| ⚪ | `GET /settings` | Alert limits, score limits, who receives alerts | |
| ⚪ | `PUT /settings` | Changes them without touching the code | |

### Reports

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟢 | `GET /reports/{period}` | One day (`2026-12-24`), one week (`2026-W52`) or one month (`2026-12`): orders, species, seeds, notes, days without data | Rapports |
| 🟢 | `GET /orders/{id}/report` | The life of one order, from sowing to delivery, with the conclusions | Rapport |

### Trays and cells

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟢 | `GET /orders/{id}/unsure` | Cells the vision was not sure about | Commande, Rapport |
| 🟢 | `POST /scans/{id}/cells` | A person decides: sprouted, empty, or not sure | Commande |
| 🟢 | `GET /scans/{id}/photo` | Original photo | Tournée en direct |
| 🟢 | `GET /scans/{id}/picture` | Photo with every cell outlined | Commande, Rapport |
| 🟢 | `GET /scans/{id}/cells/{row}/{col}` | Photo of one cell | Commande, Rapport |
| 🟡 | `GET /scans/{id}` | Every cell with its score. **No page yet**: a tray where any cell can be corrected by a click | |
| 🟡 | `GET /passes/{id}` | One round of an order, tray by tray. **Used by the tests only** | |
| ⚪ | `POST /scans/{id}/recount` | Counts the photo again with the newest model | |

### Maintenance

| State | Endpoint | What it does |
|---|---|---|
| 🟢 | `GET /logs` | The last errors and events, newest first: `?level=error`, `?number=3F9A1C` |
| 🟢 | `POST /logs` | A page sends an error that the server cannot see. The cart will use it too |
| ⚪ | `GET /health` | Does the server work: disk space, waiting photos |
| ⚪ | `POST /backup` | Copies now, from the website. Today the server does it alone once a day with `--backup FOLDER` |

`GET /` sends the website, `GET /site/{file}` its files, `GET /docs` and `GET /openapi.json` the description of the endpoints. They are not counted above.

## Personal data

**Names, phones and addresses stay in `server/data/`**, which is not in git. On the Wi-Fi the server asks for a password. For use outside a trusted Wi-Fi, go through Tailscale, which encrypts.
