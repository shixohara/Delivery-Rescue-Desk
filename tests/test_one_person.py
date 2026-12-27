"""Several people work the desk. Only one of them handles a chat at a time."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import clock, service
from app.db import session
from app.ledger.models import Conversation, Message, StaffSession, TimelineEvent
from app.main import app
from app.web import auth, queries, sessions


def person(name):
    """One colleague with their own browser."""
    http = TestClient(app, follow_redirects=False)
    http.post("/login", data={"name": name, "password": "test-password"})
    http.headers["X-CSRF-Token"] = sessions.read(http.cookies[auth.COOKIE]).csrf
    return http


@pytest.fixture
def desk(tms):
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    cid, _ = service.start_conversation(service.save_shipment(tenant, tms.events[0]))
    service.handle_customer_message(cid, "I want to talk to a person")
    return cid, person("Priya"), person("Arun")


def holder(cid):
    with session() as s:
        return s.get(Conversation, cid).taken_over_by


def test_a_second_person_cannot_take_over(desk):
    cid, priya, arun = desk
    priya.post(f"/console/c/{cid}/take-over")
    answer = arun.post(f"/console/c/{cid}/take-over").text
    assert "Priya is already resolving this chat." in answer
    assert holder(cid) == "Priya"


@pytest.mark.parametrize(
    ("path", "form"),
    [
        ("messages", {"text": "Hello"}),
        ("resolve", {"reason": "phone"}),
        ("book", {"action": "prepaid", "agreed": "yes"}),
        ("hand-back", {}),
    ],
)
def test_nobody_else_can_act_in_the_chat(desk, tms, path, form):
    cid, priya, arun = desk
    priya.post(f"/console/c/{cid}/take-over")
    answer = arun.post(f"/console/c/{cid}/{path}", data=form).text
    assert "Priya is resolving this chat, so nothing was done." in answer
    with session() as s:
        c = s.get(Conversation, cid)
        assert (c.taken_over_by, c.status) == ("Priya", "desk")
        assert not s.query(Message).filter_by(sender="staff").count()
    assert not tms.applied


def test_everyone_sees_who_has_it(desk):
    cid, priya, arun = desk
    page = arun.get(f"/console/c/{cid}").text
    assert "Take over" in page
    priya.post(f"/console/c/{cid}/take-over")
    page = arun.get(f"/console/c/{cid}").text
    assert "Being resolved by Priya" in page
    assert 'id="staff-text"' not in page and "/take-over" not in page
    assert 'id="note"' in page  # a colleague can still leave a note
    assert "Being resolved by Priya" in arun.get("/console").text
    mine = priya.get(f"/console/c/{cid}").text
    assert 'id="staff-text"' in mine and "nobody else can take over" in mine
    priya.post(f"/console/c/{cid}/resolve", data={"reason": "phone"})
    assert "Resolved by Priya" in arun.get("/console").text


def test_the_count_splits_waiting_and_being_resolved(desk):
    cid, priya, _ = desk
    priya.post(f"/console/c/{cid}/take-over")
    with session() as s:
        assert (queries.desk_queue(s, False)[1], queries.held_total(s, False)) == (1, 1)
    assert "1 being resolved" in priya.get("/console").text


@pytest.mark.parametrize("how", ["logged out", "idle"])
def test_a_chat_is_not_stuck_when_its_person_leaves(desk, how):
    cid, priya, arun = desk
    priya.post(f"/console/c/{cid}/take-over")
    page = arun.get(f"/console/c/{cid}").text
    live = page.split('id="poll" hx-get="')[1].split('"')[0].replace("&amp;", "&")
    assert arun.get(live).status_code == 204
    if how == "logged out":
        priya.post("/logout")
    else:
        with session() as s:
            row = s.query(StaffSession).filter_by(name="Priya").one()
            row.last_seen_at = clock.now() - timedelta(hours=1)
    assert "Take over from Priya" in arun.get(live).text  # the open page finds out by itself
    arun.post(f"/console/c/{cid}/take-over")
    assert holder(cid) == "Arun"
    with session() as s:
        last = s.query(TimelineEvent).filter_by(type="taken_over").all()[-1]
        assert last.detail == {"staff": "Arun", "taken_from": "Priya"}


def test_a_free_chat_can_be_taken_again(desk):
    cid, priya, arun = desk
    priya.post(f"/console/c/{cid}/take-over")
    priya.post(f"/console/c/{cid}/hand-back")
    arun.post(f"/console/c/{cid}/take-over")
    assert holder(cid) == "Arun"


def test_capitals_do_not_make_a_new_person(desk):
    cid, priya, _ = desk
    priya.post(f"/console/c/{cid}/take-over")
    assert 'id="staff-text"' in person("priya ").get(f"/console/c/{cid}").text
