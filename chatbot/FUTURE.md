# Future of the chatbot

> Written on 25/12/2026. **Decided** = accepted by the team. **Suggestion** = an idea from Claude, to accept, change or refuse. When something is finished, it leaves this page and goes to the [README](README.md).

**Goal: the supervisor asks in their own words, and gets a true answer with its source.**

RAG means: find the right information first, then let the model answer only from it. **Today the chatbot searches our data. It does not search documents yet.**

## What is weak today

| Weak point | Example |
|---|---|
| One order or one period at a time | "Compare novembre et décembre" |
| No history of a species or a customer | "La tomate lève-t-elle moins bien depuis l'été ?" |
| Exact words only | A customer's name with a typing mistake is not found |
| No growing knowledge | "Que faire contre une levée faible ?" |
| The small model can miss a fact that it received | The wrong answer of [our test](README.md#what-the-tests-show) |

## The order

| # | To do | Type | Done when |
|---|---|---|---|
| 1 | **30 test questions** instead of 10, with their right answers, half of them written by the supervisor | Suggestion | Every change below is measured with them |
| 2 | **Wider search in the data:** two periods, history of a species or customer, typing mistakes | Suggestion | The first three weak points are solved |
| 3 | The chat as a page of the website, with saved conversations | Decided | Same answers as on the test page |
| 4 | **Documents:** answer with the name and the page | Decided | See [the documents](#the-documents) |
| 5 | **Data and documents together** | Decided | "Le guide donne 85 à 90 %, vous avez 67 %", with the page |

Steps 2 and 3 can be exchanged: the page is seen sooner, the search makes it more useful.

## Better answers from the data

- **The server keeps finding and calculating.** Suggestion: add ready-made searches (compare two periods, history of a species), and never let the model write its own searches in the database. It would be wrong without anyone seeing it.
- **Typing mistakes:** if a name is close to a known one, the chat asks "Vouliez-vous dire Client C ?" and does not guess.
- **Send less text.** For a question on seeds, send first the lines on seeds. A small model misses less when it reads less.
- **Few orders:** always say how many orders are behind a conclusion. One order proves nothing.

## The documents

```mermaid
flowchart LR
  P["Approved PDF"] --> T["Text,<br/>page by page"] --> S["Short passages"]
  S --> W["Search by words"]
  S --> M["Search by meaning"]
  Q["Question"] --> W --> B["3 to 5 best passages"]
  Q --> M --> B
  B --> A["Answer, with<br/>document and page"]
```

| Choice | Suggestion | Why |
|---|---|---|
| Search | **By words and by meaning together** | By words finds "Pythium" or "18 °C" exactly. By meaning finds an English guide from a French question |
| Model for the meaning | A small free one that knows French and English, on the processor. To compare: `multilingual-e5-small` and `bge-m3` | The graphics card stays free for Qwen. **Nothing is downloaded without asking** |
| Passages | One paragraph or one table, about 200 to 300 words, always with its title and page | Too short loses the meaning, too long hides the answer |
| Where passages are kept | In the same SQLite database | Nothing more to install or to back up |
| No good passage | "Je n'ai rien là-dessus dans les documents" | An invented advice can cost a whole order |
| Scanned PDF | Refused with a clear message at first, text recognition later | One problem at a time |

**Start with 3 to 5 good documents, not 50.** One bad document gives bad advice with a source that looks serious. Prefer guides from agricultural institutes, universities and seed companies, for our species: tomato, pepper, lettuce, cucumber.

**To test it:** 10 more questions, each with the page where the answer is, and 3 whose answer is in no document. First measure whether the right page is found, then whether the answer is good. They are two different mistakes.

## Rules that do not change

- It only reads: it never changes an order.
- No data means "Je n'ai aucune donnée là-dessus".
- A cause is always "possible".
- A number that was not in the data is marked "À vérifier".
- Everything stays on the PC, with no paid service.

## A bigger model?

**Suggestion: not now.** The card has 4 GB and Qwen3 4B uses about 3. Most mistakes come from what the model receives, so a better search helps more. Try another model of the same size only when the 30 questions exist, to compare fairly.

## Decisions waiting for the team

| # | Question | Suggestion |
|---|---|---|
| 1 | Which 5 to 10 questions would the supervisor really ask? **The most important one** | |
| 2 | Which documents do we have, in which languages, scanned or not? | |
| 3 | Who chooses the documents? | Only documents approved by one of us |
| 4 | If no document answers? | Say so, without general knowledge |
| 5 | If a guide and our results disagree? | Show both, our results first |
| 6 | Is 10 to 20 seconds acceptable for a better answer? | Yes |
| 7 | May it give advice, such as "semez 10 % de plus"? | Only with a source, from a document or our own data |
