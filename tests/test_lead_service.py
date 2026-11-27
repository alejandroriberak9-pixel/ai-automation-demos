import asyncio
import sqlite3
import pytest
from lead_qualifier.database import LeadDatabase
from lead_qualifier.scoring import mock_score
from lead_qualifier.service import CRMWriteFailed, LeadService


async def no_wait(_seconds: float):
    return None


@pytest.fixture
def db(tmp_path):
    result = LeadDatabase(tmp_path / "crm.sqlite3")
    result.initialize()
    return result


@pytest.fixture
def service(db):
    return LeadService(db, scorer=mock_score, retry_delay=no_wait)


def run(coro):
    return asyncio.run(coro)


SAMPLE = {"name": "Jordan Miller", "email": "JORDAN@example.com", "phone": "+1 (555) 010-2040",
          "message": "We have budget and want to book an automation demo this week.", "source": "website"}


def test_new_lead_is_normalized_scored_and_saved_once(service, db):
    result = run(service.process(SAMPLE))
    assert result["status"] == "created"
    assert result["lead"]["email"] == "jordan@example.com"
    assert result["lead"]["phone"] == "+15550102040"
    assert result["lead"]["classification"] == "hot"
    assert result["qualification"]["mode"] == "mock"
    assert db.count("leads") == 1


def test_duplicate_email_updates_existing_row(service, db):
    run(service.process(SAMPLE))
    result = run(service.process({**SAMPLE, "name": "Jordan M.", "message": "Please send a quote."}))
    assert result["status"] == "updated"
    assert result["lead"]["name"] == "Jordan M."
    assert result["lead"]["message"] == "Please send a quote."
    assert db.count("leads") == 1


def test_duplicate_phone_updates_existing_row_even_with_new_email(service, db):
    run(service.process(SAMPLE))
    result = run(service.process({**SAMPLE, "email": "j.miller@example.com", "phone": "1 555 010 2040"}))
    assert result["status"] == "updated"
    assert result["lead"]["email"] == "j.miller@example.com"
    assert db.count("leads") == 1


def test_incomplete_or_invalid_lead_goes_to_review_queue(service, db):
    result = run(service.process({"name": "No contact", "email": "not-an-email", "message": ""}))
    assert result["status"] == "review"
    assert any("valid email" in issue for issue in result["review"]["issues"])
    assert db.count("review_queue") == 1
    assert db.count("leads") == 0


def test_crm_write_retries_then_succeeds_without_duplicate_rows(service, db, monkeypatch):
    original, calls = db.upsert, 0
    def fail_twice(lead, qualification):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise sqlite3.OperationalError("forced temporary CRM failure")
        return original(lead, qualification)
    monkeypatch.setattr(db, "upsert", fail_twice)
    result = run(service.process(SAMPLE))
    assert calls == 3
    assert result["status"] == "created"
    assert db.count("leads") == 1
    assert db.count("review_queue") == 0


def test_permanent_crm_failure_alerts_and_leaves_no_partial_row(service, db, monkeypatch):
    calls = 0
    def always_fail(_lead, _qualification):
        nonlocal calls
        calls += 1
        raise sqlite3.OperationalError("forced permanent CRM failure")
    monkeypatch.setattr(db, "upsert", always_fail)
    with pytest.raises(CRMWriteFailed) as failure:
        run(service.process(SAMPLE))
    assert calls == 4
    assert failure.value.attempts == 4
    assert db.count("leads") == 0
    with db.session() as con:
        alert = con.execute("SELECT payload,error FROM error_alerts").fetchone()
    assert "JORDAN@example.com" in alert["payload"]
    assert "forced permanent CRM failure" in alert["error"]


def test_conflicting_email_and_phone_are_held_for_review(service, db):
    run(service.process(SAMPLE))
    run(service.process({**SAMPLE, "email": "other@example.com", "phone": "+1 555 010 9999"}))
    result = run(service.process({**SAMPLE, "email": "jordan@example.com", "phone": "+1 555 010 9999"}))
    assert result["status"] == "review"
    assert "different CRM records" in result["review"]["issues"][0]
    assert db.count("leads") == 2
    assert db.count("review_queue") == 1
