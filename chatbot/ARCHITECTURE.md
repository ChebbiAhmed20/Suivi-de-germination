# Architecture of the chatbot

> [`chat.py`](chat.py) and the [test page](README.md#the-test-page) exist: finding the subject, the numbers, the answer, the check. The documents, the memory and the page in the website are the plan.

## The main idea

**The server finds and calculates, the model only explains.** The numbers come from [`reports.py`](../prototype/server/reports.py), the same file as the reports, so the chat and a report can never disagree.

```mermaid
flowchart LR
  Q["Question"] --> F["Server: which order,<br/>period or species?"]
  F --> N["Numbers and conclusions<br/>reports.py"]
  F --> D["Passages of the documents<br/>that fit the question"]
  N --> M["Qwen3 4B<br/>explains in French"]
  D --> M
  M --> C["Server: is every number<br/>in what was given?"]
  C --> A["Answer, with its sources"]
```

| Rule | Why |
|---|---|
| The server chooses the data, not the model | In the trial, the model took the wrong order of the same customer |
| If two orders fit, the chat asks which one | The same reason |
| The numbers of the answer are compared with the data given | A small model can invent |
| Without data, the answer is "Je n'ai aucune donnée là-dessus" | Asked by the supervisor |
| The chat reads, it never changes anything | Decided on 25/12/2026 |
| A cause is always "possible" | The numbers do not prove a cause |

## The files

| File | Work |
|---|---|
| [`chat.py`](chat.py) | `read_folder`, `read_database`: the data. `find`: the order or period of a question. `facts`: what the model receives. `Model`: starts, asks and stops the model. `unknown_numbers`: the check |
| [`test_page/app.py`](test_page/app.py) | The small server of the test page |
| [`test_page/page.html`](test_page/page.html) | The page, in one file, with nothing to build |

**The test files become a database in memory**, with the same [`schema.sql`](../prototype/server/schema.sql) as the website. So the test uses exactly the calculations of the reports, and nothing is written.

How `find` chooses, in this order: an order number, a customer (and a species), a date or month, a week, `aujourd'hui` or `hier`, then the subject of the last question (`before`), then the current month.

## The documents (RAG)

```mermaid
flowchart LR
  P["PDF added by<br/>the supervisor"] --> T["Text,<br/>page by page"] --> S["Short passages"] --> I["Search index"]
  Q["Question"] --> I --> B["The best passages"] --> M["Model"] --> A["Answer, with the document<br/>and the page"]
```

- **A comparison** puts the guide and our data side by side: "the guide gives 85 to 90 %, you had 66 %", with the page.
- **If no passage fits**, the chat says so and does not answer from memory.
- **A scanned PDF** has no text: it needs a text recognition step first.
- **Still to choose:** how passages are searched, by words, by meaning, or both. The comparison and a suggestion: [FUTURE.md](FUTURE.md#the-documents).

## Sharing the graphics card

The card has 4 GB and the chat model takes most of it, so the two models take turns:

1. The photos are counted first.
2. The chat model is loaded at the first question.
3. It frees the card after 5 minutes without a question (done), or when new photos arrive (to do).

## The database

To add to the database of the [prototype](../prototype/ARCHITECTURE.md#the-database):

| Table | One line is |
|---|---|
| `chats` | A conversation: title, date |
| `chat_messages` | A question or an answer, with the order or period and the passages it used |
| `documents` | A document: name, file, language, number of pages |
| `passages` | A piece of a document, with its page |

Conversations are kept until the supervisor deletes them. The files are in `chatbot/documents/`, not in git.

## Endpoints

**Of the test page**, on port 8022, for this PC only:

| State | Endpoint | What it does |
|---|---|---|
| 🟢 | `POST /ask` | A question (`question`, optional `order`, `before`, `talk` for the last 3 turns). Gives `answer`, `subject`, `name`, `facts`, `seconds`, `unknown`; or `choices` when several orders fit |
| 🟢 | `GET /data` | Reloads and returns the content of the test CSV files (`commandes`, `comptages`, `notes`, `questions`) |

**Of the website**, planned:

| State | Endpoint | What it does |
|---|---|---|
| ⚪ | `POST /chat` | Asks a question, in a new conversation or an old one |
| ⚪ | `GET /chats`, `GET /chats/{id}` | The conversations, and one of them |
| ⚪ | `DELETE /chats/{id}` | Deletes a conversation |
| ⚪ | `GET /documents`, `POST /documents` | The documents, and adding one |
| ⚪ | `DELETE /documents/{id}` | Removes a document and its passages |

## How we will know it is good enough

It starts with the 10 questions of [`questions.csv`](test_data/questions.csv). The goal is about 30, with the right answer, on the invented orders: numbers, wrong names, missing data, two orders of the same customer. It is run again after each change. **A wrong number is worse than "I have no data".**
