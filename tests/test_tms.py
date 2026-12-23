"""TMS layer: pages, retries, 429s and the per-key speed limit."""

import time
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app import clock
from app.db import session
from app.ledger.models import Tenant, TimelineEvent
from app.tms import client as tms_client
from app.tms import limiter
from app.tms.client import TmsClient, TmsRejected, TmsUnavailable, TmsUnclear


def tenant(name="k1") -> int:
    with session() as s:
        row = Tenant(key_hash=name, api_key=name)
        s.add(row)
        s.flush()
        return row.id


def make(name="k1") -> TmsClient:
    return TmsClient(tenant(name), name)


def test_follows_every_page(tms):
    c, page, seen = make(), 1, []
    while True:
        rows, more = c.feed_page(page)
        seen += [r["ndr_id"] for r in rows]
        if not more:
            break
        page += 1
    assert page == 40
    assert len(set(seen)) == 2000


def test_retries_500_then_succeeds(tms):
    tms.script = ["500", "500", "ok"]
    c = make()
    assert c.shipment("DLVSAMPLE100000")["awb"] == "DLVSAMPLE100000"
    assert len(tms.calls) == 3
    with session() as s:  # every try is on the timeline
        results = [
            e.detail["result"]
            for e in s.query(TimelineEvent).order_by(TimelineEvent.id)
        ]
    assert results == ["500", "500", "200"]


def test_gives_up_after_five_tries(tms):
    tms.error_rate = 1
    with pytest.raises(TmsUnavailable):
        make().shipment("DLVSAMPLE100000")
    assert len(tms.calls) == 5


def test_429_waits_for_retry_after(tms, monkeypatch):
    waits = []
    monkeypatch.setattr(tms_client, "SLEEP", waits.append)
    tms.script = ["429", "ok"]
    c = make()
    c.shipment("DLVSAMPLE100000")
    assert waits == [1.0]
    with session() as s:
        assert s.get(Tenant, c.tenant_id).blocked_until is not None


def test_lost_write_reply_is_unclear_and_not_blindly_repeated(tms):
    tms.script = ["drop"]
    with pytest.raises(TmsUnclear):
        make().write("DLVSAMPLE100000", "rto", {}, "key-1")
    assert len(tms.calls) == 1


def test_4xx_is_not_retried(tms):
    with pytest.raises(TmsRejected):
        make().shipment("NOPE")
    assert len(tms.calls) == 1


def test_pincode(tms):
    c = make()
    assert c.pincode_ok("400021") is True
    assert c.pincode_ok("999999") is False


def test_no_connection_is_retried(tms, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(tms_client, "TRANSPORT", httpx.MockTransport(refuse))
    with pytest.raises(TmsUnavailable):
        make().write("DLVSAMPLE100000", "rto", {}, "key-1")


class FakeTime:
    """Moves only when someone sleeps, so a minute-long test takes no time."""

    def __init__(self, monkeypatch):
        self.t = datetime(2026, 12, 24, 6, tzinfo=UTC)
        self.mono = 0.0
        monkeypatch.setattr(clock, "now", lambda: self.t)
        monkeypatch.setattr(time, "monotonic", lambda: self.mono)

    def sleep(self, seconds):
        self.t += timedelta(seconds=seconds)
        self.mono += seconds


def test_never_more_than_the_limit_in_any_minute(env, monkeypatch):
    fake = FakeTime(monkeypatch)
    t, stamps = tenant(), []
    for _ in range(80):
        limiter.acquire(t, low_priority=False, deadline=1e9, sleep=fake.sleep)
        stamps.append(fake.t)
    for start in stamps:
        in_window = [x for x in stamps if start <= x < start + timedelta(seconds=60)]
        assert len(in_window) <= 25


def test_polling_leaves_room_for_bookings(env, monkeypatch):
    FakeTime(monkeypatch)
    t = tenant()
    for _ in range(25 - limiter.RESERVED_FOR_BOOKINGS):
        assert limiter._try_take(t, low_priority=True) == 0
    assert limiter._try_take(t, low_priority=True) > 0  # polling must wait
    assert limiter._try_take(t, low_priority=False) == 0  # a booking goes straight in


def test_keys_do_not_block_each_other(env, monkeypatch):
    FakeTime(monkeypatch)
    ours, grader = tenant("ours"), tenant("grader")
    while limiter._try_take(ours, low_priority=False) == 0:
        pass
    assert limiter._try_take(grader, low_priority=False) == 0
