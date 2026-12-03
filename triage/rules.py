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
# Each entry is a regex fragment matched at a word start (see _hits), so "crash"
# matches "crashed" but "account" does NOT match "accounts" (the finance team).
TYPE_KEYWORDS: dict[str, list[str]] = {
    "incident": [
        r"not (working|loading|saving|opening|syncing)", r"cannot", r"can'?t", r"can not",
        r"error", r"is down\b", r"crash", r"stopped", r"failed", r"broken", r"502\b", r"500\b",
        r"blocked", r"suspicious", r"sign-in attempts", r"lock this down", r"outage",
        # symptoms people describe instead of naming the problem
        r"spins?\b", r"stuck\b", r"nothing (is |gets |was )?saved", r"blank (page|screen)",
        r"freez", r"(very |really |so )slow\b", r"throws? (you|me|us) (back|out)",
        r"doesn'?t work", r"won'?t (load|open|start|work)", r"keeps? (crashing|failing|logging)",
        # French / Arabic basics (UAE clients write in all three)
        r"bloqu", r"ne peuvent plus", r"ne fonctionne", r"panne", r"problème", r"لا يعمل", r"عطل",
    ],
    "access_request": [
        r"(user|new|an|her|his|their|create|windream|email) accounts?\b", r"accounts? (for|is locked|locked)",
        r"password", r"permission", r"access\b", r"log ?in\b", r"credentials", r"reset", r"unlock",
        r"new (user|starter|joiner|receptionist|employee|staff)", r"get into", r"same rights",
        r"صلاحية", r"حساب", r"accès",
    ],
    "billing": [r"invoice", r"payment", r"charged?\b", r"charges\b", r"refund", r"credit note",
                r"billing", r"billed", r"فاتورة", r"factur"],
    "change_request": [r"add an?\b", r"change", r"update (the|my|our)", r"modify", r"new field",
                       r"field to", r"signature", r"version of", r"would like (a|an|to have)"],
    "quote_request": [r"quote", r"quotation", r"proposal", r"pricing", r"price", r"estimate",
                      r"cost\b", r"how much", r"demo\b", r"devis", r"عرض سعر"],
    "information": [r"does\b", r"is it possible", r"out of curiosity", r"wondering",
                    r"question about", r"do you support", r"compatible", r"just (gathering|checking)"],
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
    return [w for w in words if re.search(r"(?<!\w)" + w, text)]


def classify_type(email: Email) -> tuple[str, dict[str, int]]:
    text = f" {email.subject}\n{email.body} ".lower()
    scores = {t: len(_hits(text, TYPE_KEYWORDS[t])) for t in REQUEST_TYPES}
    if len(email.body.split()) < 8:
        return "unclear", scores        # too little text to judge
    best = max(REQUEST_TYPES, key=lambda t: (scores[t], -REQUEST_TYPES.index(t)))
    return (best if scores[best] > 0 else "unclear"), scores


def urgency_evidence(email: Email, request_type: str) -> tuple[str, list[str]]:
    """Return (urgency, the words that decided it). Empty list = type default."""
    # Body only: subject lines shout ("URGENT!!!") more than the content justifies.
    text = email.body.lower()
    for level, words in (("low", LOW), ("high", HIGH), ("medium", MEDIUM)):
        hits = _hits(text, words)
        if hits:
            return level, hits
    return DEFAULT_URGENCY.get(request_type, "medium"), []


def classify_urgency(email: Email, request_type: str) -> str:
    return urgency_evidence(email, request_type)[0]


def matched_text(email: Email, patterns: list[str]) -> list[str]:
    """The actual words in the email that the given patterns matched (for humans)."""
    text = f"{email.subject}\n{email.body}"
    found: list[str] = []
    for p in patterns:
        for m in re.finditer(r"(?<!\w)" + p, text, re.I):
            if m.group(0) and m.group(0).lower() not in (f.lower() for f in found):
                found.append(m.group(0))
    return found


def type_evidence(email: Email) -> dict[str, list[str]]:
    """Keyword hits per request type, for explaining a decision."""
    text = f" {email.subject}\n{email.body} ".lower()
    return {t: _hits(text, TYPE_KEYWORDS[t]) for t in REQUEST_TYPES}


def multiple_requests(email: Email, scores: dict[str, int]) -> bool:
    numbered = len(re.findall(r"^\s*\d[\).]\s", email.body, re.M)) >= 2
    return numbered and sum(1 for s in scores.values() if s > 0) >= 2
