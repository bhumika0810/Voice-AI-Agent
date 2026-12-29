# Repair visit agent

A text simulation of a voice agent for a home appliance repair service. It calls the 10 customers booked for tomorrow, confirms, cancels or moves each visit, collects the details, fills free slots from a waiting list of 4, and sends unclear or urgent cases to a human. All data is made up.

**Core idea:** the LLM understands language; plain Python and SQL make every decision.

## Setup

You need Docker (or see "Without Docker" below), Python 3.11 and `make`. The first question to the FAQ downloads the search model (about 120 MB).

```bash
make setup        # virtual environment, packages, .env
# put GROQ_API_KEY in .env (free key: https://console.groq.com)
make demo         # databases, fresh data, screen on http://localhost:8501
```

### Without Docker (macOS, Homebrew)

The `make` targets that use the databases call Docker, so run the Python commands directly instead.

```bash
brew tap mongodb/brew
brew install postgresql@16 mongodb-community
brew services start mongodb-community         # port 27017

# a separate PostgreSQL on port 5433, as in .env.example
export PATH="$(brew --prefix postgresql@16)/bin:$PATH"
initdb -D ~/voice-pg
pg_ctl -D ~/voice-pg -o "-p 5433" -l ~/voice-pg/server.log start
psql -p 5433 postgres -c "CREATE ROLE repair LOGIN PASSWORD 'repair'"
createdb -p 5433 -O repair repair
createdb -p 5433 -O repair repair_test

make setup                                    # does not need Docker
# in .env: set GROQ_API_KEY, and MONGO_URL=mongodb://localhost:27017
.venv/bin/python -m app.seed                  # load fresh data
.venv/bin/python -m streamlit run ui.py --server.address localhost   # http://localhost:8501
```

| Instead of | Run |
|---|---|
| `make demo-video` | `.venv/bin/python -m scripts.prepare_demo`, then the `streamlit` command above |
| `make test` | `.venv/bin/python -m pytest -q` |
| `make test-cases` | `.venv/bin/python -m scripts.run_cases` |
| `make traces` | `.venv/bin/python -m scripts.run_traces` |
| `make show-data` | `.venv/bin/python -m scripts.show_data` |

### Commands

| Command | What it does |
|---|---|
| `make test` | Unit and whole-call tests, offline, no key needed |
| `make test-cases` | Runs the 8 assignment cases with the model in `.env` and writes `RESULTS.md` |
| `make traces` | Sends one successful and one failed trace to LangSmith (needs `LANGSMITH_API_KEY`) |
| `make show-data` | Prints the SQL schedule, one MongoDB document and the cases sent to a human |
| `make demo-video` | Like `demo`, with 7 calls already made (see `DEMO_SCRIPT.md`) |
| `make down` | Stops the databases and deletes their data |

No key yet? Set `LLM_PROVIDER=fake` and `EMBEDDINGS=fake` in `.env`. That uses a keyword stub: good for the flow, not for judging language understanding. `RESULTS.md` always says which model produced it.

`make test` and `make test-cases` use a separate database, so they never touch the demo data.

## Architecture

The flow diagram is in [docs/flow.md](docs/flow.md) and the integration design in [docs/integration.md](docs/integration.md). To host the demo online, see [docs/deploy.md](docs/deploy.md).

| Part | File |
|---|---|
| Graph and routing | `app/graph.py`, `app/state.py` |
| Agent 1, calling | `app/nodes/calling.py` |
| Agent 2, details | `app/nodes/detail.py` |
| Agent 3, decision | `app/nodes/decision.py` for one call, `app/scheduler.py` for the day |
| Guard on every sentence | `app/nodes/guard.py`, `app/rules.py` |
| Danger, do-not-call, questions | `app/nodes/support.py`, `app/rag.py` |
| Model calls and output format | `app/llm.py`, `app/prompts.py`, `app/schemas.py` |
| Screen | `ui.py`, look in `assets/style.css` and `.streamlit/config.toml` |
| Databases | `app/pg.py`, `app/mongo.py`, `sql/` |

- **Turns.** The graph pauses with `interrupt()` for each customer reply and for the human. State is saved in PostgreSQL, so a paused call survives a restart.
- **Model.** Groq `openai/gpt-oss-120b` with a strict JSON schema. Real answers are cached in `.cache/`. A 429 waits and tries again. A timeout or invalid output gets one retry, then a human. An empty reply, which Groq sends now and then, gets up to two extra tries. FAQ answers use medium reasoning effort, because low effort often gave empty replies; understanding a sentence uses low.
- **RAG.** FAISS with `multilingual-e5-small` (8-bit, run with ONNX) over `data/faq.md` and `data/price_list.md`. An answer is used only if its source was retrieved and its numbers appear in that source.

## Which data lives where, and why

| Database | Data | Why it belongs there |
|---|---|---|
| PostgreSQL | customers, technicians, slots, visits, bookings, waiting list, call responses, human queue | These rows relate to each other and must be correct. Transactions and unique indexes keep them so |
| MongoDB | transcripts, extractions, decision logs | Nested records of different shapes that are written once, read by `call_id`, and never used to decide who gets a slot |

The final schedule is the set of `confirmed` rows in `bookings`; there is no second copy to go out of step.

**No double booking.** Two partial unique indexes in `sql/schema.sql` allow one active booking per technician, date and slot, and one active booking per visit. If two calls race, PostgreSQL rejects the second and the code tries the next free technician. `tests/test_booking.py` runs eight threads at one free place.

**Queries**

- Tomorrow's schedule by technician: `sql/schedule.sql`
- Cases sent to a human: `db.decision_logs.find({"sent_to_human": true}).sort({at: 1})`

## Assumptions

- "Tomorrow" is in India time. There are four slots per technician: 09-11, 11-13, 14-16 and 16-18.
- Pressing 1 confirms the booked slot, so the slot is not asked for again. The customer can still name another time.
- When rescheduling, the old slot is kept until a new one is agreed.
- Any case with a human has its booking set to `held`, even if the customer had pressed 1. Only `confirmed` visits are dispatched.
- "Slot is full" means all three technicians are booked. Nobody is ever moved to make room.
- A waiting customer is offered a slot once. No answer after three dials means the next person is called.
- The assignment PDF and the build brief did not conflict. The brief only adds detail.

## Limitations

- Text only: no speech recognition and no phone line.
- The agent replies in English; only the safety message is also in Hindi.
- Rescheduling is for tomorrow only. Another day goes to a human.
- Danger keywords are broad on purpose, so "there is no smoke" also reaches a human.
- If MongoDB is down, the call stops with an error. `docs/integration.md` shows how production would queue those logs.
- The screen has one shared password (`APP_PASSWORD`), not separate users or roles.
- Groq's free tier is small. The key used here allowed 100 requests a day, and a first run of `make test-cases` needs about 15. Repeats come from the cache.
- `langchain-community`, used for FAISS and the cache, is no longer actively maintained. It works at the pinned version.
