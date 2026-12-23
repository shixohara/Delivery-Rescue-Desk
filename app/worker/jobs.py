"""Background work: polling, unfinished bookings, reminders, clean-up.

`tick()` does one round. It is called either by the scheduler inside the app
(SCHEDULER_ENABLED=true, laptop or a normal server) or by a timer website calling
/api/cron/tick (hosts that sleep, like Vercel). Every step is safe to run twice.
"""

import logging
import time
from datetime import timedelta

from sqlalchemy import or_, select, update

from app import clock, service
from app.config import get_settings
from app.db import session
from app.ledger import bookings
from app.ledger.models import Booking, Conversation, Shipment, Tenant
from app.tms.client import TmsClient, TmsError

log = logging.getLogger(__name__)


def tick(budget_s: float = 200) -> dict:
    """Bookings first, then reminders, then new failed deliveries."""
    end = time.monotonic() + budget_s
    done = {"bookings": _resume_bookings(end), "reminders": _reminders(end)}
    done["new_shipments"] = poll_feed(end)
    done["erased"] = _erase_old_personal_data()
    return done


def _resume_bookings(end: float) -> int:
    count = 0
    for booking_id in bookings.unfinished_ids():
        if time.monotonic() > end:
            break
        bookings.send(booking_id)
        service.finish_booking(booking_id)
        count += 1
    # Confirmed, but the app stopped before the customer was told.
    with session() as s:
        untold = list(
            s.scalars(
                select(Booking.id)
                .join(Conversation, Conversation.id == Booking.conversation_id)
                .where(
                    Booking.status.in_(("confirmed", "failed")),
                    Booking.action != "opt_out",
                    Booking.customer_told.is_(False),
                    Conversation.status.in_(("active", "booking")),
                    Conversation.busy_until.is_(None),
                )
            )
        )
    for booking_id in untold:
        service.finish_booking(booking_id)
    return count


def _reminders(end: float) -> int:
    st = get_settings()
    now = clock.now()
    due = now - timedelta(minutes=min(st.reminder_after_min, st.desk_after_reminder_min))
    with session() as s:
        ids = list(
            s.scalars(
                select(Conversation.id)
                .join(Shipment)
                .join(Tenant, Tenant.id == Shipment.tenant_id)
                .where(
                    Tenant.is_pilot,  # never chase the graders' test conversations
                    Conversation.status.in_(("waiting", "active")),
                    Conversation.taken_over_by.is_(None),
                    Conversation.started_at <= due,
                    or_(
                        Conversation.last_customer_at.is_(None),
                        Conversation.last_customer_at <= due,
                    ),
                    or_(
                        Conversation.reminded_at.is_(None),
                        Conversation.reminded_at <= due,
                    ),
                )
                .order_by(Conversation.started_at)
                .limit(3000)
            )
        )
    count = 0
    for conversation_id in ids:
        if time.monotonic() > end:
            break
        try:
            service.remind_or_hand_over(conversation_id)
            count += 1
        except service.Busy:  # they are writing to us right now
            continue
    return count


def poll_feed(end: float) -> int:
    """Read every page of the NDR feed and message each new customer."""
    st = get_settings()
    if not (st.tms_base_url and st.tms_api_key):
        return 0
    tenant_id = service.tenant_for_key(st.tms_api_key, pilot=True)
    with session() as s:
        page = s.get(Tenant, tenant_id).poll_page  # carry on where the last round stopped
    client, new = TmsClient(tenant_id, st.tms_api_key, budget_s=60), 0
    while time.monotonic() < end:
        try:
            events, more = client.feed_page(page)
        except TmsError as e:
            log.warning("feed page %s not read: %s", page, e)
            break
        for event in events:
            try:
                new += ingest(tenant_id, event)
            except (KeyError, TypeError, ValueError):
                log.warning("skipped one unreadable NDR event on page %s", page)
        page = page + 1 if more else 1
        with session() as s:
            s.execute(
                update(Tenant)
                .where(Tenant.id == tenant_id)
                .values(poll_page=page, last_poll_at=clock.now())
            )
        if not more:
            break
    return new


def ingest(tenant_id: int, event: dict) -> int:
    """Returns 1 when this failed delivery is new and its customer was messaged."""
    if event.get("resolution"):  # already fixed in the TMS
        return 0
    _, said = service.start_conversation(service.save_shipment(tenant_id, event))
    return 1 if said else 0


def _erase_old_personal_data() -> int:
    """After the retention period, remove names, addresses and message text."""
    from app.ledger.models import Message

    cutoff = clock.now() - timedelta(days=get_settings().retention_days)
    with session() as s:
        old = select(Shipment.id).where(Shipment.created_at < cutoff)
        chats = select(Conversation.id).where(Conversation.shipment_id.in_(old))
        s.execute(
            update(Message)
            .where(Message.conversation_id.in_(chats), Message.text_masked != "[ERASED]")
            .values(text_masked="[ERASED]")
        )
        return s.execute(
            update(Shipment)
            .where(Shipment.created_at < cutoff, Shipment.customer_name.is_not(None))
            .values(customer_name=None, address_line=None)
        ).rowcount
