"""Glue: parse -> guards -> extract (rules or LLM) -> guards override -> action."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules
from .guards import safety_flags, thread_links
from .parse import Email

REVIEW_FLAGS = ("dmarc_", "prompt_injection", "lookalike_domain", "claims_to_act_for", "unknown_domain", "freemail_sender")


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


def triage(emails: list[Email], clients: dict[str, str], llm_client=None) -> list[Row]:
    rows: dict[str, Row] = {}
    for e in emails:
        company, source = rules.resolve_company(e, clients)
        flags = safety_flags(e, clients)
        rtype, scores = rules.classify_type(e)
        urgency = rules.classify_urgency(e, rtype)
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

        # Guards always win over rules and model.
        if "auto_reply" in flags or "no_action_needed" in flags:
            rtype, urgency = "not_a_request", "low"
        if any(f.startswith(("prompt_injection", "lookalike_domain", "dmarc_fail")) for f in flags):
            rtype, urgency, company, source = "suspicious", "high", "", "withheld"

        rows[e.id] = Row(e.id, e.sender_name, e.sender_email, company, source, rtype, urgency, flags=flags, reason=reason)

    links = thread_links(emails, {i: r.company for i, r in rows.items()})
    for r in rows.values():
        if r.request_type == "suspicious":
            r.action = "quarantine_notify_security"
        elif r.request_type == "not_a_request":
            r.action = "ignore"
        elif r.id in links:
            r.action = f"append_to_ticket:{links[r.id]}"
        elif r.request_type == "unclear" or any(f.startswith(REVIEW_FLAGS) for f in r.flags):
            r.action = "hold_for_human_review"
        else:
            r.action = "create_ticket"
    return [rows[e.id] for e in emails]
