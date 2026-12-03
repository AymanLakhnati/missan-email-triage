from pathlib import Path

from fastapi.testclient import TestClient

from api import app

client = TestClient(app)
EMAILS = Path(__file__).resolve().parents[1] / "data" / "emails"


def eml(name: str) -> str:
    return (EMAILS / name).read_text(encoding="utf-8")


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_triage_returns_fields_and_trace():
    r = client.post("/triage", json={"eml": eml("01.eml")}).json()
    assert r["company"] == "Al Noor Trading LLC" and r["urgency"] == "high"
    assert [s["step"] for s in r["trace"]][-1] == "Decision"


def test_batch_links_resend_to_first_ticket():
    rows = client.post("/triage/batch", json={"emails": [{"eml": eml("01.eml")}, {"eml": eml("12.eml")}]}).json()
    assert rows[1]["action"] == "append_to_ticket:000"


def test_rejects_garbage_and_oversize():
    assert client.post("/triage", json={"eml": "hello"}).status_code == 422
    big = "From: a@b.example\n\n" + "x" * 300_000
    assert client.post("/triage", json={"eml": big}).status_code == 413
