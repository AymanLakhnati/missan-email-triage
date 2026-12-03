"""Glue: parse -> guards -> extract (rules or LLM) -> guards override -> action.

Every row carries a `trace`: one entry per step saying what was decided and which
words or checks decided it. Support staff (and the demo UI) can see *why*.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules
from .guards import safety_flags, thread_links
from .parse import Email

REVIEW_FLAGS = ("dmarc_", "prompt_injection", "lookalike_domain", "claims_to_act_for", "unknown_domain", "freemail_sender")
BLOCK_FLAGS = ("prompt_injection", "lookalike_domain", "dmarc_fail")


@dataclass
class Row:
    id: str
    sender_name: str
    sender_email: str
    company: str
    company_source: str
    request_type: str
    urgency: str
    action: str = ""
    flags: list[str] = field(default_factory=list)
    reason: str = ""
    trace: list[dict] = field(default_factory=list)


def _step(trace: list[dict], step: str, verdict: str, detail: str, status: str = "ok") -> None:
    trace.append({"step": step, "verdict": verdict, "detail": detail, "status": status})


def _quote(words: list[str], n: int = 4) -> str:
    return ", ".join(f'"{w}"' for w in words[:n]) + (" …" if len(words) > n else "")


def triage(emails: list[Email], clients: dict[str, str], llm_client=None) -> list[Row]:
    rows: dict[str, Row] = {}
    for e in emails:
        trace: list[dict] = []
        _step(trace, "Parse", e.sender_email,
              (f"Forwarded by {e.forwarded_by}; requester taken from the forwarded block. " if e.forwarded_by else "")
              + f"{len(e.body.split())} words of new text (quoted history removed).")

        company, source = rules.resolve_company(e, clients)
        _step(trace, "Company", company or "unknown",
              {"registry": "Sender domain is in the client registry.",
               "signature": "Domain not in registry; name read from signature (a hint, not proof).",
               "none": "No registry match and no company in the signature."}[source],
              "ok" if source == "registry" else "warn")

        flags = safety_flags(e, clients)
        risky = [f for f in flags if f.startswith(REVIEW_FLAGS)]
        _step(trace, "Safety checks", "blocked" if any(f.startswith(BLOCK_FLAGS) for f in flags) else ("review" if risky else "passed"),
              ", ".join(flags) if flags else "Injection, lookalike-domain, DMARC and sender checks all passed.",
              "bad" if any(f.startswith(BLOCK_FLAGS) for f in flags) else ("warn" if risky else "ok"))

        rtype, scores = rules.classify_type(e)
        evidence = rules.type_evidence(e)
        urgency, why_urgent = rules.urgency_evidence(e, rtype)
        reason = "rules"
        if rules.multiple_requests(e, scores):
            flags.append("multiple_requests")

        if llm_client is not None:
            from . import llm

            proposal = llm.extract(e, llm_client)
            if proposal is None:
                flags.append("llm_fallback_to_rules")
            else:
                rtype, urgency, reason = proposal.request_type, proposal.urgency, proposal.reason
                if source != "registry":  # registry beats anything the model reads
                    company, source = proposal.company, "llm_signature" if proposal.company else "none"

        if reason == "rules":
            _step(trace, "Request type", rtype,
                  f"Matched {_quote(evidence.get(rtype, []))}." if evidence.get(rtype) else "Too little signal to classify.",
                  "ok" if rtype != "unclear" else "warn")
            _step(trace, "Urgency", urgency,
                  f"Body says {_quote(why_urgent)}." if why_urgent else f"No urgency words; default for {rtype}.")
        else:
            _step(trace, "Claude proposal", f"{rtype} / {urgency}", reason)

        # Guards always win over rules and model.
        if "auto_reply" in flags or "no_action_needed" in flags:
            rtype, urgency = "not_a_request", "low"
            _step(trace, "Override", "not_a_request", "Auto-reply / newsletter / thanks-only detected.", "warn")
        if any(f.startswith(BLOCK_FLAGS) for f in flags):
            rtype, urgency, company, source = "suspicious", "high", "", "withheld"
            _step(trace, "Override", "suspicious", "A safety check failed: nothing in this email is trusted, company withheld.", "bad")

        rows[e.id] = Row(e.id, e.sender_name, e.sender_email, company, source, rtype, urgency,
                         flags=flags, reason=reason, trace=trace)

    links = thread_links(emails, {i: r.company for i, r in rows.items()})
    for r in rows.values():
        if r.request_type == "suspicious":
            r.action, why, st = "quarantine_notify_security", "Never auto-processed; security is notified.", "bad"
        elif r.request_type == "not_a_request":
            r.action, why, st = "ignore", "Nothing to do.", "ok"
        elif r.id in links:
            r.action, why, st = f"append_to_ticket:{links[r.id]}", f"Same thread / Message-ID as {links[r.id]}: no duplicate ticket.", "ok"
        elif r.request_type == "unclear" or any(f.startswith(REVIEW_FLAGS) for f in r.flags):
            r.action, why, st = "hold_for_human_review", "Sender or content cannot be trusted automatically.", "warn"
        else:
            r.action, why, st = "create_ticket", "Verified client, clear request.", "ok"
        _step(r.trace, "Decision", r.action, why, st)
    return [rows[e.id] for e in emails]
