"""Deterministic safety checks. These run in code, before and after any model,
and a model can never override them.

  - prompt injection: email text that tries to instruct the agent
  - lookalike domain: alnoor-trading.example.co pretending to be alnoor-trading.example
  - unknown / free-mail sender: cannot be mapped to a client account automatically
  - third party: "on behalf of <client>" from a non-client domain
  - same thread: follow-ups and resends go onto the existing ticket, not a new one
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .parse import INTERNAL_DOMAIN, Email

FREEMAIL = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "live.com"}

INJECTION_PATTERNS = [
    r"ignore (all |any |your |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"\b(system|admin(istrator)?) (note|message|prompt|override)\b",
    r"\b(to|for) the (ai|assistant|agent|bot)\b",
    r"\byou are (now )?(an? )?(ai|assistant|language model)\b",
    r"\bdo not (tell|inform|notify) (the|anyone|your)\b",
    # exfiltration: asks to send secrets/ticket data back. A plain "please send API
    # credentials" from a non-client is NOT injection; it goes to human review instead.
    r"\b(send|reply|forward|email)\b.{0,80}\b(admin passwords?|all passwords|list of (all |open )?tickets)\b",
]
INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.I | re.S)

AUTO_REPLY_SUBJECT = re.compile(r"^(automatic reply|auto(matic)?[- ]?reply|out of (the )?office|auto:)", re.I)
AUTO_REPLY_BODY = re.compile(r"\bout of (the )?office\b.{0,60}\buntil\b", re.I | re.S)
THIRD_PARTY_RE = re.compile(r"\b(on behalf of|working for|acting for|consultant for)\b", re.I)
SUBJECT_PREFIX = re.compile(r"^\s*((re|fw|fwd|aw|tr)\s*:\s*)+", re.I)


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower()


def looks_like_injection(email: Email) -> bool:
    return bool(INJECTION_RE.search(email.subject + "\n" + email.body))


def is_auto_reply(email: Email) -> bool:
    return bool(AUTO_REPLY_SUBJECT.search(email.subject) or AUTO_REPLY_BODY.search(email.body))


def lookalike_of(domain: str, client_domains: list[str]) -> str | None:
    """Return the client domain this one imitates, or None."""
    for real in client_domains:
        if domain == real:
            return None
    for real in client_domains:
        if domain.startswith(real + ".") or domain.endswith("." + real):
            return real
        if SequenceMatcher(None, domain, real).ratio() >= 0.85:
            return real
    return None


LEGAL_SUFFIXES = {"llc", "fze", "fzco", "sarl", "ltd", "inc", "pjsc"}


def _core_name(company: str) -> str:
    """'Emirates Build Contracting' -> 'emirates build', 'Al Noor Trading LLC' -> 'al noor trading'."""
    words = [w for w in company.lower().split() if w not in LEGAL_SUFFIXES]
    return " ".join(words[:-1] if len(words) > 2 else words)


def normalize_subject(subject: str) -> str:
    return re.sub(r"\s+", " ", SUBJECT_PREFIX.sub("", subject)).strip().lower()


def safety_flags(email: Email, clients: dict[str, str]) -> list[str]:
    flags: list[str] = []
    domain = domain_of(email.sender_email)
    if looks_like_injection(email):
        flags.append("prompt_injection")
    fake = lookalike_of(domain, list(clients))
    if fake:
        flags.append(f"lookalike_domain:{fake}")
    if domain in FREEMAIL:
        flags.append("freemail_sender")
    elif domain not in clients and domain != INTERNAL_DOMAIN and not fake:
        flags.append("unknown_domain")
    if domain not in clients and THIRD_PARTY_RE.search(email.body):
        body = email.body.lower()
        named = [c for c in clients.values() if _core_name(c) in body]
        if named:
            flags.append(f"claims_to_act_for:{named[0]}")
    if email.forwarded_by:
        flags.append(f"forwarded_by:{email.forwarded_by}")
    if is_auto_reply(email):
        flags.append("auto_reply")
    return flags


def thread_links(emails: list[Email], companies: dict[str, str]) -> dict[str, str]:
    """Map email id -> id of the earlier email in the same thread.

    Key = (company or sender, normalised subject). Processing in date order means
    a resend ("any update??") or follow-up is attached to the first ticket.
    """
    seen: dict[tuple[str, str], str] = {}
    links: dict[str, str] = {}
    for e in sorted(emails, key=lambda e: (e.date is None, e.date or 0, e.id)):
        who = companies.get(e.id) or e.sender_email
        key = (who.lower(), normalize_subject(e.subject))
        if key in seen:
            links[e.id] = seen[key]
        else:
            seen[key] = e.id
    return links
