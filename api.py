"""HTTP API around the triage engine.

    uvicorn api:app --reload          # http://localhost:8000/docs
    TRIAGE_MODE=llm uvicorn api:app   # use Claude for type/urgency (needs ANTHROPIC_API_KEY)

The engine is stateless; a real deployment would put a ticket store with a unique
index on Message-ID behind POST /triage so retries can never create two tickets.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from triage.parse import load_email
from triage.pipeline import triage
from triage.rules import load_clients

ROOT = Path(__file__).parent
CLIENTS = load_clients(ROOT / "data" / "clients.csv")
MAX_EMAIL_BYTES = 200_000
MAX_BATCH = 100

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
        rows = triage([load_email(p) for p in paths], CLIENTS, _llm)
    return [asdict(r) for r in rows]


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
