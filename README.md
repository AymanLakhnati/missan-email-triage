# Client email triage

Reads client emails. Extracts **sender, company, request type and urgency**, then decides an **action**: create a ticket, add to an existing ticket, hold for a human, quarantine, or ignore. Safety checks run in code and override any model.

**Live demo:** https://aymanlakhnati.github.io/missan-email-triage/ runs the same Python code in your browser through Pyodide. It has three views:
- Inbox: step through any of the 42 emails.
- Evaluation: run all 42 and watch each one get scored against its hand label.
- "Inject an attack": add a prompt injection to any email and watch it get quarantined.

**Where it fails:** [NOTE.md](NOTE.md) (one page).

## Results

| all 4 fields right | dev (20) | blind set 1 (10) | blind set 2 (12) |
|---|---|---|---|
| rules v1 | 90% | **30%** | - |
| rules v2 | 90% | 60% (used to build v2) | **42%** |
| **rules v2 + Claude** (`--mode llm`) | 90% | **100%** | **92%** |

- With rules alone, nearly every blind-set miss was request type (42%). Adding Claude for that field brought it to 100% on both blind sets. The code did not change between the rules runs and the Claude runs.
- The one blind-set miss with Claude: g09, a spoofed domain whose signature names a real client. Claude filled in the company, but the email was still quarantined.
- Cost of this safety design: when rules and Claude disagree, the email goes to a person. On blind set 2 that sent 5 correctly labelled emails to review instead of auto-ticketing them.
- Each blind set was written by a separate AI agent that never saw the code.
- Each version was committed and tagged *before* it was run on new data (`git log --oneline`).
- Full per-email results are in [`results/`](results/) (`v1`, `v2` = rules, `claude` = rules + Claude).

## Run it

```bash
python run.py                                        # rules mode, no dependencies -> output/results_rules.{csv,md}
python eval.py output/results_rules.csv data/labels.csv
python run.py data/heldout2/emails --out output/b2 && python eval.py output/b2/results_rules.csv data/heldout2/labels.csv

pip install -r requirements-api.txt pytest httpx
pytest -q                                            # 31 tests
uvicorn api:app --reload                             # REST API, docs at http://localhost:8000/docs
docker build -t triage . && docker run -p 8000:8000 -v triage-tickets:/app/storage triage

pip install -r requirements-llm.txt                  # optional Claude layer (needs ANTHROPIC_API_KEY)
python run.py --mode llm
```

## Design

```
.eml -> parse -> identify -> guard -> classify -> decide
        code     code       code     rules or     code
                                     Claude
```

| file | what it does |
|---|---|
| `triage/parse.py` | Strips quoted history. Unwraps forwards from our own staff, so the client is the requester. Reads `Message-ID` and `Authentication-Results`. |
| `triage/guards.py` | Prompt injection (including hidden HTML comments), lookalike domains, DMARC fail, free-mail and unknown senders, "on behalf of" a client, auto-replies and newsletters, thread and Message-ID dedup. |
| `triage/rules.py` | Client registry lookup, keyword classification, urgency. Every decision can be traced to a word. |
| `triage/llm.py` | Optional. Claude with a strict Pydantic schema and **no tools**. The email is passed as untrusted data. |
| `triage/pipeline.py` | Combines the steps. Guards override rules and the model. Every row carries a `trace` explaining each step. |
| `triage/store.py` | SQLite ticket table with a unique index on the email's key. One email is at most one ticket, across requests and restarts. |
| `api.py` | FastAPI: `POST /triage`, `POST /triage/batch`, `GET /health`. Saves tickets in the store. Rejects inputs that are too large or malformed. |

The rule I designed around: **the model proposes, code decides.** The sender, the client lookup and the safety checks are never left to a model. `tests/test_triage.py::test_llm_cannot_override_injection_guard` checks that even a fooled model cannot un-quarantine an attack.

## No duplicate tickets

Mail systems retry, so the API can receive the same email twice. The first request creates the ticket. Any later one gets the same ticket back:

| request | `action` | `ticket_id` |
|---|---|---|
| first | `create_ticket` | `T-1` |
| same email again | `append_to_ticket:T-1` | `T-1` |

- **The database enforces it.** The key column is `UNIQUE` and the insert is `ON CONFLICT DO NOTHING`. Checking first and inserting after would let two simultaneous retries both create a ticket.
- **No Message-ID?** The key is a SHA-256 of sender, date, subject and body. The date is included so that a client who sends the same words again next week gets a new ticket.
- **Quarantined and ignored emails never touch the store**, so an attack cannot reserve a Message-ID.
- Tickets live in `storage/tickets.db`; set `TRIAGE_DB` to move it. The command-line `run.py` and the live demo do not use the store.
- In a batch, `append_to_ticket:000` still means "same thread as email 000 of this batch"; `ticket_id` gives the stored ticket.

## Tooling and AI use

You asked candidates to say where and how they used AI, so here it is.

| | |
|---|---|
| **Built with** | An AI coding assistant (Claude Code), the same way your team uses AI tools. I owned the requirements, the design rule above, the label definitions and the evaluation method. |
| **Test data** | Generated with AI. The two blind sets came from separate sessions that had no access to the code, so they could not be shaped to fit the rules. |
| **Verified by** | 31 automated tests, three labelled test sets, and code review. |
| **Caught in review** | 6 defects, all fixed and visible in `git log`. Examples: a regex that flagged a legitimate credential request as an attack; "accounts" (the finance team) counted as a user-account request; Outlook forwards not unwrapped; a shell-escaping slip that silently broke 16 regexes. |
| **Not taken on trust** | The accuracy numbers (measured, not estimated), the labels (reviewed) and the safety logic (tested). |

All data is synthetic. Domains use the reserved `.example` TLD, and all people are fictional.
