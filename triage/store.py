"""Ticket store: one SQLite table with a UNIQUE column, so one email is at most one ticket.

The database enforces the rule, not Python. "Look it up, then insert" has a gap in
which two simultaneous retries both see "no ticket yet"; a unique index does not.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .parse import Email

SCHEMA = """CREATE TABLE IF NOT EXISTS tickets (
    id           INTEGER PRIMARY KEY,
    email_key    TEXT NOT NULL UNIQUE,
    sender_email TEXT NOT NULL,
    subject      TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""


def email_key(email: Email) -> str:
    """The Message-ID, or a fingerprint of the email when it has none.

    The Date header is part of the fingerprint: a retry carries the same Date, while a
    client who writes the same words again next week does not, and gets a new ticket.
    """
    message_id = email.message_id.strip("<> \t")
    if message_id:
        return f"message-id:{message_id}"
    parts = [email.sender_email, email.date.isoformat() if email.date else "",
             email.subject, " ".join(email.body.split())]
    return "sha256:" + hashlib.sha256(json.dumps(parts).encode()).hexdigest()


class TicketStore:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        # One short-lived connection per call: FastAPI runs requests in several threads.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, isolation_level=None)  # autocommit
        db.execute(SCHEMA)
        return db

    def find(self, email: Email) -> str | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT id FROM tickets WHERE email_key = ?", (email_key(email),)).fetchone()
        return f"T-{row[0]}" if row else None

    def get_or_create(self, email: Email) -> tuple[str, bool]:
        """Return (ticket id, True if this call created it)."""
        with closing(self._connect()) as db:
            created = db.execute(
                "INSERT INTO tickets (email_key, sender_email, subject) VALUES (?, ?, ?) "
                "ON CONFLICT (email_key) DO NOTHING",
                (email_key(email), email.sender_email, email.subject)).rowcount == 1
        return self.find(email), created

    def count(self) -> int:
        with closing(self._connect()) as db:
            return db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
