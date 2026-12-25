# The final version

The same service as the prototype, with a **cart** that does the round in place of a person with a phone.

> **Nothing is built here yet, and nothing should be bought yet.** We first finish the [prototype](../prototype/README.md) and test it on real trays.

![Concept of the cart](../documents/img/cart_overview.webp)

| Document | Content |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | The cart, the PC and the phone, how a round is sent, what changes in the database, the endpoints planned |
| [`FUTURE.md`](FUTURE.md) | What to check before buying, a cart in three stages, the risks, the decisions to take |

## What the supervisor will have

| Where | What |
|---|---|
| **Cart** | Photographs every order, reads its QR code, measures temperature and humidity |
| **PC application** | Orders, results, reports, chat |
| **Phone website** | See the results, create an order, mark an order done. Nothing else |

## How it will be used

1. Push the cart along the benches. It takes a bad photo again by itself.
2. At the end of the round, it sends everything to the PC.
3. The PC counts, and the supervisor reads the results on the PC or phone.

## The steps

| # | Step | Done when |
|---|---|---|
| 1 | Finish the prototype, with a real test | We know the real error of the count |
| 2 | Choose and buy the hardware | The camera sees roots clearly, at 100 pixels per cell or more |
| 3 | Cart: photos, QR codes, photo check | A bad photo is taken again on the spot, and [every error](ARCHITECTURE.md#errors-and-logs) has a message |
| 4 | Cart: sensors, plus one fixed in the greenhouse | Real temperature and humidity are saved |
| 5 | Send the whole round at the end | Cutting the network halfway loses nothing |
| 6 | PC application | The supervisor opens it like a normal program |
| 7 | Phone website, limited | Nothing else is possible from the phone |
| 8 | Accounts and passwords | Each person has their own access |
| 9 | Full test over several days | The supervisor uses it without help |

## Before buying

- **Camera:** decide with real photos from the prototype.
- **Network:** the germination area has no Wi-Fi. The cart needs a way to reach the PC at the end of the round.
- **Raspberry Pi:** it only collects and checks photos, so its speed matters less than in the first plan, where it also ran the models.
