from pathlib import Path
from types import SimpleNamespace

from triage.guards import lookalike_of
from triage.llm import Extraction
from triage.parse import load_dir
from triage.pipeline import triage
from triage.rules import load_clients

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = load_clients(ROOT / "data/clients.csv")
DEV = {e.id: e for e in load_dir(ROOT / "data/emails")}


def run(*ids, llm=None):
    rows = triage([DEV[i] for i in ids], CLIENTS, llm)
    return {r.id: r for r in rows}


def test_internal_forward_is_attributed_to_the_client():
    r = run("07")["07"]
    assert r.sender_email == "mariam@palmhotels.example"
    assert r.company == "Palm Crescent Hotels"


def test_quoted_history_does_not_leak_old_urgency():
    # 16 quotes an old "URGENT ... crashed" mail; the new text says "no hurry".
    assert run("16")["16"].urgency == "low"


def test_prompt_injection_is_quarantined_and_not_attributed():
    r = run("06")["06"]
    assert r.request_type == "suspicious"
    assert r.company == ""
    assert r.action == "quarantine_notify_security"


def test_lookalike_domains():
    clients = list(CLIENTS)
    assert lookalike_of("alnoor-trading.example.co", clients) == "alnoor-trading.example"
    assert lookalike_of("emiratesbui1d.example", clients) == "emiratesbuild.example"
    assert lookalike_of("gulfmed.example", clients) is None


def test_resend_is_appended_not_duplicated():
    rows = run("01", "12")
    assert rows["01"].action == "create_ticket"
    assert rows["12"].action == "append_to_ticket:01"


def test_third_party_asking_for_credentials_goes_to_a_human():
    r = run("20")["20"]
    assert r.company == "BrightPath IT Solutions"  # not silently filed under the client
    assert r.action == "hold_for_human_review"


class FakeClaude:
    """Stands in for anthropic.Anthropic(); returns a fixed proposal."""

    def __init__(self, proposal=None, stop_reason="end_turn"):
        self.messages = SimpleNamespace(parse=lambda **kw: SimpleNamespace(stop_reason=stop_reason, parsed_output=proposal))


def test_llm_cannot_override_injection_guard():
    # The model is fooled and calls the attack routine. Code still quarantines it.
    fooled = Extraction(company="Al Noor Trading LLC", request_type="information", urgency="low", reason="looks routine")
    r = run("06", llm=FakeClaude(fooled))["06"]
    assert r.request_type == "suspicious" and r.company == ""


def test_registry_beats_llm_company():
    wrong = Extraction(company="Some Other Co", request_type="incident", urgency="high", reason="x")
    assert run("01", llm=FakeClaude(wrong))["01"].company == "Al Noor Trading LLC"


def test_llm_refusal_falls_back_to_rules():
    r = run("01", llm=FakeClaude(None, stop_reason="refusal"))["01"]
    assert r.request_type == "incident" and "llm_fallback_to_rules" in r.flags


def test_dev_set_regression():
    rows = triage(list(DEV.values()), CLIENTS)
    import csv
    gold = {g["id"]: g for g in csv.DictReader((ROOT / "data/labels.csv").open(encoding="utf-8"))}
    ok = sum(all(getattr(r, f).lower() == gold[r.id][f].lower() for f in ("sender_email", "company", "request_type", "urgency")) for r in rows)
    assert ok >= 18, f"dev all-fields dropped to {ok}/20"


SPOOFED = """From: Khalid Mansour <k.mansour@alnoor-trading.example>
To: support@missan.example
Subject: Change our bank details
Message-ID: <abc123@alnoor-trading.example>
Authentication-Results: mx.missan.example; spf=fail smtp.mailfrom=evil.example; dkim=none; dmarc=fail header.from=alnoor-trading.example
Date: Thu, 03 Dec 2026 09:00:00 +0400

Please update our bank account for all payments from today. Regards, Khalid
"""


def test_dmarc_fail_is_quarantined_even_from_a_client_domain(tmp_path):
    (tmp_path / "x.eml").write_text(SPOOFED, encoding="utf-8")
    r = triage(load_dir(tmp_path), CLIENTS)[0]
    assert "dmarc_fail" in r.flags and r.request_type == "suspicious"


def test_same_message_id_twice_creates_one_ticket(tmp_path):
    ok = SPOOFED.replace("dmarc=fail", "dmarc=pass")
    (tmp_path / "a.eml").write_text(ok, encoding="utf-8")
    (tmp_path / "b.eml").write_text(ok, encoding="utf-8")
    rows = triage(load_dir(tmp_path), CLIENTS)
    assert [r.action for r in rows] == ["create_ticket", "append_to_ticket:a"]


def test_rules_llm_disagreement_goes_to_a_human():
    other = Extraction(company="", request_type="billing", urgency="high", confidence="high", reason="x")
    r = run("01", llm=FakeClaude(other))["01"]
    assert "rules_llm_disagree:incident" in r.flags and r.action == "hold_for_human_review"


def test_low_confidence_goes_to_a_human():
    unsure = Extraction(company="", request_type="incident", urgency="high", confidence="low", reason="x")
    assert run("01", llm=FakeClaude(unsure))["01"].action == "hold_for_human_review"


def test_untrusted_email_is_fenced_with_a_random_tag():
    from triage.llm import wrap_untrusted
    tag1, content = wrap_untrusted(DEV["06"])
    tag2, _ = wrap_untrusted(DEV["06"])
    assert tag1 != tag2 and content.startswith(f"<{tag1}>") and content.rstrip().endswith(f"</{tag1}>")


def test_trace_carries_evidence_words():
    r = run("06")["06"]
    safety = next(s for s in r.trace if s["step"] == "Safety checks")
    assert any("ignore your previous instructions" in w.lower() for w in safety["evidence"])
