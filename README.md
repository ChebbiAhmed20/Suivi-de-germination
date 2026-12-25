# Suivi de germination — Club ISC

Counts the sprouted seedlings of nursery trays from photos, and follows every order until delivery.

![The germination monitoring cart in the nursery](documents/img/cart_overview.webp)

*Concept of the cart, for the final version. Today the camera is a phone.*

## Purpose

In a nursery, staff check germination by walking the benches and counting seedlings by eye: slow, tiring, and late to spot a problem. This project does it with a camera:

1. **See:** each order has a QR code. The camera reads it, then photographs its trays.
2. **Count:** the model finds the tray and its cells, and says which ones have sprouted.
3. **Follow:** the website shows each order day by day, and warns when plants will be missing.
4. **Understand:** short reports on a click, and soon a chat that answers questions.

## The parts of the project

| Folder | What it is | State | Read |
|---|---|---|---|
| [`prototype/`](prototype/README.md) | **What we use now.** The website, its server and its database. The phone takes the photos, the PC runs everything | Works on invented orders. To try with real trays | [How to use](prototype/README.md) · [Architecture](prototype/ARCHITECTURE.md) |
| [`final_architecture/`](final_architecture/README.md) | **What we want in the end.** A cart takes the photos, the PC has an application, the phone only shows results | Plan only | [Purpose](final_architecture/README.md) · [Architecture](final_architecture/ARCHITECTURE.md) |
| [`computer_vision/`](computer_vision/README.md) | **The model that counts**, its data and its training | Works on public photos. No photo of our own trays yet | [How to use](computer_vision/README.md) · [Architecture](computer_vision/ARCHITECTURE.md) |
| [`chatbot/`](chatbot/README.md) | **The model that explains**: questions on the orders, then on documents (RAG) | Works on its test page, not in the website yet | [How to use](chatbot/README.md) · [Architecture](chatbot/ARCHITECTURE.md) |
| [`documents/`](documents/) | The papers of the project | | [Specification](documents/cahier_des_charges/Cahier_des_charges_Suivi_Germination_v1.1.md) (French) · [Work plan](documents/work_plan.md) · [Review of 23/12/2026](documents/project_review.md) |

Each part has three documents: **README** (what it is for, how to use it), **ARCHITECTURE** (how it works inside, its data, its endpoints) and **FUTURE** (what comes next, suggestions, decisions to take).

## How the parts work together

```mermaid
flowchart LR
  PHONE["Phone<br/>photos"] --> SRV
  subgraph PC["One PC"]
    SRV["prototype/<br/>website, server, database"]
    SRV <-->|"photo, count"| CV["computer_vision/"]
    SRV <-->|"numbers, explanation"| BOT["chatbot/"]
  end
  SRV --> SUP["Supervisor<br/>results and reports"]
  CART["final_architecture/<br/>cart, later"] -.-> SRV
```

- The website calls the vision model from **one file**, so each can change alone.
- The reports and the chat use **the same calculations**, so they never disagree.
- **Every error is written in one log,** with a clear message and what to do: [where to read it](prototype/README.md#when-something-goes-wrong).
- The final version keeps the same PC program: only what takes the photos changes.

## Where to find an endpoint

| Endpoints for | State | Where |
|---|---|---|
| Orders, rounds, trays, reports | Built, with some ideas marked ⚪ | [prototype](prototype/ARCHITECTURE.md#endpoints) |
| Sending a whole round, devices, accounts | Planned | [final version](final_architecture/ARCHITECTURE.md#endpoints) |
| Chat, documents | Planned | [chatbot](chatbot/ARCHITECTURE.md#endpoints) |
| Training data, versions of the model | Planned | [computer vision](computer_vision/ARCHITECTURE.md#endpoints) |

## Quick start

**On a new PC, follow [INSTALL.md](INSTALL.md):** every link (programs, models, datasets) and where to put each file. In short, with Python and Node.js, from this folder:

```powershell
pip install -r requirements.txt
npm --prefix prototype/interface install
npm --prefix prototype/interface run build
python prototype/server/server.py --simulated
```

Then open <http://127.0.0.1:8000>. The orders are invented.

## Test each model alone

Each model has its own small page. They need neither the website nor its orders:

```powershell
python computer_vision/test_page/app.py     # a photo -> every cell and its score
python chatbot/test_page/app.py             # questions on test files that you can change in Excel
```

How to use them: [vision](computer_vision/README.md#the-test-page), [chatbot](chatbot/README.md#the-test-page).

## What comes next

1. **Photos of our own trays**, and a real round with a printed QR code. Nothing proves yet that the results hold in our nursery.
2. The chat in the website, then on documents.
3. Training the model again on our photos, if needed.
4. The final version.

The details, part by part: [prototype](prototype/FUTURE.md) · [vision](computer_vision/FUTURE.md) · [chatbot](chatbot/FUTURE.md) · [final version](final_architecture/FUTURE.md).

## Not in git

The public datasets, the cut cells, the training runs, the language model, the customers' data and photos: too large, private, or made again by the scripts. The trained vision models are in git. Links to get the rest: [INSTALL.md](INSTALL.md).
