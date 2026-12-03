"""Read .eml files and isolate the part of the body that is actually new.

Two things make naive extraction wrong on real mail:
  1. Quoted history ("On ... wrote:", "-----Original Message-----", "> ...")
     carries old requests and old urgency words.
  2. Internal forwards: the real requester is inside the forwarded block,
     not the colleague who pressed "Forward".
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

INTERNAL_DOMAIN = "missan.example"

QUOTE_MARKERS = [
    re.compile(r"^On .{5,200}wrote:\s*$", re.M),
    re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.M | re.I),
    re.compile(r"^>", re.M),
]
# Gmail: "---------- Forwarded message ---------"; Outlook: "-----Original Message-----"
FORWARD_MARKER = re.compile(r"^-{2,}\s*(Forwarded message|Original Message)\s*-{2,}\s*$", re.M | re.I)


@dataclass
class Email:
    id: str
    sender_name: str
    sender_email: str
    subject: str
    date: datetime | None
    body: str              # new text only: quotes removed, internal forward unwrapped
    forwarded_by: str = ""  # internal colleague who forwarded it, if any
    message_id: str = ""    # RFC 5322 Message-ID: the idempotency key for ticket creation
    dmarc: str = ""         # from Authentication-Results (RFC 8601): pass / fail / "" if absent


def strip_quoted(text: str) -> str:
    """Cut the body at the first sign of quoted history."""
    cut = len(text)
    for marker in QUOTE_MARKERS:
        m = marker.search(text)
        if m:
            cut = min(cut, m.start())
    return text[:cut].strip()


def unwrap_forward(text: str) -> tuple[str, str, str] | None:
    """If text contains a forwarded message, return (name, email, inner_body)."""
    m = FORWARD_MARKER.search(text)
    if not m:
        return None
    inner = text[m.end():].lstrip("\n")
    headers, _, inner_body = inner.partition("\n\n")
    from_line = next((l for l in headers.splitlines() if l.lower().startswith("from:")), "")
    name, addr = parseaddr(from_line[5:].strip())
    if not addr:
        return None
    return name, addr.lower(), inner_body.strip()


def _dmarc_result(auth_results: str) -> str:
    m = re.search(r"\bdmarc=(\w+)", auth_results, re.I)
    return m.group(1).lower() if m else ""


def load_email(path: Path) -> Email:
    msg = BytesParser(policy=policy.default).parse(path.open("rb"))
    name, addr = parseaddr(str(msg["From"]))
    body_part = msg.get_body(preferencelist=("plain",))
    raw = body_part.get_content() if body_part else ""
    try:
        date = parsedate_to_datetime(str(msg["Date"]))
    except (TypeError, ValueError):
        date = None

    email = Email(
        id=path.stem,
        sender_name=name,
        sender_email=addr.lower(),
        subject=str(msg["Subject"] or ""),
        date=date,
        body=strip_quoted(raw),
        message_id=str(msg["Message-ID"] or "").strip(),
        dmarc=_dmarc_result(str(msg["Authentication-Results"] or "")),
    )

    # Only unwrap when OUR staff forwarded it. If a client forwards a colleague's
    # mail, the client who forwarded is still the requester.
    fwd = unwrap_forward(raw)
    if fwd and email.sender_email.endswith("@" + INTERNAL_DOMAIN):
        email.forwarded_by = email.sender_email
        email.sender_name, email.sender_email, inner = fwd
        email.body = strip_quoted(inner)
    return email


def load_dir(folder: Path) -> list[Email]:
    return [load_email(p) for p in sorted(folder.glob("*.eml"))]
