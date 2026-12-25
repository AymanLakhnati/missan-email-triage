"""HTTP API around the triage engine.

    uvicorn api:app --reload          # http://localhost:8000/docs
    TRIAGE_MODE=llm uvicorn api:app   # use Claude for type/urgency (needs ANTHROPIC_API_KEY)

The engine is stateless. Tickets are kept in SQLite (triage/store.py) with a unique
index on Message-ID, so sending the same email twice never creates two tickets.
TRIAGE_DB sets the database path (default: storage/tickets.db).
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from triage.parse import Email, load_email
from triage.pipeline import Row, triage
from triage.rules import load_clients
from triage.store import TicketStore

ROOT = Path(__file__).parent
CLIENTS = load_clients(ROOT / "data" / "clients.csv")
MAX_EMAIL_BYTES = 200_000
MAX_BATCH = 100
store = TicketStore(os.environ.get("TRIAGE_DB", ROOT / "storage" / "tickets.db"))

app = FastAPI(title="Client email triage", version="2.1",
              description="Extracts sender, company, request type and urgency, and decides an action. "
                          "Safety checks run in code and override any model output.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])

_llm = None
if os.environ.get("TRIAGE_MODE") == "llm":
    from triage.llm import make_client
    _llm = make_client()


class EmailIn(BaseModel):
    eml: str = Field(..., description="Raw RFC 5322 email: headers, blank line, body.")


class BatchIn(BaseModel):
    emails: list[EmailIn] = Field(..., max_length=MAX_BATCH)


def _save(emails: list[Email], rows: list[Row]) -> list[dict]:
    """Create the tickets, or point to the ticket an earlier request already created."""
    tickets: dict[str, str | None] = {}
    for e, r in zip(emails, rows):
        if r.action == "create_ticket":
            tickets[r.id], created = store.get_or_create(e)
        elif r.action == "hold_for_human_review" or r.action.startswith("append_to_ticket:"):
            tickets[r.id], created = store.find(e), False
        else:  # quarantined or ignored: never touches the store
            continue
        if tickets[r.id] and not created and not r.action.startswith("append_to_ticket:"):
            r.action = f"append_to_ticket:{tickets[r.id]}"
            r.trace[-1].update(verdict=r.action, status="ok",
                               detail=f"This email already created {tickets[r.id]}: no duplicate ticket.")
    out = []
    for r in rows:
        # Linked inside this batch: "append_to_ticket:000" points to the row with id 000.
        linked = r.action.removeprefix("append_to_ticket:")
        out.append(asdict(r) | {"ticket_id": tickets.get(r.id) or tickets.get(linked)})
    return out


def _run(raw: list[str]) -> list[dict]:
    for r in raw:
        if len(r.encode("utf-8")) > MAX_EMAIL_BYTES:
            raise HTTPException(413, f"Email larger than {MAX_EMAIL_BYTES} bytes")
        if "\n\n" not in r.replace("\r\n", "\n") or "from:" not in r.lower():
            raise HTTPException(422, "Expected headers (including From:), a blank line, then the body")
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for i, r in enumerate(raw):
            p = Path(tmp) / f"{i:03d}.eml"
            p.write_text(r, encoding="utf-8")
            paths.append(p)
        emails = [load_email(p) for p in paths]
    return _save(emails, triage(emails, CLIENTS, _llm))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "llm" if _llm else "rules", "clients": len(CLIENTS)}


@app.post("/triage")
def triage_one(body: EmailIn) -> dict:
    return _run([body.eml])[0]


@app.post("/triage/batch")
def triage_batch(body: BatchIn) -> list[dict]:
    """Batch keeps thread/duplicate linking across the emails sent together."""
    return _run([e.eml for e in body.emails])
