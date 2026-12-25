"""One email = at most one ticket, across separate requests."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

import api
from triage.store import TicketStore

client = TestClient(api.app)
EMAILS = Path(__file__).resolve().parents[1] / "data" / "emails"
NO_ID = (EMAILS / "01.eml").read_text(encoding="utf-8")  # a clear client request, no Message-ID
WITH_ID = "Message-ID: <abc-1@alnoor-trading.example>\n" + NO_ID


def post(eml: str) -> dict:
    r = client.post("/triage", json={"eml": eml})
    assert r.status_code == 200
    return r.json()


def test_same_request_twice_creates_one_ticket(store):
    first, second = post(WITH_ID), post(WITH_ID)
    assert first["action"] == "create_ticket"
    assert second["action"] == f"append_to_ticket:{first['ticket_id']}"
    assert second["ticket_id"] == first["ticket_id"]
    assert second["trace"][-1]["verdict"] == second["action"]
    assert store.count() == 1


def test_same_message_id_with_other_headers_is_the_same_email(store):
    post(WITH_ID)
    post("Received: from second-mailbox.example\n" + WITH_ID)
    assert store.count() == 1


def test_different_message_ids_create_two_tickets(store):
    post(WITH_ID)
    assert post(WITH_ID.replace("abc-1", "abc-2"))["action"] == "create_ticket"
    assert store.count() == 2


def test_ticket_survives_a_restart(store, monkeypatch):
    first = post(WITH_ID)
    monkeypatch.setattr(api, "store", TicketStore(store.path))
    assert post(WITH_ID)["ticket_id"] == first["ticket_id"]


def test_simultaneous_retries_create_one_ticket(store):
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(post, [WITH_ID] * 24))
    assert [r["action"] for r in rows].count("create_ticket") == 1
    assert len({r["ticket_id"] for r in rows}) == 1
    assert store.count() == 1


def test_without_message_id_the_same_email_twice_creates_one_ticket(store):
    first = post(NO_ID)
    second = post("Received: from second-mailbox.example\n" + NO_ID.replace("\n", "\r\n"))
    assert second["action"] == f"append_to_ticket:{first['ticket_id']}"
    assert store.count() == 1


def test_empty_message_id_counts_as_missing(store):
    post("Message-ID: <>\n" + NO_ID)
    post("Message-ID: <>\n" + NO_ID.replace("invoices", "payslips"))
    assert store.count() == 2


def test_without_message_id_same_text_on_another_day_is_a_new_ticket(store):
    post(NO_ID)
    post(NO_ID.replace("01 Dec 2026", "08 Dec 2026"))
    assert store.count() == 2


def test_quarantined_email_never_gets_or_joins_a_ticket(store):
    attack = "Message-ID: <abc-1@alnoor-trading.example>\n" + (EMAILS / "06.eml").read_text(encoding="utf-8")
    r = post(attack)
    assert r["action"] == "quarantine_notify_security" and r["ticket_id"] is None
    assert post(WITH_ID)["action"] == "create_ticket"  # the attack did not reserve the id
    assert post(attack)["ticket_id"] is None


def test_retry_that_is_now_held_for_review_still_finds_its_ticket(store):
    # Claude can answer differently on a retry; the ticket already exists either way.
    first = post(WITH_ID)
    held = post("Authentication-Results: mx.missan.example; dmarc=none\n" + WITH_ID)
    assert held["action"] == f"append_to_ticket:{first['ticket_id']}"


def test_batch_and_single_requests_share_the_store(store):
    first = post(WITH_ID)
    resend = (EMAILS / "12.eml").read_text(encoding="utf-8")
    rows = client.post("/triage/batch", json={"emails": [{"eml": WITH_ID}, {"eml": resend}]}).json()
    assert rows[0]["action"] == f"append_to_ticket:{first['ticket_id']}"
    assert rows[1]["action"] == "append_to_ticket:000"  # position in the batch, as before
    assert rows[1]["ticket_id"] == first["ticket_id"]
    assert store.count() == 1
