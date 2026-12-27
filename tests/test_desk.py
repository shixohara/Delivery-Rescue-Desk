"""Desk tools: resolving by hand, notes, saved replies, waiting time, numbers and export."""

import csv
import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import clock, db, service
from app.ledger import bookings
from app.ledger.models import Booking, Conversation, Message, Shipment, TimelineEvent
from app.main import app
from app.safety.promise_guard import breaks_promise_rule
from app.web import auth, console, queries, sessions
from app.web.queries import Filters
from app.web.saved_replies import SAVED_REPLIES
from app.worker import jobs


@pytest.fixture
def web(tms):
    client = TestClient(app, follow_redirects=False)
    client.post("/login", data={"name": "Priya", "password": "test-password"})
    client.headers["X-CSRF-Token"] = sessions.read(client.cookies[auth.COOKIE]).csrf
    return client


def chat(tms, n=0) -> str:
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    return service.start_conversation(service.save_shipment(tenant, tms.events[n]))[0]


def get(cid) -> Conversation:
    with db.session() as s:
        return s.get(Conversation, cid)


def events(cid, type_) -> list[TimelineEvent]:
    awb = get(cid).shipment.awb
    with db.session() as s:
        return s.query(TimelineEvent).filter_by(awb=awb, type=type_).all()


def said(cid) -> int:
    with db.session() as s:
        return s.query(Message).filter_by(conversation_id=cid).count()


def resolved(tms, reason="phone") -> str:
    cid = chat(tms)
    service.take_over(cid, "Priya")
    service.resolve(cid, reason, "Priya")
    return cid


# --- Mark as resolved ---------------------------------------------------------


def test_resolving_closes_quietly(tms):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    before, calls = said(cid), len(tms.applied)
    service.resolve(cid, "phone", "Priya")
    c = get(cid)
    assert (c.status, c.taken_over_by, c.desk_closed_by) == ("closed", None, "Priya")
    assert (said(cid), len(tms.applied)) == (before, calls)
    with db.session() as s:
        m = queries.metrics(s, Filters())
        assert (m.rescued, m.resolved, m.desk_closed, m.desk_takeovers) == (0, 0, 1, 1)
        assert queries.desk_queue(s, False)[1] == 0


@pytest.mark.parametrize("words", ["tomorrow evening", "yes", "send it back"])
def test_the_agent_never_books_after_the_desk_closed(tms, words):
    cid = resolved(tms, "tms")
    service.handle_customer_message(cid, words)
    service.handle_customer_message(cid, "yes")
    assert get(cid).status == "desk"
    assert "after the desk closed" in get(cid).desk_reason
    assert not tms.applied
    service.take_over(cid, "Asha")
    with pytest.raises(service.Blocked):
        service.hand_back(cid, "Asha")


def test_thanks_after_closing_stays_closed(tms):
    cid = resolved(tms)
    before = said(cid)
    assert service.handle_customer_message(cid, "thank you") == []
    assert (get(cid).status, said(cid)) == ("closed", before + 1)


def test_stop_after_closing_still_opts_out(tms):
    cid = resolved(tms)
    service.handle_customer_message(cid, "STOP")
    assert get(cid).status == "opted_out"


def test_taking_over_a_closed_chat_opens_it_again(tms):
    cid = resolved(tms)
    service.take_over(cid, "Asha")
    assert get(cid).status == "desk"
    service.resolve(cid, "duplicate", "Asha")
    assert get(cid).desk_closed_by == "Asha"


def test_resolving_is_refused_when_unsafe(tms):
    cid = chat(tms)
    with pytest.raises(service.Blocked, match="Take over"):
        service.resolve(cid, "phone", "Priya")
    service.take_over(cid, "Priya")
    with pytest.raises(service.Blocked, match="reason"):
        service.resolve(cid, "hack", "Priya")
    sh = get(cid).shipment
    bookings.save(
        tenant_id=sh.tenant_id,
        conversation_id=cid,
        ndr_id=sh.ndr_id,
        awb=sh.awb,
        action="rto",
        payload={},
    )
    for status in ("pending", "sent", "unclear"):
        with db.session() as s:
            s.query(Booking).one().status = status
        with pytest.raises(service.Blocked, match="still being confirmed"):
            service.resolve(cid, "phone", "Priya")
    assert get(cid).status != "closed"


def test_resolving_waits_for_the_agent(tms, monkeypatch):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    with db.session() as s:
        s.get(Conversation, cid).busy_until = clock.now() + timedelta(minutes=2)
    monkeypatch.setattr(service.time, "sleep", lambda s: None)
    ticks = iter(range(100))
    monkeypatch.setattr(service.time, "monotonic", lambda: next(ticks))
    with pytest.raises(service.Blocked, match="answering right now"):
        service.resolve(cid, "phone", "Priya")


# --- The queue ----------------------------------------------------------------


def test_a_taken_over_chat_stays_in_the_queue(tms):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    with db.session() as s:
        assert [c.id for c in queries.desk_queue(s, False)[0]] == [cid]
        assert queries.conversation_page(s, Filters(status="desk"))[1] == 1


def test_waiting_time_does_not_restart_when_the_customer_writes(tms):
    cid = chat(tms)
    service.handle_customer_message(cid, "I want to talk to a person")
    since = get(cid).desk_since
    assert since
    service.handle_customer_message(cid, "hello? anyone?")
    assert get(cid).desk_since == since
    service.take_over(cid, "Priya")
    service.hand_back(cid, "Priya")
    assert get(cid).desk_since is None


def test_long_waits_are_marked(web, tms):
    cid = chat(tms)
    service.handle_customer_message(cid, "I want to talk to a person")
    assert 'late">Waiting' not in web.get("/console").text
    with db.session() as s:
        s.get(Conversation, cid).desk_since = clock.now() - timedelta(hours=3)
    page = web.get("/console").text
    assert 'late">Waiting 3.0 h' in page


def test_a_silent_chat_cannot_be_handed_back(tms):
    cid = chat(tms)
    with db.session() as s:
        c = s.get(Conversation, cid)
        c.reminded_at = clock.now()
        service._no_reply(s, c)
    service.take_over(cid, "Priya")
    with pytest.raises(service.Blocked, match="not replied"):
        service.hand_back(cid, "Priya")
    service.handle_customer_message(cid, "hi, I am here")
    service.hand_back(cid, "Priya")
    assert get(cid).status == "active"


# --- Notes and saved replies --------------------------------------------------


def test_notes_are_masked_private_and_erased_later(web, tms):
    cid = chat(tms)
    answer = web.post(f"/console/c/{cid}/notes", data={"note": "Call 9876543210 at 5"})
    assert "at 5" in answer.text and "9876543210" not in answer.text
    assert 'id="composer"' not in answer.text  # a half-written message is left alone
    note = events(cid, "staff_note")[0]
    assert "9876543210" not in str(note.detail)
    token = get(cid).token
    assert "at 5" not in web.get(f"/c/{token}").text
    with db.session() as s:
        old = clock.now() - timedelta(days=400)
        s.get(Shipment, get(cid).shipment_id).created_at = old
        s.get(TimelineEvent, note.id).created_at = old
    jobs._erase_old_personal_data()
    assert events(cid, "staff_note")[0].detail == {"note": "[ERASED]"}


@pytest.mark.parametrize("note", ["", "   ", "x" * 301])
def test_bad_notes_are_refused(web, tms, note):
    cid = chat(tms)
    assert "1 to 300" in web.post(f"/console/c/{cid}/notes", data={"note": note}).text
    assert not events(cid, "staff_note")


def test_saved_replies_promise_nothing():
    assert set(SAVED_REPLIES) == {"en", "hinglish", "hi", "ta"}
    for text in (t for group in SAVED_REPLIES.values() for t in group):
        assert not breaks_promise_rule(text)
        assert "book" not in text.lower()


# --- Numbers and export -------------------------------------------------------


def test_numbers_follow_the_brand_and_the_days(tms):
    ids = [chat(tms, n) for n in range(4)]
    with db.session() as s:
        for n, cid in enumerate(ids):
            c = s.get(Conversation, cid)
            c.shipment.brand = "Plum" if n else "Wakefit"
        s.get(Conversation, ids[1]).started_at = clock.now() - timedelta(days=20)
    with db.session() as s:
        assert queries.metrics(s, Filters()).contacted == 4
        assert queries.metrics(s, Filters(brand="Plum")).contacted == 3
        assert queries.metrics(s, Filters(brand="Plum", days="7")).contacted == 2
        assert queries.metrics(s, Filters(status="desk", awb="zzz")).contacted == 4
        assert queries.conversation_page(s, Filters(days="1"))[1] == 3


def test_export_has_no_personal_data_and_runs_no_formulas(web, tms):
    cid = chat(tms)
    with db.session() as s:
        c = s.get(Conversation, cid)
        c.shipment.brand = '=HYPERLINK("x")'
        secret = [c.token, c.shipment.phone_masked, c.shipment.customer_name]
    answer = web.get("/console/export.csv?days=7")
    assert answer.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(answer.text.lstrip("\ufeff"))))
    assert len(rows) == 2 and len(rows[0]) == len(rows[1]) == 11
    assert rows[1][4].startswith("'=")
    assert not any(x and x in answer.text for x in secret)
    assert "'" not in console._cell("AWB1")


def test_desk_pages_need_a_login(tms):
    out = TestClient(app, follow_redirects=False)
    cid = chat(tms)
    assert out.get("/console/export.csv").status_code == 303
    for action in ("resolve", "notes"):
        assert out.post(f"/console/c/{cid}/{action}", data={"note": "x"}).status_code == 303


def test_the_whole_desk_flow_on_screen(web, tms):
    cid = chat(tms)
    page = web.post(f"/console/c/{cid}/take-over").text
    assert "Mark as resolved" in page and "data-fill" in page
    assert "Choose a reason first" in web.post(f"/console/c/{cid}/resolve").text
    done = web.post(f"/console/c/{cid}/resolve", data={"reason": "phone"}).text
    assert "Resolved by Priya" in done and "Sorted by phone" in done


# --- Booking for the customer ---------------------------------------------------


def _slot() -> dict:
    return {"day": console.bookable_days()[-1][0], "slot": "evening"}


def test_staff_book_a_slot_once_and_the_customer_is_told(tms, web):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    before = said(cid)
    form = {"action": "reattempt", "agreed": "yes", **_slot()}
    assert web.post(f"/console/c/{cid}/book", data=form).status_code == 200
    c = get(cid)
    assert (c.status, c.outcome, c.taken_over_by) == ("booked", "reattempt", None)
    assert (len(tms.applied), said(cid)) == (1, before + 1)
    assert events(cid, "desk_booked")[0].detail["staff"] == "Priya"
    service.take_over(cid, "Priya")
    with pytest.raises(service.Blocked):  # a second booking is refused
        service.book_for_customer(cid, "rto", "Priya", agreed=True)
    assert len(tms.applied) == 1


def test_a_lost_answer_does_not_make_staff_book_twice(tms):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    tms.script = ["drop"]
    service.book_for_customer(cid, "reattempt", "Priya", agreed=True, **_slot())
    assert (get(cid).status, len(tms.applied)) == ("booked", 1)


@pytest.mark.parametrize(
    "change",
    [{"agreed": False}, {"day": "2020-01-01"}, {"day": ""}, {"slot": "night"}, {"action": "x"}],
)
def test_staff_bookings_follow_the_same_rules(tms, change):
    cid = chat(tms)
    service.take_over(cid, "Priya")
    asked = {"action": "reattempt", "agreed": True, **_slot()} | change
    with pytest.raises(service.Blocked):
        service.book_for_customer(cid, asked.pop("action"), "Priya", **asked)
    assert not tms.applied


def test_staff_cannot_book_without_taking_over_or_after_stop(tms):
    cid = chat(tms)
    with pytest.raises(service.Blocked):
        service.book_for_customer(cid, "rto", "Priya", agreed=True)
    service.take_over(cid, "Priya")
    service.handle_customer_message(cid, "STOP")
    applied = len(tms.applied)
    with pytest.raises(service.Blocked):
        service.book_for_customer(cid, "rto", "Priya", agreed=True)
    assert len(tms.applied) == applied


def test_handing_back_asks_the_customer_again(tms):
    cid = chat(tms)
    service.handle_customer_message(cid, "nobody came")
    service.take_over(cid, "Priya")
    before = said(cid)
    service.hand_back(cid, "Priya")
    assert (get(cid).status, said(cid)) == ("active", before + 1)
