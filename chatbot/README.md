# The chatbot

The supervisor asks a question about an order or a period, and gets a short answer in French. Later, they add their own guides and papers, and the chat answers from them too (this is called RAG).

**Everything runs on our PC.** No paid service, and the customers' names never leave the PC.

| Part | State |
|---|---|
| The language model, on our graphics card | 🟢 Works |
| Finding the order or period of a question, numbers from the reports | 🟢 Works, tested with invented data |
| [Test page](#the-test-page), with its own files | 🟢 Works |
| Chat page in the website, with its memory | ⚪ To build |
| Questions on documents (RAG) | ⚪ To build |

| File | Content |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | How it works: the parts, the documents, the database, the endpoints |
| [`chat.py`](chat.py) | The chatbot itself, without any page |
| [`test_page/`](test_page/) | The test page |
| [`test_data/`](test_data/) | The files it answers from (`commandes.csv`, `comptages.csv`, `notes.csv`, `questions.csv`, and 30 AI-written questions in `questions_ai.csv`). Invented |
| [`requirements.txt`](requirements.txt) | Pinned Python packages for the chatbot and its test page (without the LLM) |
| `logs/` | Rotating local log (`chatbot.jsonl`, max 5 × 1 MB) of questions, subjects, timings, errors, and `llama-server` stderr (not in git) |
| [`ask.py`](ask.py) | One question from the command line |
| [`test_chat.py`](test_chat.py) | Automatic checks, without the model |
| `local.json` | Where the model is on this PC (not in git) |

## Install

The model (2.5 GB) and the program that runs it are not in git. [Links and steps](../INSTALL.md#b-chatbot). Their place on your PC is written in `local.json` (not in git), copied from [`local.example.json`](local.example.json) with `/` slashes (`"program"` for `llama-server.exe`, `"model"` for the `.gguf` file).

On the main PC, both were already installed for another project (`E:\keychain`, `E:\KeychainModels`). They are used from there and were not copied: **if that project is deleted, the chat stops.**

## The test page

```powershell
python chatbot/test_page/app.py
```

It opens <http://127.0.0.1:8022> (use `--port 9000` to change the port, or `--no-browser` to skip opening the browser). The website does not need to run, and its orders are never touched. `Ctrl+C` stops it.

- **Questions de test:** a click asks one, and shows the expected answer under the answer of the model.
- **Ce que le modèle a reçu:** the data behind an answer. If it is wrong there, the mistake is in the data or the calculation; if it is right there, the model explained it badly.
- **À vérifier:** a number of the answer that is not in the data.
- **Follow-ups:** the test page keeps the current subject and the last 3 question/answer turns in memory for follow-up questions.
- **How the model runs:** on the first question, `chat.py` starts `llama-server.exe` on a free `127.0.0.1` port (`-ngl 99 -c 8192 -np 1 --sleep-idle-seconds 300`), and strips `<think>...</think>` reasoning blocks from Qwen3's output.
- If a question fits several orders, it asks which one.

**Change the data:** open a file of `chatbot/test_data/` in Excel, change it, save. The files are read again at every question, and a mistake is explained with its line.

| File | One line is |
|---|---|
| [`commandes.csv`](test_data/commandes.csv) | An order: customer, species, plants ordered, seeds planted, dates |
| [`comptages.csv`](test_data/comptages.csv) | The count of one order on one day |
| [`notes.csv`](test_data/notes.csv) | A note on an order, or on the round of a day when `commande` is empty |
| [`questions.csv`](test_data/questions.csv) | A test question and its expected answer. Change them if you change the data |

Three orders are there on purpose: 107 has too few seeds, 108 has very good seeds from the customer, 109 was never counted. "This month" means the month of the last count.

## From the command line

```powershell
python chatbot/ask.py "Comment juges-tu ce mois ?"
python chatbot/ask.py "Pourquoi manque-t-il des plants à la commande 104 ?" --facts
python chatbot/ask.py "Comment juges-tu ce mois ?" --data prototype/server/data/nursery.db
```

The last one reads your own orders, without changing them.

## What the tests show

RTX 2050 with 4 GB: ready in about 6 seconds, then 1 to 5 seconds per answer, with about 3 GB of the card in use. The card is freed after 5 minutes without a question.

The 10 questions of `questions.csv`, after Phase 1 (26/12/2026):

| Result | Questions |
|---|---|
| **10 right** | Month summary with explicit causes (too few seeds vs. weak germination), order to watch first, both missing-plant causes, ambiguous Client C tomato, never-counted pepper, customer vs. nursery seeds comparison, weakest species, temperature (no data), empty month |

The 30 AI-written questions in [`questions_ai.csv`](test_data/questions_ai.csv) (first untuned run, 28/12/2026):

| Result | Count | Notes |
|---|---|---|
| **Right** | **26 / 30** (86.7 %) | All 30 subjects matched; 0.3–1.8 s warm (8.9 s cold start) |
| **Vague** | **3 / 30** | Q14 (`la 104`) and Q16 (`combien plants la 104`) omitted sprouted counts; Q17 (`bilan decembre`) said Client E was "en retard" alongside "manque de semis" |
| **Wrong** | **1 / 30** | Q29 (`Client B ce mois-ci`) mis-added `670 + 790 = 2080` and invented `482` missing plants (`unknown_numbers` flagged `2080`, `1598`, `482`) |

In the first trial the model had to search alone, and took the wrong order twice. **Now the server finds the order and says what matters, and the model only explains.** It can still miss something: check important answers with "Ce que le modèle a reçu".

## What's left

More test questions, a wider search in the data, the page in the website, then the documents. The full plan and the suggestions: [FUTURE.md](FUTURE.md).
