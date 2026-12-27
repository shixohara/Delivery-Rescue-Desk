"""The one voice call: the chat page rings a customer who stayed silent after the reminder."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import service
from app.db import session
from app.ledger.models import Conversation, Message, TimelineEvent
from app.main import app


@pytest.fixture
def chat(tms):
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    cid, _ = service.start_conversation(service.save_shipment(tenant, tms.events[0]))
    with session() as s:
        return cid, s.get(Conversation, cid).token


def an_hour_passes(cid):
    with session() as s:
        c = s.get(Conversation, cid)
        c.started_at -= timedelta(hours=1)
        for name in ("last_customer_at", "reminded_at"):
            if getattr(c, name):
                setattr(c, name, getattr(c, name) - timedelta(hours=1))
    service.remind_or_hand_over(cid)


def post(token, event):
    return TestClient(app).post(f"/c/{token}/call", data={"event": event}).status_code


def page_rings(token):
    return "data-ring" in TestClient(app).get(f"/c/{token}").text


def calls():
    with session() as s:
        rows = s.query(TimelineEvent).order_by(TimelineEvent.id)
        return [e.type for e in rows if e.type.startswith("call_")]


def test_rings_once_and_only_after_the_reminder(chat):
    cid, token = chat
    assert not page_rings(token) and post(token, "ringing") == 409
    an_hour_passes(cid)
    assert page_rings(token)
    assert post(token, "ringing") == 204
    assert not page_rings(token) and post(token, "ringing") == 409  # a second tab stays quiet
    assert post(token, "missed") == 204
    assert post(token, "answered") == 204  # too late: the first result stays
    assert calls() == ["call_ringing", "call_missed"]


def test_an_open_page_hears_about_the_call(chat):
    cid, token = chat
    http = TestClient(app)
    version = http.get(f"/c/{token}").text.split('name="v" value="')[1].split('"')[0]
    an_hour_passes(cid)
    url = f"/c/{token}/updates"
    assert "data-ring" in http.get(url, params={"after": 99, "v": version}).text


def test_a_missed_call_sends_nothing_and_still_goes_to_the_desk(chat):
    cid, token = chat
    an_hour_passes(cid)
    post(token, "ringing")
    post(token, "missed")
    an_hour_passes(cid)
    with session() as s:
        c = s.get(Conversation, cid)
        assert (c.status, c.outcome) == ("desk", "no_reply")
        assert s.query(Message).filter_by(conversation_id=cid).count() == 2
    assert not page_rings(token)


@pytest.mark.parametrize("text", ["STOP", "tomorrow evening"])
def test_never_rings_after_stop_or_a_reply(chat, text):
    cid, token = chat
    an_hour_passes(cid)
    service.handle_customer_message(cid, text)
    assert not page_rings(token) and post(token, "ringing") == 409
    assert calls() == []


def test_never_rings_when_staff_have_the_chat(chat):
    cid, token = chat
    an_hour_passes(cid)
    service.take_over(cid, "Priya")
    assert not page_rings(token) and post(token, "ringing") == 409


def test_an_answered_call_can_book(chat, tms):
    cid, token = chat
    an_hour_passes(cid)
    post(token, "ringing")
    post(token, "answered")
    # What the browser hears is sent as a normal chat message.
    http = TestClient(app)
    for heard in ("tomorrow evening", "yes"):
        http.post(f"/c/{token}/messages", data={"text": heard}, headers={"HX-Request": "true"})
    with session() as s:
        assert s.get(Conversation, cid).status == "booked"
    assert calls() == ["call_ringing", "call_answered"]


def test_bad_requests(chat):
    assert post(chat[1], "hello") == 422
    assert post("wrong", "ringing") == 404


def test_the_desk_can_ask_for_a_call_without_a_reminder(chat):
    cid, token = chat
    service.request_call(cid, "Priya")
    service.request_call(cid, "Priya")  # a double click asks once
    assert page_rings(token)
    assert post(token, "ringing") == 204
    assert not page_rings(token)
    post(token, "answered")
    assert calls() == ["call_requested", "call_ringing", "call_answered"]
    service.request_call(cid, "Priya")  # a new click may ring again
    assert page_rings(token)


def test_the_desk_cannot_call_after_stop(chat):
    cid, token = chat
    service.handle_customer_message(cid, "STOP")
    with pytest.raises(service.Blocked):
        service.request_call(cid, "Priya")
    assert not page_rings(token)


def test_the_desk_cannot_call_while_a_person_has_the_chat(chat):
    cid, token = chat
    service.take_over(cid, "Priya")
    with pytest.raises(service.Blocked):
        service.request_call(cid, "Priya")
    assert not page_rings(token)
