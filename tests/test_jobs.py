"""The timer's work: reading the feed, courier facts, and the receipt a manager reads."""

import time
from datetime import timedelta

from fastapi.testclient import TestClient

from app import clock, service
from app.db import session
from app.ledger.models import Conversation, Message, Shipment
from app.main import app
from app.web import queries, receipt
from app.worker import jobs


def poll(seconds=60):
    return jobs.poll_feed(time.monotonic() + seconds)


def only(tms, *numbers):
    tms.events = [tms.events[n] for n in numbers]
    tms.by_awb = {e["awb"]: e for e in tms.events}


def test_every_open_failure_is_messaged_once(tms):
    only(tms, *range(60))  # more than one page
    assert poll() == 60
    assert poll() == 0
    with session() as s:
        assert s.query(Conversation).count() == 60


def test_out_of_time_carries_on_next_round(tms):
    only(tms, *range(5))
    assert poll(seconds=0) == 0
    assert poll() == 5


def test_courier_remark_and_attempt_are_kept(tms):
    only(tms, 0)
    poll()
    with session() as s:
        sh = s.query(Shipment).one()
        assert (sh.courier_remark, sh.attempt_no) == ("Phone switched off, no answer at door", 2)


def test_webhook_takes_our_secret_in_the_address(tms):
    http, awb = TestClient(app), tms.events[0]["awb"]
    url = "/api/webhooks/tms"
    assert http.post(url, json={"awb": awb}).status_code == 401
    assert http.post(f"{url}?key=wrong", json={"awb": awb}).status_code == 401
    ok = f"{url}?key=test-webhook-secret"
    assert http.post(ok, json={"awb": awb}).json() == {"new": 1}
    assert http.post(ok, json={"awb": awb}).json() == {"new": 0}
    assert http.post(ok, json={"awb": "NOPE"}).json() == {"new": 0}


def read_receipt(cid):
    with session() as s:
        c = s.get(Conversation, cid)
        return receipt.build(
            c, queries.messages(s, cid), queries.timeline(s, c.shipment), queries.bookings(s, cid)
        )


def test_receipt_tells_the_whole_story_of_a_lost_reply(tms):
    cid, _ = service.start_for_awb("DLVSAMPLE100002", "grader")
    service.handle_customer_message(cid, "3 days later morning")
    tms.script = ["drop"]
    service.handle_customer_message(cid, "Yes, correct")
    r = read_receipt(cid)
    assert [x.label for x in r.lines] == [
        "Courier said",
        "Customer said",
        "We understood",
        "We asked",
        "Customer said",
        "We booked it",
    ]
    assert "3 days later morning" in r.lines[1].text
    assert "morning" in r.lines[2].text
    assert "Yes, correct" in r.lines[4].text
    assert "reply got lost" in r.lines[5].text
    assert r.double_bookings == 0


def test_receipt_when_stories_do_not_match(tms):
    cid, _ = service.start_for_awb("DLVSAMPLE100002", "grader")
    service.handle_customer_message(cid, "nobody came to my house")
    r = read_receipt(cid)
    assert r.mismatch
    assert "Passed to the desk" in r.lines[-1].text


def test_last_chance_first(tms):
    only(tms, 0, 1, 2)  # attempts 2, 2, 1 and cash 399, 749, 649
    poll()
    with session() as s:
        for c in s.query(Conversation):
            c.status = "desk"
    with session() as s:
        queue, _ = queries.desk_queue(s, False)
        assert [c.shipment.cod_amount for c in queue] == [749, 399, 649]


def test_old_addresses_are_erased_everywhere(tms):
    awb = next(e["awb"] for e in tms.events if e["reason_code"] == "ADDRESS_ISSUE")
    cid, _ = service.start_for_awb(awb, "grader")
    service.handle_customer_message(cid, "B-17, Green Park, near SBI ATM, 400021")
    with session() as s:
        c = s.get(Conversation, cid)
        assert "Green" in str(c.state)
        c.shipment.created_at = clock.now() - timedelta(days=31)
    jobs._erase_old_personal_data()
    with session() as s:
        c = s.get(Conversation, cid)
        assert "Green" not in str(c.state)
        assert c.shipment.address_line is None


def test_a_stuck_booking_reaches_the_desk(tms):
    only(tms, 0)
    poll()
    with session() as s:
        c = s.query(Conversation).one()
        c.status, c.desk_reason = "booking", "the TMS has not confirmed this booking"
    with session() as s:
        assert queries.desk_queue(s, False)[1] == 1


def test_a_real_customer_who_said_stop_is_never_messaged_about_another_parcel(tms):
    only(tms, 0, 1)
    tms.events[1]["customer"]["phone"] = tms.events[0]["customer"]["phone"]
    second = tms.events.pop()
    poll()
    with session() as s:
        cid = s.query(Conversation).one().id
    service.handle_customer_message(cid, "STOP")
    tms.events.append(second)
    assert poll() == 0


def test_one_reminder_then_the_desk(tms):
    tenant = service.tenant_for_key("pilot-key", pilot=True)
    cid, _ = service.start_conversation(service.save_shipment(tenant, tms.events[0]))

    def an_hour_passes():
        with session() as s:
            c = s.get(Conversation, cid)
            c.started_at -= timedelta(hours=1)
            if c.reminded_at:
                c.reminded_at -= timedelta(hours=1)
        service.remind_or_hand_over(cid)
        service.remind_or_hand_over(cid)  # the timer may run again at once
        with session() as s:
            c = s.get(Conversation, cid)
            return c.status, c.outcome, s.query(Message).filter_by(conversation_id=cid).count()

    assert an_hour_passes() == ("waiting", None, 2)
    assert an_hour_passes() == ("desk", "no_reply", 2)
    assert an_hour_passes() == ("desk", "no_reply", 2)
