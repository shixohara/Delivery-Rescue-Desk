"""One queue per TMS key, under 30 calls a minute, bookings first.

The count lives in the database, so it holds even when several copies of the app run.
"""

import time
from datetime import timedelta

from sqlalchemy import delete, func, select, update

from app import clock
from app.config import get_settings
from app.db import session
from app.ledger.models import Tenant, TmsCall

WINDOW = timedelta(seconds=60)
# Polling may never use the last few places in the window: they are kept for bookings.
RESERVED_FOR_BOOKINGS = 8


class QueueTimeout(Exception):
    """No free place in the queue before the deadline."""


def _try_take(tenant_id: int, low_priority: bool) -> float:
    """Take a place. Returns 0 when taken, else how many seconds to wait."""
    limit = get_settings().tms_rate_per_min
    if low_priority:
        limit = max(1, limit - RESERVED_FOR_BOOKINGS)
    with session() as s:
        # Updating the row first locks it, so two callers can't both take the last place.
        s.execute(
            update(Tenant)
            .where(Tenant.id == tenant_id)
            .values(rate_seq=Tenant.rate_seq + 1)
        )
        now = clock.now()
        blocked = s.scalar(select(Tenant.blocked_until).where(Tenant.id == tenant_id))
        if blocked and blocked > now:
            return (blocked - now).total_seconds()
        s.execute(
            delete(TmsCall).where(
                TmsCall.tenant_id == tenant_id, TmsCall.called_at <= now - WINDOW
            )
        )
        used = s.scalar(
            select(func.count(TmsCall.id)).where(TmsCall.tenant_id == tenant_id)
        )
        if used < limit:
            s.add(TmsCall(tenant_id=tenant_id, called_at=now))
            return 0
        frees_up = s.scalar(
            select(TmsCall.called_at)
            .where(TmsCall.tenant_id == tenant_id)
            .order_by(TmsCall.called_at)
            .offset(used - limit)
            .limit(1)
        )
        return max(0.05, (frees_up + WINDOW - now).total_seconds())


def acquire(
    tenant_id: int, *, low_priority: bool, deadline: float, sleep=time.sleep
) -> None:
    while (wait := _try_take(tenant_id, low_priority)) > 0:
        if time.monotonic() + wait > deadline:
            raise QueueTimeout
        sleep(min(wait, 2.0))


def block(tenant_id: int, seconds: float) -> None:
    """The TMS said 429: everyone using this key waits."""
    with session() as s:
        s.execute(
            update(Tenant)
            .where(Tenant.id == tenant_id)
            .values(blocked_until=clock.now() + timedelta(seconds=min(seconds, 120)))
        )
