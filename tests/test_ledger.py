"""The most important promise: a fix reaches the TMS exactly once."""

import threading
from datetime import timedelta

import pytest

from app import clock
from app.db import session
from app.ledger import bookings
from app.ledger.models import Booking, Conversation, Shipment, Tenant
from app.tms.client import TmsClient

SLOT = {"date": "2026-12-25", "slot": "evening"}


def conversation(tms, n=0) -> dict:
    event = tms.events[n]
    with session() as s:
        t = s.query(Tenant).first() or Tenant(key_hash="k", api_key="k")
        s.add(t)
        s.flush()
        sh = Shipment(
            tenant_id=t.id,
            ndr_id=event["ndr_id"],
            awb=event["awb"],
            reason_code=event["reason_code"],
            customer_hash=f"h{n}",
        )
        s.add(sh)
        s.flush()
        c = Conversation(shipment_id=sh.id, language="en")
        s.add(c)
        s.flush()
        return {
            "tenant_id": t.id,
            "conversation_id": c.id,
            "ndr_id": sh.ndr_id,
            "awb": sh.awb,
        }


def expire_lease(booking_id):
    with session() as s:
        s.get(Booking, booking_id).lease_until = clock.now() - timedelta(seconds=1)


def test_key_is_deterministic():
    a = bookings.make_key("N1", "reattempt", {"date": "x", "slot": "y"})
    assert a == bookings.make_key("N1", "reattempt", {"slot": "y", "date": "x"})
    assert a != bookings.make_key("N2", "reattempt", {"date": "x", "slot": "y"})


def test_saved_before_the_tms_is_called(tms, monkeypatch):
    seen = []

    def spy(self, awb, action, payload, key):
        with session() as s:
            seen.append(s.query(Booking).filter_by(idempotency_key=key).one().status)

    monkeypatch.setattr(TmsClient, "write", spy)
    b = bookings.save(**conversation(tms), action="reattempt", payload=SLOT)
    bookings.send(b)
    assert seen == ["sent"]


def test_lost_reply_is_read_back_not_resent(tms):
    c = conversation(tms)
    tms.script = ["drop", "ok"]
    assert bookings.send(bookings.save(**c, action="reattempt", payload=SLOT)) == "confirmed"
    assert [m for m, _ in tms.calls] == ["POST", "GET"]
    assert len(tms.applied) == 1


def test_same_booking_twice_is_one_booking(tms):
    c = conversation(tms)
    one = bookings.save(**c, action="reattempt", payload=SLOT)
    assert bookings.send(one) == "confirmed"
    two = bookings.save(**c, action="reattempt", payload=SLOT)
    assert one == two
    assert bookings.send(two) == "confirmed"
    assert len(tms.applied) == 1


def test_database_refuses_a_second_different_booking(tms):
    c = conversation(tms)
    bookings.save(**c, action="reattempt", payload=SLOT)
    with pytest.raises(bookings.AlreadyBooked):
        bookings.save(**c, action="reattempt", payload={**SLOT, "slot": "morning"})
    with pytest.raises(bookings.AlreadyBooked):
        bookings.save(**c, action="rto", payload={})


def test_rejected_booking_can_be_replaced(tms, monkeypatch):
    c = conversation(tms)
    first = bookings.save(**c, action="reattempt", payload=SLOT)
    monkeypatch.setitem(tms.by_awb, c["awb"], None)
    del tms.by_awb[c["awb"]]
    assert bookings.send(first) == "failed"
    assert bookings.save(**c, action="rto", payload={}) != first


def test_restart_resumes_and_checks_first(tms):
    """The app died after the TMS took the booking but before we wrote that down."""
    c = conversation(tms)
    b = bookings.save(**c, action="reattempt", payload=SLOT)
    with session() as s:
        row = s.get(Booking, b)
        row.status = "sent"
        key = row.idempotency_key
    TmsClient(c["tenant_id"], "k").write(c["awb"], "reattempt", SLOT, key)
    tms.calls.clear()
    assert bookings.unfinished_ids() == [b]
    assert bookings.send(b) == "confirmed"
    assert [m for m, _ in tms.calls] == ["GET"]
    assert len(tms.applied) == 1


def test_two_workers_send_once(tms):
    b = bookings.save(**conversation(tms), action="reattempt", payload=SLOT)
    threads = [threading.Thread(target=bookings.send, args=(b,)) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(tms.applied) == 1
    assert [m for m, _ in tms.calls] == ["POST"]


@pytest.mark.parametrize("seed", range(4))
def test_chaos_never_double_books(tms, seed):
    tms.random.seed(seed)
    tms.error_rate, tms.limit_rate, tms.drop_rate = 0.25, 0.1, 0.25
    ids = [
        bookings.save(**conversation(tms, n), action="reattempt", payload=SLOT) for n in range(25)
    ]
    for _ in range(12):
        for b in bookings.unfinished_ids():
            bookings.send(b)
    with session() as s:
        assert {s.get(Booking, b).status for b in ids} == {"confirmed"}
    assert len(tms.applied) == 25  # each really happened exactly once
    assert None not in tms.keys_seen


def test_full_outage_keeps_the_booking_for_later(tms):
    tms.error_rate = 1
    b = bookings.save(**conversation(tms), action="reattempt", payload=SLOT)
    assert bookings.send(b) == "unclear"
    tms.error_rate = 0
    assert bookings.send(b) == "confirmed"
    assert len(tms.applied) == 1


def test_address_is_erased_from_the_ledger_once_confirmed(tms):
    b = bookings.save(
        **conversation(tms),
        action="address_update",
        payload={
            "line1": "B-17, Green Park",
            "landmark": "SBI ATM",
            "pincode": "400021",
        },
    )
    assert bookings.send(b) == "confirmed"
    with session() as s:
        assert "Green" not in str(s.get(Booking, b).payload)


def test_a_booking_waits_out_a_full_minute_of_429(tms):
    """The reply must not go out before the write has finished, however long the TMS says."""
    b = bookings.save(**conversation(tms), action="reattempt", payload=SLOT)
    tms.script = ["429-long", "ok"]
    assert bookings.send(b) == "confirmed"
