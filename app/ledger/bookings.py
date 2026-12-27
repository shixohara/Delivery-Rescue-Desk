"""The booking ledger: how a fix gets into the TMS exactly once.

1. Save the booking here, with a key that is always the same for the same booking.
2. Send it with that key. Retries reuse the key, so the TMS ignores repeats.
3. If the answer is lost, read the shipment back before doing anything else.
4. Only a clear yes makes it "confirmed".
"""

import hashlib
import json
import time
from datetime import timedelta
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.db import session
from app.ledger import timeline
from app.ledger.models import Booking, Tenant
from app.tms import contract
from app.tms.client import TmsClient, TmsError, TmsRejected, TmsUnclear

CALL_BUDGET_S = 70  # a 429 can ask us to wait up to a minute, so allow for all of it
LEASE = timedelta(seconds=240)  # longer than one delivery can take, see _deliver
ROUNDS = 3
UNFINISHED = ("pending", "sent", "unclear")


class AlreadyBooked(Exception):
    """This failed delivery already has a different live booking."""


def make_key(ndr_id: str, action: str, payload: dict[str, Any]) -> str:
    raw = json.dumps([ndr_id, action, payload], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def save(
    *,
    tenant_id: int,
    conversation_id: str,
    ndr_id: str,
    awb: str,
    action: str,
    payload: dict,
    s: Session | None = None,
) -> int:
    """Write the booking to the ledger. The same booking twice gives the same row.

    Pass a session to save it together with something else, all or nothing.
    """
    key = make_key(ndr_id, action, payload)
    # Two TMS keys can hold the same delivery id. The second one gets a key of its own.
    own_key = make_key(f"{tenant_id}:{ndr_id}", action, payload)

    def write(s: Session) -> int:
        rows = s.scalars(select(Booking).where(Booking.idempotency_key.in_((key, own_key)))).all()
        for row in rows:
            if row.tenant_id == tenant_id:
                return row.id
        row = Booking(
            idempotency_key=own_key if rows else key,
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            ndr_id=ndr_id,
            awb=awb,
            action=action,
            payload=payload,
        )
        s.add(row)
        s.flush()
        timeline.add(
            tenant_id, awb, "booking_saved", s, action=action, key=row.idempotency_key[:12]
        )
        return row.id

    if s is not None:
        return write(s)
    for last_try in (False, True):
        try:
            with session() as own:
                return write(own)
        except IntegrityError as e:  # someone saved the same one just now, or a different one
            if last_try:
                raise AlreadyBooked(ndr_id) from e
    raise AssertionError("unreachable")


def send(booking_id: int) -> str:
    """Push one booking to the TMS. Returns its status afterwards."""
    with session() as s:
        now = clock.now()
        claimed = s.execute(
            update(Booking)
            .where(
                Booking.id == booking_id,
                Booking.status.in_(UNFINISHED),
                or_(Booking.lease_until.is_(None), Booking.lease_until < now),
            )
            .values(lease_until=now + LEASE)
        ).rowcount
        booking = s.get(Booking, booking_id)
        if not claimed:  # finished, or another worker is sending it right now
            return booking.status
        was_sent_before = booking.status != "pending"
        booking.status = "sent"
        api_key = s.get(Tenant, booking.tenant_id).api_key

    client = TmsClient(booking.tenant_id, api_key, budget_s=CALL_BUDGET_S)
    status, error = _deliver(client, booking, check_first=was_sent_before)

    with session() as s:
        row = s.get(Booking, booking_id)
        row.status, row.last_error, row.lease_until = status, error, None
        if status == "confirmed" and row.action == "address_update":
            row.payload = {"masked": True}  # the TMS has it now; we no longer need the address
        timeline.add(
            row.tenant_id,
            row.awb,
            f"booking_{status}",
            s,
            action=row.action,
            error=error or "",
        )
    return status


def _deliver(client: TmsClient, b: Booking, check_first: bool) -> tuple[str, str | None]:
    error: str | None = None
    started = time.monotonic()
    for number in range(ROUNDS):
        if number and time.monotonic() - started > CALL_BUDGET_S:
            break  # stay inside the lease; the timer carries on from here
        if check_first:
            landed = _read_back(client, b)
            if landed:
                return "confirmed", None
            if landed is None and error is None:
                error = "read-back did not answer"
        try:
            with session() as s:
                s.execute(
                    update(Booking).where(Booking.id == b.id).values(attempts=Booking.attempts + 1)
                )
            client.write(b.awb, b.action, b.payload, b.idempotency_key)
            return "confirmed", None
        except TmsUnclear as e:
            error, check_first = str(e), True
        except TmsRejected as e:
            # A "conflict" can mean our own earlier try landed. Look before giving up.
            if check_first or e.status == 409:
                landed = _read_back(client, b)
                if landed:
                    return "confirmed", None
                if landed is None:  # can't tell yet: calling it failed could book it twice
                    return "unclear", str(e)
            if e.status in (401, 403):  # our key, not the booking: keep it for later
                return "unclear", str(e)
            return "failed", str(e)
        except TmsError as e:
            # Nothing reached the TMS this time, but keep looking back if an earlier try did.
            return ("unclear" if check_first else "pending"), str(e)
    if _read_back(client, b):
        return "confirmed", None
    return "unclear", error


def _read_back(client: TmsClient, b: Booking) -> bool | None:
    try:
        landed = contract.write_is_recorded(client.shipment(b.awb), b.action, b.payload)
    except TmsError:
        landed = None
    answer = {True: "recorded", False: "not recorded", None: "unknown"}[landed]
    timeline.add(b.tenant_id, b.awb, "read_back", action=b.action, result=answer)
    return landed


def unfinished_ids(limit: int = 50) -> list[int]:
    with session() as s:
        return list(
            s.scalars(
                select(Booking.id)
                .where(
                    Booking.status.in_(UNFINISHED),
                    or_(Booking.lease_until.is_(None), Booking.lease_until < clock.now()),
                )
                .order_by(Booking.updated_at)
                .limit(limit)
            )
        )
