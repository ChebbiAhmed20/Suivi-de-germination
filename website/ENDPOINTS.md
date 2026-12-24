# Architecture and endpoints of the website

Every address the website needs to work for real, and how the parts fit together. State of 24/12/2026.

| Mark | Meaning |
|---|---|
| 🟢 **Works** | Written, used by the website, tested with simulated data. Not tried in the greenhouse yet |
| 🟡 **In development** | The server part exists, but a real device or a page is still missing |
| ⚪ **Idea** | Nothing is written. The address and content can still change |

**Today: 18 🟢, 8 🟡, 26 ⚪.**

## Architecture

```mermaid
flowchart LR
  PHONE["Phone<br/>page of the round"] -->|photos| API
  CART["Cart, later<br/>photos, video"] -.-> API
  SENS["Sensors, later"] -.-> API
  SUP["Supervisor<br/>PC or phone"] <-->|pages and data| API
  subgraph PC["One of our PCs"]
    API["Server<br/>FastAPI"] --> QUEUE["Waiting photos<br/>counted one by one"]
    QUEUE --> VIS["Vision models<br/>../computer_vision"]
    VIS --> DB
    API <--> DB[("SQLite database")]
    API <--> FILES[("Photo folder")]
    ADV["AI advice, idea<br/>local model"] -.- DB
  end
```

| Part | Tool | Where |
|---|---|---|
| Pages | React 19 and Vite, in plain JavaScript. Own style and charts, no other library | [`interface/`](interface/) |
| Server | Python, FastAPI. It also sends the pages, so there is one address and one program | [`server/server.py`](server/server.py) |
| Database | SQLite: one file, nothing to install | [`server/schema.sql`](server/schema.sql) |
| Photos | A folder beside the database. The original photo is kept, to count again with a better model | `server/data/` (not in git) |
| Vision | Called from one file only, so the models can change without touching the website | [`server/vision.py`](server/vision.py) |
| Live video | JPG pictures one after the other (MJPEG), shown by a normal image tag | `/live` |
| Updates on screen | The page asks again: every 2 s in live view, 5 s for the cart on the first page, 30 to 60 s elsewhere | [`interface/src/api.js`](interface/src/api.js) |

**What happens to a photo**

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

**Rules for every endpoint**

- Data is sent and received as JSON, except photos and pictures. Dates are `2026-12-24`, times are UTC (`2026-12-24T07:30:00Z`).
- An error is a normal HTTP code: 401 password, 404 not found, 409 not possible now (for example an order already delivered), 413 photo too big, 415 not a photo, 422 wrong field.
- Another website cannot change anything (403). With `--lan`, everything asks for the password.
- All the details of the existing endpoints: open `/docs` on the running server.

## Orders

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟢 | `GET /orders?delivered=true` | List of orders, with state and last count | Aujourd’hui, Commandes |
| 🟢 | `POST /orders` | New order, with its QR code | Nouvelle commande |
| 🟢 | `GET /orders/{id}` | One order: day by day, trays, rounds, notes | Commande, Rapport |
| 🟢 | `GET /orders/{id}/qr.png` | QR code to print | Code QR |
| 🟢 | `POST /orders/{id}/deliver` | Ends the order: plants delivered, score 1 to 5, note | Terminer |
| 🟢 | `GET /species` | Species with the days and rate expected | Nouvelle commande |
| 🟢 | `PUT /species/{name}` | Sets what is expected of a species | Nouvelle commande |
| 🟡 | `POST /orders/{id}/notes` | Adds a note (watering, treatment). **No page yet** | |
| ⚪ | `PUT /orders/{id}` | Corrects an order (wrong quantity, new date) | |
| ⚪ | `POST /orders/{id}/cancel` | Cancels an order without calling it delivered | |
| ⚪ | `GET /customers` | Customers and their past orders | |
| ⚪ | `DELETE /customers/{id}` | Removes a person's name, phone and address, keeps the numbers | |
| ⚪ | `GET /export/orders.csv` | Orders and results for Excel | |

## Round: phone, cart and sensors

| State | Endpoint | What it does | Used by |
|---|---|---|---|
| 🟡 | `POST /photos?device=` | A QR code opens its order, the next photos are its trays. **To try with a real phone and real trays** | Tournée |
| 🟡 | `POST /round/end?device=` | Ends the round and checks the number of trays. **Same** | Tournée |
| 🟢 | `POST /passes/{id}/split` | Repairs a QR code that was missed | Commande |
| 🟢 | `POST /passes/{id}/decide?good=` | Keeps or ignores a round with a wrong number of trays | Commande |
| 🟡 | `POST /readings?device=` | Temperature, humidity, plant height. **No real sensor yet** | |
| 🟡 | `POST /live?device=` | The camera sends its video. **No real camera yet** | |
| 🟡 | `GET /live/{device}` | Shows the video. **Same** | Tournée en direct |
| ⚪ | `POST /devices` | Registers a cart or a sensor, with its own key instead of the shared password | |
| ⚪ | `GET /devices` | Is each device alive? Battery, last message | |
| ⚪ | `POST /videos` | Keeps a short video of a problem | |

## Supervisor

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

## Trays and cells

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

## Accounts

Today there is one password for everybody.

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `POST /login` | Opens a session with a name and a password |
| ⚪ | `POST /logout` | Closes it |
| ⚪ | `GET /me` | Who am I, and what may I do |
| ⚪ | `GET /users` | List of accounts, for the admin |
| ⚪ | `POST /users` | New account: admin, supervisor, or round only |

## AI advice

The model runs on our PC, without a paid service. It explains; **the numbers always come from the server**. It needs documents first (nursery guides, an expert).

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `POST /orders/{id}/advice` | What could explain this order, and what to do, with its sources |
| ⚪ | `POST /advice/{id}/opinion` | Was it useful? Kept to improve it |
| ⚪ | `GET /documents` | Guides the advice relies on |
| ⚪ | `POST /documents` | Adds a guide |

## Model improvement and maintenance

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `GET /training/cells` | Cells checked by a person, to train the next model |
| ⚪ | `GET /models` | Versions of the model and their scores |
| ⚪ | `GET /health` | Does the server work: disk space, waiting photos |
| ⚪ | `POST /backup` | Copies the database and photos to another disk |

## The pages themselves

`GET /` sends the website, `GET /site/{file}` its files, `GET /docs` and `GET /openapi.json` the description of the endpoints. They are not counted above.

## Suggested order

1. **Try the 🟡 endpoints for real**: a phone, a printed QR code, a few trays.
2. `POST /backup` and `PUT /orders/{id}`: needed from the first real order.
3. Accounts, then alerts and settings.
4. The page to correct any cell of a tray, and the notes.
5. AI advice and model improvement, once there is real data.
