# The server and the data format

How the server keeps the orders, rounds, trays, results and sensors. How to start it, what is done and what is left: [website README](../README.md). The endpoints and the architecture: [ENDPOINTS.md](../ENDPOINTS.md).

```powershell
python website/server/test_format.py     # checks the format
python website/server/test_server.py     # checks the server
```

| File | Content |
|---|---|
| [`schema.sql`](schema.sql) | **The format**: every table and field, explained |
| [`store.py`](store.py) | Functions to read a QR code, add a tray, a sensor reading, a correction |
| [`server.py`](server.py) | **The server.** Waiting photos are counted one by one, and are not lost if it stops |
| [`vision.py`](vision.py) | The only door to the vision models: reads a QR code, counts a tray |
| [`pictures.py`](pictures.py) | Tray photo with its cells outlined, photo of one cell |
| [`simulate.py`](simulate.py) | 6 orders in progress and 6 delivered, with one late order, one missed QR code, trays not counted; the invented cart |
| [`example_result.json`](example_result.json) | A real answer of the vision, to see what it looks like |

## What an order contains

| Field | Example |
|---|---|
| Customer: name, phone, address | |
| Species, variety | tomato |
| Who brought the seeds | `customer` or `nursery` |
| Quantity ordered | 890 plants |
| What the customer wants to receive | "Plants with 2 to 4 leaves, in their trays" |
| Sown on, wanted on, number of trays | |

The server compares the plants that sprouted with the **quantity ordered**, and gives each order one word: `normal`, `late` (under 90 % of what the species should give at this age), `short` (too few plants for the customer), `to_check`, `never_scanned`, `delivered`. What each species should give is set with `PUT /species/{name}`; without it an order is never called late.

When an order is finished, the supervisor writes the number of plants delivered, a score from 1 to 5 and a note. They are kept to train an advice model later.

**Names, phones and addresses are personal data.** They stay in `data/`, which is not in git. On the Wi-Fi the server asks for a password. For use outside a trusted Wi-Fi, go through Tailscale, which encrypts.

## How a round works

1. The camera reads the **QR code of an order**. This opens a *pass*.
2. Every tray after it is a *scan* of this order: 1st, 2nd, 3rd...
3. The next QR code closes the pass. **The number of trays must be the number expected.** If not, a QR code was probably missed: the pass is marked "to check" and its numbers are not shown until a person repairs it (`split_pass`).
4. **One photo = one tray.** If the photo shows several, only the largest is counted, with a warning.
5. A delivered order's QR code is refused.

**The comparison is made on the whole order** (decided 24/12/2026): one germination rate per order and day, all its trays together. Single trays and cells are not compared from day to day; they are kept to show the photo, to correct a count and to train later. The trays stay in place until delivery (`fixed_positions = 1`), which only serves to leave out, on both days, a tray that could not be counted on one of them.

## Sensors

One line per measure: which sensor, what, value, unit, time. A new kind of sensor (light, soil moisture...) needs no change in the database.

- **On the cart:** linked to the pass, so to the order.
- **Fixed in the greenhouse:** linked to the time only. **Plan at least one.** The cart measures one moment of the day; a cold night is invisible to it, and going round at 8:00 one day and 14:00 the next looks like a change of weather.

## Today against yesterday

`order_changes` gives, per order and day: germination rate, temperature, humidity, and the change of each since the scan before. It avoids two false changes:

- **A tray that was not counted today:** it is left out of both days, so the order is compared with itself.
- **A new version of the model:** `comparable = 0`. Count the old photos again with the new model and it becomes 1. **This is why the original photos must be kept.**

Temperature and germination moving together does not prove that one causes the other: watering, crop and age count too. Write what was done in `notes`.

**Plant height** is stored as a sensor reading (`plant_height`, in mm). It is invented today: a camera looking down cannot measure it.

## MLOps, later

The loop, once there are real photos:

```mermaid
flowchart LR
  A["Photos and videos<br/>+ results"] --> B["Choose the useful ones<br/>unsure, corrected, refused"]
  B --> C["A person checks<br/>the cells"] --> D["Dataset<br/>numbered version"] --> E["Train"] --> F{"Better on the<br/>fixed test trays?"}
  F -->|yes| G["New model in use"] --> A
  F -->|no| H["Keep the old one"]
```

**Three rules that make it work:**

1. **Only cells checked by a person are used to train.** A model trained on its own answers repeats and strengthens its mistakes. More data alone does not give a better model.
2. **Some whole orders are kept for the test and never trained on.** The same tray on two days must not be on both sides.
3. **A new model is used only if it beats the old one on this test**, and the old one is kept to go back.

**Already ready in the format:** the version of the model on every result, several results per photo, the corrections of people (`cell_labels`), the address, size and fingerprint of every photo and video (`media`), and a "use for training" mark. **To add when we start:** the dataset versions and the scores of each model.

**Storage.** `media.storage` says where a file is: `local` today, the name of a cloud storage later. Moving files changes the address, nothing else. To keep it small and free:

- keep one good photo per tray and pass: enough to count again;
- keep videos only for problems and for a few chosen rounds: they fill the space first;
- a cloud storage has a free part, then a price. An external disk is free after buying it;
- avoid people in the pictures; delete the videos where they appear.
