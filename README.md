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
| v1 | 90% | **30%** | - |
| v2 | 90% | 60% (used to build v2) | **42%** |

- Blind set 2, field by field: sender 100%, company 92%, urgency 92%, request type 42%.
- Each blind set was written by a separate AI agent that never saw the code.
- Each version was committed and tagged *before* it was run on new data (`git log --oneline`).
- Full per-email results are in [`results/`](results/).

## Run it

```bash
python run.py                                        # rules mode, no dependencies -> output/results_rules.{csv,md}
python eval.py output/results_rules.csv data/labels.csv
python run.py data/heldout2/emails --out output/b2 && python eval.py output/b2/results_rules.csv data/heldout2/labels.csv

pip install -r requirements-api.txt pytest httpx
pytest -q                                            # 20 tests
uvicorn api:app --reload                             # REST API, docs at http://localhost:8000/docs
docker build -t triage . && docker run -p 8000:8000 triage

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
| `api.py` | FastAPI: `POST /triage`, `POST /triage/batch`, `GET /health`. Rejects inputs that are too large or malformed. |

The rule I designed around: **the model proposes, code decides.** The sender, the client lookup and the safety checks are never left to a model. `tests/test_triage.py::test_llm_cannot_override_injection_guard` checks that even a fooled model cannot un-quarantine an attack.

## Where and how AI was used

I built this with **Claude Code** (Anthropic) as a pair programmer, and I am disclosing it because you asked.

- **AI wrote most of the code and the 20 dev emails, under my direction.** I set the requirements, the design rule above, the label definitions and the evaluation method, and I reviewed the code.
- **The two blind test sets were written by separate AI agents** that were not allowed to read the code. This keeps the test emails independent of the rules.
- **Bugs found during review and fixed** (all visible in `git log`):
  - The injection regex flagged a legitimate "please send API credentials" request as an attack.
  - The "acting for a client" check matched the word "Al" in any text.
  - Keyword matching counted "accounts" (the finance team) as a user-account request.
  - Outlook-style forwards were not unwrapped.
  - A shell-escaping slip put a literal backspace character into 16 regexes, so `\b` silently matched nothing.
  - Windows consoles crashed when printing Arabic text.
- **What I would not trust AI on without checking:** the labels (I reviewed them), the accuracy claims (measured, not estimated) and the safety logic (covered by tests).

All data is synthetic. Domains use the reserved `.example` TLD, and all people are fictional.
