# Future of the prototype

> Written on 25/12/2026. **Decided** = accepted by the team. **Suggestion** = an idea from Claude, to accept, change or refuse. When something is finished, it leaves this page and goes to "What we did" in the [README](README.md#what-we-did).

**Goal: prove with real trays that the idea works, before anything is bought.**

## The order

| # | To do | Type | Done when |
|---|---|---|---|
| 1 | **A real round:** a phone on the Wi-Fi, printed QR codes, our own trays | Decided | See [the test below](#the-real-test) |
| 2 | Repair what the test shows | Decided | A second round has no surprise |
| 3 | The [chat](../chatbot/FUTURE.md) as a page of the website, on the PC only | Decided | The test questions get the same answers as on the test page |
| 4 | Page to correct any cell of a tray | Decided | A click changes a cell, and the correction is kept for [training](../computer_vision/FUTURE.md#later-learn-from-the-corrections) |
| 5 | Settings page: limits of the alerts | Decided | Nobody opens the code to change a limit |
| 6 | One account per person | Decided | Built with the [final version](../final_architecture/FUTURE.md), unless several people use the prototype |

## The real test

Suggestion: keep it small, and **count by hand too**. Without a hand count, nobody knows if the program is right.

1. Choose 3 orders of different species, about 10 trays in all.
2. Two people count the sprouted cells of each tray by hand, separately, and write the numbers down before looking at the website.
3. Photograph the trays with the phone, as in a normal round.
4. Repeat on 3 days.

| To measure | Good enough (suggestion) |
|---|---|
| Difference between the program and the hand count, per tray | 5 % of the cells or less |
| Difference between the two people | Shows what "right" can mean: the program cannot be asked to do better |
| Trays not counted | 1 in 10 or fewer, each with a clear reason |
| Photos to take again | Written down, with why |
| Time per tray, compared with counting by hand | Shorter |

## Suggestions

| Idea | Why | Size |
|---|---|---|
| **Try the restore of a backup** once, on another PC | A backup never restored is only a hope | Small |
| **Export to Excel** | The supervisor can make their own table. The endpoint is already [planned](ARCHITECTURE.md#endpoints) | Small |
| **Cancel an order** | Today a cancelled order can only be called delivered, which makes the statistics wrong | Small |
| **Count old photos again** when a new vision model arrives | Old and new results can then be compared | Medium |
| **Decide how long photos are kept** | They fill the disk. For example: all photos until 3 months after delivery, then only the corrected ones | Small, but a decision |
| **Warn when the disk is almost full** | Today the error comes when it is already full | Small |
| **Remove a customer's name and phone** when they ask, and keep the numbers | They are personal data | Small |
| **Alerts on the first page before alerts by email** | Email needs an outside service and an account. The page needs nothing | Small |

## Not planned

- Taking part of the final version early: no cart, no sensors, no application for the PC.
- A website open on the internet. It stays on the local network.
- Paid services.

## Decisions waiting for the team

1. Which 3 orders for the real test, and who counts by hand?
2. How long do we keep the photos?
3. Is a difference of 5 % per tray acceptable for the supervisor?
