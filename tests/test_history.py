"""The desk's history of chats people handled, and chats opened in windows."""

from datetime import timedelta

import pytest

from app import service
from app.db import session
from app.ledger.models import Booking, Conversation, TimelineEvent
from app.web import history, queries
from tests.test_web import START, add, login, web  # noqa: F401  (web is a fixture)


def acted(n, type_, minutes=0, **detail):
    with session() as s:
        at = s.get(Conversation, f"c{n}").started_at + timedelta(minutes=minutes)
        s.add(
            TimelineEvent(tenant_id=1, awb=f"AWB{n:03}", type=type_, detail=detail, created_at=at)
        )


@pytest.fixture
def desk(web):  # noqa: F811
    """One booked, one closed by the desk, one open, one opted out, one nobody touched."""
    add(1, status="booked", outcome="reattempt", minutes=30)
    acted(1, "taken_over", 10, staff="Priya")
    acted(1, "desk_booked", 30, staff="Priya", action="reattempt")
    start = START  # the same clock reading add() uses
    closed = start + timedelta(minutes=20)
    add(2, status="closed", desk_closed_at=closed, desk_closed_by="Arun",
        desk_closed_reason="phone")  # fmt: skip
    acted(2, "taken_over", 10, staff="Priya")
    acted(2, "desk_resolved", 20, staff="Arun", why="Sorted by phone")
    add(3, status="desk", taken_over_by="Arun")
    acted(3, "taken_over", 5, staff="Arun")
    add(4, status="opted_out", outcome="opt_out", minutes=9)
    acted(4, "staff_message_sent", 5, staff="Arun")
    add(5, status="booked", outcome="prepaid", minutes=3)
    return web


def test_counts_only_chats_people_handled(desk):
    with session() as s:
        t = history.totals(history.handled(s))
    assert (t.handled, t.resolved, t.booked, t.open, t.opted_out) == (4, 2, 1, 1, 1)
    assert t.resolved_pct == 50
    assert t.median_s == pytest.approx(15 * 60, abs=5)  # 20 and 10 minutes


def test_page_shows_who_and_how_it_ended(desk):
    login(desk)
    page = desk.get("/console/history").text
    assert all(f"AWB00{n}" in page for n in (1, 2, 3, 4)) and "AWB005" not in page
    assert "Priya, Arun" in page and "Sorted by phone" in page and "Being resolved by Arun" in page
    assert "Kavya" not in page and "Civil Lines" not in page


@pytest.mark.parametrize(
    ("query", "shown"),
    [
        ("person=Priya", {1, 2}),
        ("ended=open", {3}),
        ("ended=resolved&person=Arun", {2}),
        ("days=30", {1, 2, 3, 4}),
        ("days=junk&ended=junk", set()),
    ],
)
def test_filters(desk, query, shown):
    login(desk)
    page = desk.get(f"/console/history?{query}").text
    assert {n for n in range(1, 6) if f"AWB00{n}" in page} == shown


def test_a_handed_back_chat_stays_in_the_history(tms):
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    cid, _ = service.start_conversation(service.save_shipment(tenant, tms.events[0]))
    service.handle_customer_message(cid, "I want to talk to a person")
    service.take_over(cid, "Priya")
    service.hand_back(cid, "Priya")
    with session() as s:
        (row,) = history.handled(s)
        assert (row.state, row.staff) == ("open", ["Priya"])
        assert row.did == ["Took over", "Handed back to the agent"]


def test_a_fix_booked_by_staff_leaves_the_queue_and_counts_as_resolved(tms):
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    cid, _ = service.start_conversation(service.save_shipment(tenant, tms.events[0]))
    service.handle_customer_message(cid, "I want to talk to a person")
    service.take_over(cid, "Priya")
    service.book_for_customer(cid, "prepaid", "Priya", agreed=True)
    with session() as s:
        c = s.get(Conversation, cid)
        assert (c.status, c.outcome) == ("booked", "prepaid") and c.resolved_at
        assert queries.desk_queue(s, False)[1] == 0
        t = history.totals(history.handled(s))
        assert (t.resolved, t.booked, t.open) == (1, 1, 0)
    service.handle_customer_message(cid, "please change it to tomorrow")
    with session() as s:  # a change after booking still goes to a person, and books nothing
        assert s.get(Conversation, cid).status == "desk"
        assert s.query(Booking).count() == 1


def test_a_second_failure_of_the_same_parcel_is_a_separate_chat(web):  # noqa: F811
    add(1, status="desk")
    add(2, status="desk")
    with session() as s:
        old, new = s.get(Conversation, "c1"), s.get(Conversation, "c2")
        new.shipment.awb = old.shipment.awb
        old.started_at -= timedelta(days=2)
    acted(1, "taken_over", 5, staff="Priya")
    with session() as s:
        assert [row.c.id for row in history.handled(s)] == ["c1"]


def test_empty_history(web):  # noqa: F811
    login(web)
    assert "Nobody has stepped into a chat yet" in web.get("/console/history").text


def test_only_the_chat_window_may_be_framed_and_only_by_us(desk):
    assert desk.get("/console/c/c3/window").status_code == 303  # needs a login
    login(desk)
    window = desk.get("/console/c/c3/window")
    assert "frame-ancestors 'self'" in window.headers["Content-Security-Policy"]
    assert 'id="composer"' in window.text and 'class="topbar"' not in window.text
    for path in ("/console", "/console/c/c3", "/console/history", "/c/token3"):
        assert "frame-ancestors 'none'" in desk.get(path).headers["Content-Security-Policy"]
    assert desk.get("/console/c/nope/window").status_code == 404
