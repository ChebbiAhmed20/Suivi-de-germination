# Future of the final version

> Written on 25/12/2026. **Decided** = accepted by the team. **Suggestion** = an idea from Claude, to accept, change or refuse. The parts and how they talk: [ARCHITECTURE](ARCHITECTURE.md). The nine steps: [README](README.md#the-steps).

**Nothing starts here before the real test of the [prototype](../prototype/FUTURE.md).** Its results choose the camera, the height and the light.

## Before building: three questions to answer cheaply

| Question | How to answer it without the cart (suggestion) |
|---|---|
| At which height and angle are the cells clear? | Fix the phone on a stick or an arm, and photograph the same tray at 3 heights |
| Is the light of the greenhouse enough? | Photograph the same tray in the morning, at noon and in the evening |
| Can the cart pass everywhere? | Measure the narrowest path, the height of the benches and the steps on the floor |

## Suggestion: a cart in three stages

Each stage is useful alone, so we can stop or change after each one.

| Stage | What | What it proves |
|---|---|---|
| **A** | A simple trolley with **the phone fixed on it**. The program of the prototype does not change | Height, light and speed of a round, with almost nothing to buy |
| **B** | A Raspberry Pi and its camera replace the phone. Photos, QR codes, photo check, sending at the end | The round without a person looking at a screen |
| **C** | Sensors, battery, box against water, signal light | Daily use |

**No motor.** A person pushes the cart. A cart that moves alone is another project, with safety to think about.

## Suggestions for each part

**Cart**

| Idea | Why |
|---|---|
| Its own light, always the same | The best way to have photos that look alike, at every hour |
| A small clock battery for the Raspberry Pi | Without network, the time is lost when the power is cut, so the day of the photos is wrong |
| A green or red light and a sound, before any screen | Understood at once, cheaper, resists water better |
| Count the photos per order on the cart, compared with the number of trays | A forgotten tray is noticed while still in front of the bench |
| A box closed against water and dust | A nursery is wet |

**Sending to the PC**

| Way | Good | Less good | Suggestion |
|---|---|---|---|
| Bring the cart near the PC, on its Wi-Fi | Nothing to add | Someone must do it | **Start with this** |
| A Wi-Fi router in the germination area | Nothing to think about | To buy and to power | If the first way is forgotten too often |
| Network cable or USB key | Always works | By hand | Keep as a rescue |

**Sensors**

- **Buy the one fixed in the greenhouse first.** It sees the cold nights, the cart does not. The program can already receive its measures (`POST /readings`), so it could be tried with the prototype.
- Temperature and humidity first. Plant height later, only if the supervisor needs it.

**PC application**

- **Start with a shortcut that starts the server and opens the website in its own window.** It looks like an application and needs no new program. A real installer comes only if this is not enough.
- Start with the PC, so that nobody has to remember it.

**Phone website**

- The same pages, with fewer of them. **The server refuses what the phone may not do;** hiding a button is not enough.
- Test it with someone who does not know the project.

**Accounts**

- Three roles: admin, supervisor, phone only. No more until someone needs it.

## Risks

| Risk | What to do |
|---|---|
| Hardware bought too early, not suited | Wait for the real test and stage A |
| Photos lost between the cart and the PC | The cart deletes nothing before the PC confirms. Test it by cutting the network halfway |
| Two programs that become different | One PC program for the prototype and the final version, always |
| The PC breaks | Daily backup on another disk, and a restore tried once |
| Only one person knows how it works | The documents of this repository, and a second person who installs everything alone from [INSTALL](../INSTALL.md) |

## Decisions waiting for the team

1. Do we accept the three stages, starting with the phone fixed on a trolley?
2. Is there power near the benches, or must the battery last a whole round?
3. How long is a round, and how many trays does it have?
4. What is the budget?
