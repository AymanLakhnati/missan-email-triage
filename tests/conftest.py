import pytest

import api
from triage.store import TicketStore


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch) -> TicketStore:
    """Every test gets its own empty ticket database."""
    s = TicketStore(tmp_path / "tickets.db")
    monkeypatch.setattr(api, "store", s)
    return s
