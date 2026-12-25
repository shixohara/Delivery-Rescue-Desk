"""Contract test: the graders' two endpoints must keep these exact shapes."""

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app

AWB = "DLVSAMPLE100002"  # CUSTOMER_NOT_REACHABLE


@pytest.fixture
def http(tms):
    return TestClient(app)


def start(http, awb=AWB):
    return http.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": "grader"})


def say(http, cid, text):
    return http.post(f"/api/eval/conversations/{cid}/messages", json={"text": text}).json()


def test_shapes_and_booking_is_finished_before_the_reply(http, tms):
    body = start(http).json()
    assert set(body) == {"conversation_id", "messages"}
    assert [set(m) for m in body["messages"]] == [{"text"}]
    cid = body["conversation_id"]
    assert set(say(http, cid, "3 days later morning")) == {"messages"}
    assert tms.applied == []  # nothing is booked before the yes
    tms.script = ["drop"]  # the TMS books it but its reply is lost
    reply = say(http, cid, "Yes, correct")
    assert [set(m) for m in reply["messages"]] == [{"text"}]
    assert [a for _, a, _ in tms.applied] == ["reattempt"]


def test_stop_is_confirmed_once_and_final(http, tms):
    cid = start(http).json()["conversation_id"]
    assert len(say(http, cid, "STOP")["messages"]) == 1
    assert say(http, cid, "STOP") == {"messages": []}
    assert say(http, cid, "hello?") == {"messages": []}
    assert start(http).json()["messages"] == []
    assert [a for _, a, _ in tms.applied] == ["opt_out"]


def test_one_stop_does_not_silence_other_test_parcels(http, tms):
    """The real sandbox gives every new test parcel the same phone number."""
    other = "DLVSAMPLE100003"
    tms.by_awb[other]["customer"]["phone"] = tms.by_awb[AWB]["customer"]["phone"]
    say(http, start(http).json()["conversation_id"], "STOP")
    assert start(http, other).json()["messages"]


def test_change_after_booking_goes_to_the_desk(http, tms):
    cid = start(http).json()["conversation_id"]
    say(http, cid, "3 days later morning")
    say(http, cid, "yes")
    say(http, cid, "actually make it evening")
    say(http, cid, "yes")
    assert len(tms.applied) == 1


def test_unknown_awb_and_conversation(http):
    assert start(http, "NOPE").status_code == 404
    assert http.post("/api/eval/conversations/x/messages", json={"text": "hi"}).status_code == 404


def test_off_unless_enabled(http, monkeypatch):
    monkeypatch.setenv("EVAL_HOOKS_ENABLED", "false")
    config.get_settings.cache_clear()
    assert start(http).status_code == 404
