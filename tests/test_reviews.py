"""Bugs found by the December reviews. Each test failed before its fix."""

import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import clock, service
from app.db import session
from app.ledger import bookings
from app.ledger.models import Booking, Conversation, Message, OptOut, Tenant
from app.main import app
from app.tms.client import TmsClient
from app.worker import jobs

AWB = "DLVSAMPLE100002"  # CUSTOMER_NOT_REACHABLE


@pytest.fixture
def cid(tms):
    return service.start_for_awb(AWB, "grader")[0]


def look(cid):
    with session() as s:
        return s.get(Conversation, cid)


def said_by_agent(cid):
    with session() as s:
        rows = s.query(Message).filter_by(conversation_id=cid, sender="agent").order_by(Message.id)
        return [m.template for m in rows]


# ----- the judges' test link -----
def test_hook_only_opens_chats_it_started(cid, tms):
    http = TestClient(app)
    url = "/api/eval/conversations/{}/messages"
    assert http.post(url.format(cid), json={"text": "STOP"}).status_code == 404
    assert look(cid).status == "waiting"
    body = {"awb": AWB, "tms_api_key": "grader"}
    given = http.post("/api/eval/conversations", json=body).json()["conversation_id"]
    changed = given[:-1] + ("0" if given[-1] != "0" else "1")
    assert http.post(url.format(changed), json={"text": "hi"}).status_code == 404
    assert http.post(url.format(given), json={"text": "hi"}).status_code == 200


def test_made_up_key_leaves_nothing_behind(tms, monkeypatch):
    monkeypatch.setattr(tms, "_answer", lambda *a: (401, {"error": "bad key"}))
    body = {"awb": AWB, "tms_api_key": "made-up"}
    assert TestClient(app).post("/api/eval/conversations", json=body).status_code == 502
    with session() as s:
        assert s.query(Tenant).count() == 0


# ----- STOP -----
def test_stop_works_while_a_booking_is_slow(cid, monkeypatch):
    service.handle_customer_message(cid, "3 days later morning")
    real, stop = TmsClient.write, []

    def slow(self, awb, action, payload, key):
        if action == "reattempt":
            started = time.monotonic()
            stop.extend(service.handle_customer_message(cid, "STOP"))
            assert time.monotonic() - started < 5
        return real(self, awb, action, payload, key)

    monkeypatch.setattr(TmsClient, "write", slow)
    assert service.handle_customer_message(cid, "yes") == []  # silence after STOP
    assert len(stop) == 1
    assert look(cid).status == "opted_out"
    assert said_by_agent(cid)[-1] == "opted_out"


def test_chat_says_try_again_when_busy(cid, monkeypatch):
    def busy(*a):
        raise service.Busy

    monkeypatch.setattr(service, "handle_customer_message", busy)
    http = TestClient(app, raise_server_exceptions=False)
    r = http.post(f"/c/{look(cid).token}/messages", data={"text": "hello"})
    assert r.status_code == 409


def test_crash_during_stop_still_tells_the_tms(cid, tms, monkeypatch):
    def crash(*a, **k):
        raise RuntimeError("server stopped")

    with monkeypatch.context() as m:
        m.setattr(bookings, "save", crash)
        with pytest.raises(RuntimeError):
            service.handle_customer_message(cid, "STOP")
    with session() as s:  # never "opted out" here without a note to tell the TMS
        assert s.query(OptOut).count() == s.query(Booking).count()
    with monkeypatch.context() as m:
        m.setattr(bookings, "send", crash)
        with pytest.raises(RuntimeError):
            service.handle_customer_message(cid, "STOP")
    tms.events = []  # no new parcels to message in this round
    jobs.tick(20)
    assert [a for _, a, _ in tms.applied] == ["opt_out"]


def test_address_next_to_a_stop_is_masked(cid):
    service.handle_customer_message(
        cid, "B-17, Green Park, near SBI ATM, 400021. STOP messaging me"
    )
    with session() as s:
        text = s.query(Message).filter_by(conversation_id=cid, sender="customer").one().text_masked
    assert look(cid).status == "opted_out"
    assert "Green Park" not in text
    assert "400021" not in text


# ----- bookings -----
def test_late_yes_never_books_a_past_day(cid, tms, monkeypatch):
    service.handle_customer_message(cid, "tomorrow morning")
    later = clock.now() + timedelta(days=4)
    monkeypatch.setattr(clock, "now", lambda: later)
    reply = service.handle_customer_message(cid, "yes")
    assert tms.applied == []
    assert "already passed" in reply[0]
    service.handle_customer_message(cid, "yes")
    assert len(tms.applied) == 1
    assert tms.applied[0][2]["date"] >= clock.now_ist().date().isoformat()


def test_landed_500_then_a_refusal_is_not_called_failed(cid, tms, monkeypatch):
    """The TMS took the booking but answered 500, then refused our second try."""
    service.handle_customer_message(cid, "3 days later morning")
    real, answers = tms._answer, iter([500, 422])

    def answer(method, path, params, headers, body):
        result = real(method, path, params, headers, body) if method == "GET" else None
        if method == "POST" and (status := next(answers, None)):
            if status == 500:
                real(method, path, params, headers, body)
            return status, {"error": "x"}
        return result or real(method, path, params, headers, body)

    monkeypatch.setattr(tms, "_answer", answer)
    service.handle_customer_message(cid, "yes")
    assert look(cid).status == "booked"
    assert len(tms.applied) == 1


def test_refusal_we_could_not_check_stays_open(cid, tms, monkeypatch):
    service.handle_customer_message(cid, "3 days later morning")
    answers = iter([500, 422])

    def answer(method, path, params, headers, body):
        return (503 if method == "GET" else next(answers, 422)), {"error": "x"}

    monkeypatch.setattr(tms, "_answer", answer)
    service.handle_customer_message(cid, "yes")
    with session() as s:
        assert s.query(Booking).one().status == "unclear"


def test_two_keys_with_the_same_ndr_id_both_book(tms):
    ids = []
    for key in ("grader-one", "grader-two"):
        cid = service.start_for_awb(AWB, key)[0]
        service.handle_customer_message(cid, "3 days later morning")
        service.handle_customer_message(cid, "yes")
        ids.append(cid)
    with session() as s:
        assert {b.conversation_id for b in s.query(Booking)} == set(ids)
        assert len({b.idempotency_key for b in s.query(Booking)}) == 2


# ----- the timer -----
def test_one_bad_event_does_not_stop_the_others(tms):
    good = tms.events[1]
    tms.events = [{**tms.events[0], "customer": ["not", "a", "customer"]}, good]
    tms.by_awb = {e["awb"]: e for e in tms.events}
    assert jobs.poll_feed(time.monotonic() + 30) == 1


def test_one_bad_booking_does_not_stop_the_round(cid, tms, monkeypatch):
    def broken(*a):
        raise RuntimeError("boom")

    service.handle_customer_message(cid, "3 days later morning")
    tms.error_rate = 1
    service.handle_customer_message(cid, "yes")
    tms.error_rate = 0
    monkeypatch.setattr(bookings, "send", broken)
    tms.events = [e for e in tms.events if e["awb"] != AWB][:1]
    assert jobs.tick(60)["new_shipments"] == 1


def test_customer_is_told_after_a_crash(cid, tms, monkeypatch):
    service.handle_customer_message(cid, "3 days later morning")

    def crash(*a):
        raise RuntimeError("server stopped")

    with monkeypatch.context() as m:
        m.setattr(service, "finish_booking", crash)
        with pytest.raises(RuntimeError):
            service.handle_customer_message(cid, "yes")
    with session() as s:  # a real crash never releases the lock
        s.get(Conversation, cid).busy_until = clock.now() - timedelta(seconds=1)
    tms.events = []  # no new parcels to message in this round
    jobs.tick(20)
    assert look(cid).status == "booked"
    assert said_by_agent(cid)[-1] == "booked_reattempt"
