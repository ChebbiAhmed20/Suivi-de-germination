# Architecture of the final version

> **Nothing here is built yet.** It is the plan accepted on 25/12/2026. It may change after the real test of the prototype.

## Prototype and final version, side by side

| | Prototype (now) | Final version (later) |
|---|---|---|
| **Camera** | The phone | The camera of the cart |
| **Raspberry Pi** | None | On the cart: photos, QR codes, sensors, check of each photo |
| **PC** | Runs everything | Counts, stores, reports, chat |
| **Phone** | Takes the photos, and shows the website | Shows the website, enters a new order, marks an order done. **No photos, reports or chat** |
| **Sending** | Each photo at once, during the round | Everything at the end of the round. The cart keeps its copy until the PC confirms |
| **Time of a photo** | When the PC receives it: a few seconds late at most | Must be sent by the cart, or the hour and even the day would be wrong |
| **Bad photo** | The person sees it and takes it again | The cart notices and takes it again before moving on |
| **Temperature, humidity** | No sensor: the website and reports say there is no data | Sensors on the cart, and at least one fixed in the greenhouse |
| **Plant height** | No data | Only with a sensor that can really measure it |

**One rule for both: the same PC program.** Only what takes the photos changes. The website shows the same results.

## The parts

```mermaid
flowchart LR
  subgraph CART["Cart: Raspberry Pi"]
    CAM["Camera"] --> CHECK["QR code<br/>and photo check"]
    SENS["Sensors"] --> KEEP
    CHECK --> KEEP[("Copy of the round")]
  end
  KEEP -->|"everything, at the end of the round"| API
  subgraph PC["PC"]
    API["Server"] --> VIS["Vision models"]
    VIS --> DB[("Database<br/>and photos")]
    DB --> REP["Reports, on a click"]
    DB --> CHAT["Chat, local model"]
    DOCS["Documents added<br/>by the supervisor"] --> CHAT
  end
  FIX["Fixed sensor"] --> API
  DB --> WEB["Website on the PC:<br/>everything"]
  REP --> WEB
  CHAT --> WEB
  DB <--> PHONE["Website on the phone:<br/>see, new order, order done"]
```

The counting stays on the PC: the photos go there anyway, a new model is installed in one place, and the counting is finished before the chat model needs the graphics card.

| Part | What it does | What it does not do |
|---|---|---|
| **Cart**, Raspberry Pi | Photographs, reads the QR codes, checks each photo, reads the sensors, keeps the round until the PC confirms | Count, store orders |
| **PC application** | Everything the prototype does, in its own window, without taking photos | |
| **Phone website** | Shows orders and results, creates an order, marks an order done | Photos, reports, chat |

The three share the pages of the prototype: one set of pages, three views.

## How a round is handled

```mermaid
sequenceDiagram
  participant C as Cart
  participant S as PC
  participant V as Vision
  C->>C: QR code, photo, check, sensors, real time
  Note over C: a blurred or cut photo is taken again at once
  C->>S: end of the round: the list of what will come
  loop each photo that the PC does not have
    C->>S: photo, with its fingerprint
    S-->>C: received
  end
  C->>S: everything is sent
  S->>S: compare with the list
  S-->>C: complete: you may delete your copy
  S->>V: count the photos
```

- **The network is cut:** the cart sends again only what is missing. It deletes nothing before the last answer.
- **The PC is off:** the cart keeps the round and tries later.
- **The day and hour come from the cart**, not from the arrival on the PC.

## The database

The same as in the [prototype](../prototype/ARCHITECTURE.md#the-database). What must be added:

| Change | Why |
|---|---|
| `rounds`: one line per round, with the list of what must arrive | To know what is missing after a cut |
| `users`: name, password (never in clear), role | One account per person |
| A key for each device | A lost cart can be refused without changing everyone's password |

`readings` already accepts temperature, humidity, and any new sensor.

## Errors and logs

**One log for everything, on the PC**, the same as in the [prototype](../prototype/ARCHITECTURE.md#errors-and-the-log): what happened, what to do, a number. The PC program already has it. What the final version adds is the cart.

```mermaid
flowchart LR
  CART["Cart<br/>its own log on its card"] -->|"at the end of the round,<br/>with the photos"| PC["Log of the PC"]
  APP["PC application"] --> PC
  PHONE["Phone website"] -->|"at once, or when<br/>the network is back"| PC
  PC --> J["Console of the browser,<br/>window of the program, file"]
```

| Part | Where it writes | Ready? |
|---|---|---|
| Server, counting, reports, backup | Log of the PC | 🟢 Done in the prototype |
| Pages of the PC application and of the phone | `POST /logs`, kept in the browser without network | 🟢 Done in the prototype |
| Cart | Its own file, with the same [`log.py`](../prototype/server/log.py), which needs only Python. Sent with the round | ⚪ With the cart |

**Rules for the cart**

- **It writes on its own card first**, because it has no network during the round. It deletes a line only after the PC has confirmed it.
- **It speaks at once:** a light, a sound or a small screen, because a photo can only be taken again in front of the tray.
- **An error never stops the round.** A broken sensor means no temperature, not no photos.
- **Each line has the time of the cart, its name, and the order it was at.**

| Error to plan | Level | What the person is told | What the cart does alone |
|---|---|---|---|
| Camera does not answer | error | Stop, check the cable | Restarts the camera 3 times first |
| Photo blurred, dark or cut | warning | Do not move, it takes it again | Takes it again up to 3 times, then keeps the best and marks it |
| QR code not read, or unknown | warning | Clean or print the code again | Keeps the photos, for a person to give them to an order |
| Sensor silent, or impossible value | warning | Round goes on without it | Writes no value, never a false one |
| Card full | error | Send the last round to the PC | Refuses to start a round that it cannot finish |
| Battery low | warning, then error | Finish this bench and charge | Saves everything before it stops |
| PC not found at the end | warning | Bring the cart near the PC | Keeps the round, tries again |
| Photo arrived damaged | warning | Nothing to do | Sends it again (its fingerprint is different) |
| Clock wrong after a power cut | error | Connect to the PC | Takes the time from the PC before a new round |

These errors get their lines in the list `KNOWN` of `log.py` when the cart is built. **Each one is tested by causing it**: unplug the camera, fill the card, cut the network.

**The log is never on a page.** The supervisor sees a short sentence. The person who repairs the program reads the log in the console, the window of the program or the file.

## Endpoints

All those of the [prototype](../prototype/ARCHITECTURE.md#endpoints) stay. All of these are ideas:

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `POST /rounds` | The cart announces a round: orders, photos, times, fingerprints |
| ⚪ | `PUT /rounds/{id}/photos/{n}` | Sends one photo. Sending it twice changes nothing |
| ⚪ | `GET /rounds/{id}` | What is still missing |
| ⚪ | `POST /rounds/{id}/done` | Everything is sent: check, then count |
| ⚪ | `POST /rounds/{id}/logs` | The lines of the cart during this round, all together |
| ⚪ | `POST /devices` | Registers a cart or a sensor, with its own key |
| ⚪ | `GET /devices` | Is each device alive? Battery, last message |
| ⚪ | `POST /videos` | Keeps a short video of a problem |
| ⚪ | `POST /login`, `POST /logout` | Opens and closes a session |
| ⚪ | `GET /me` | Who am I, and what may I do |
| ⚪ | `GET /users`, `POST /users` | Accounts: admin, supervisor, or phone only |

The phone may call only what it needs. This is checked by the server, not only hidden on the page.

## Sensors

One line per measure: which sensor, what, value, unit, time. A new kind of sensor (light, soil moisture...) needs no change in the database.

- **On the cart:** linked to the pass, so to the order.
- **Fixed in the greenhouse:** linked to the time only. **Plan at least one.** The cart measures one moment of the day; a cold night is invisible to it, and going round at 8:00 one day and 14:00 the next looks like a change of weather.

**Plant height** needs a distance sensor or a camera on the side: a camera looking down cannot measure it.
