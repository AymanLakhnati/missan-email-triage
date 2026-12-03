"""Rule-based extraction: company, request type, urgency.

Deliberately simple keyword rules so every decision can be traced to a word in
the email. NOTE.md lists where this breaks.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from .guards import domain_of
from .parse import Email

REQUEST_TYPES = [  # order = tie-break priority
    "incident", "access_request", "billing", "change_request",
    "quote_request", "information",
]
TYPE_KEYWORDS: dict[str, list[str]] = {
    "incident": [
        "not working", "cannot", "can't", "can not", "error", "is down", " down ",
        "crash", "stopped", "not saving", "failed", "broken", "502", "500 error",
        "blocked", "suspicious", "sign-in attempts", "lock this down", "outage",
        # French / Arabic basics (UAE clients write in all three)
        "bloqu", "ne peuvent plus", "panne", "problème", "لا يعمل", "عطل",
    ],
    "access_request": [
        "account", "password", "permission", "access", "log in", "login",
        "credentials", "reset", "unlock", "new user", "صلاحية", "حساب", "accès",
    ],
    "billing": ["invoice", "payment", "charge", "refund", "credit note", "billing", "فاتورة", "facture"],
    "change_request": ["add a", "add an", "change", "update the", "update my", "modify", "new field", "field to", "signature"],
    "quote_request": ["quote", "quotation", "proposal", "pricing", "price", "estimate", "devis", "عرض سعر"],
    "information": ["does ", "is it possible", "out of curiosity", "wondering", "question about", "do you support"],
}

HIGH = [
    "urgent", "asap", "as soon as possible", "immediately", "today", "right now",
    "cannot", "can't", "blocked", "is down", "outage", "502", "locked", "not saving",
    "suspicious", "crash", "security", "urgence", "bloqu", "عاجل", "فوراً",
]
LOW = [
    "no rush", "no hurry", "when you have time", "nothing urgent", "not urgent",
    "out of curiosity", "next quarter", "next year", "planning", "pas urgent",
]
MEDIUM = [
    "this week", "next week", "this sunday", "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "sunday", "before", "deadline", "by end of",
    "workaround", "for now", "قبل", "avant",
]
DEFAULT_URGENCY = {
    "incident": "medium", "access_request": "medium", "billing": "medium",
    "change_request": "low", "quote_request": "low", "information": "low",
    "not_a_request": "low", "suspicious": "high", "unclear": "medium",
}

COMPANY_SUFFIX = re.compile(
    r"\b(LLC|L\.L\.C|FZE|FZCO|FZ-LLC|Ltd|Limited|Inc|SARL|PJSC|Group|Clinics?|Hotels?|"
    r"Consultants|Contracting|Solutions|Landscaping|Trading|Logistics)\b|شركة",
    re.I,
)
SIGNOFF = re.compile(r"^(regards|best|thanks|thank you|kind regards|best regards|cheers|cordialement|شكراً|شكرا|مع التحية)\b", re.I)


def load_clients(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8") as f:
        return {row["domain"].lower(): row["company"] for row in csv.DictReader(f)}


def company_from_signature(body: str) -> str:
    """Look in the last lines (after a sign-off if there is one) for a company name."""
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    start = max((i for i, l in enumerate(lines) if SIGNOFF.match(l)), default=max(len(lines) - 5, 0))
    for line in reversed(lines[start:]):
        if len(line) <= 60 and COMPANY_SUFFIX.search(line):
            return line
    return ""


def resolve_company(email: Email, clients: dict[str, str]) -> tuple[str, str]:
    """Return (company, source). The registry wins; a signature is only a hint."""
    domain = domain_of(email.sender_email)
    if domain in clients:
        return clients[domain], "registry"
    sig = company_from_signature(email.body)
    return (sig, "signature") if sig else ("", "none")


def _hits(text: str, words: list[str]) -> list[str]:
    return [w for w in words if w in text]


def classify_type(email: Email) -> tuple[str, dict[str, int]]:
    text = f" {email.subject}\n{email.body} ".lower()
    scores = {t: len(_hits(text, TYPE_KEYWORDS[t])) for t in REQUEST_TYPES}
    if len(email.body.split()) < 8:
        return "unclear", scores        # too little text to judge
    best = max(REQUEST_TYPES, key=lambda t: (scores[t], -REQUEST_TYPES.index(t)))
    return (best if scores[best] > 0 else "unclear"), scores


def classify_urgency(email: Email, request_type: str) -> str:
    # Body only: subject lines shout ("URGENT!!!") more than the content justifies.
    text = email.body.lower()
    if _hits(text, LOW):
        return "low"
    if _hits(text, HIGH):
        return "high"
    if _hits(text, MEDIUM):
        return "medium"
    return DEFAULT_URGENCY.get(request_type, "medium")


def multiple_requests(email: Email, scores: dict[str, int]) -> bool:
    numbered = len(re.findall(r"^\s*\d[\).]\s", email.body, re.M)) >= 2
    return numbered and sum(1 for s in scores.values() if s > 0) >= 2
