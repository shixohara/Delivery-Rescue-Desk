"""The desk's own history: every chat a person stepped into, and how it ended.

Built from the timeline, which never forgets, so a chat stays here after it is handed back.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from statistics import median

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session, contains_eager

from app.ledger.models import Conversation, Shipment, Tenant, TimelineEvent
from app.web.queries import _since

DID = {
    "taken_over": "Took over",
    "staff_message_sent": "Wrote to the customer",
    "desk_booked": "Booked the fix",
    "desk_resolved": "Marked as resolved",
    "handed_back": "Handed back to the agent",
}
SHOWN = 200


@dataclass
class Handled:
    c: Conversation
    first_at: datetime
    last_at: datetime
    staff: list[str] = field(default_factory=list)
    did: list[str] = field(default_factory=list)

    @property
    def state(self) -> str:
        """resolved | opted_out | open. A booking counts only once the TMS confirmed it."""
        if self.c.status == "opted_out":
            return "opted_out"
        return "resolved" if self.c.status in ("booked", "closed") else "open"

    @property
    def took_s(self) -> float | None:
        """From the first staff action to the end. None while open or if it ended before."""
        end = self.c.desk_closed_at or self.c.resolved_at
        if self.state != "resolved" or end is None or end < self.first_at:
            return None
        return (end - self.first_at).total_seconds()


@dataclass(frozen=True)
class Totals:
    handled: int
    resolved: int
    booked: int
    open: int
    opted_out: int
    median_s: float | None

    @property
    def resolved_pct(self) -> float | None:
        return 100 * self.resolved / self.handled if self.handled else None


def handled(s: Session, days: str = "", staff: str = "") -> list[Handled]:
    """Newest first. `days` and `staff` narrow by when, and by whom, staff acted."""
    query = (
        select(TimelineEvent)
        .join(Tenant, Tenant.id == TimelineEvent.tenant_id)
        .where(Tenant.is_pilot, TimelineEvent.type.in_(DID))
        .order_by(TimelineEvent.id)
    )
    events = defaultdict(list)
    for e in s.scalars(query):
        events[e.tenant_id, e.awb].append(e)
    if not events:
        return []
    chats = defaultdict(list)
    for c in s.scalars(
        select(Conversation)
        .join(Shipment, Shipment.id == Conversation.shipment_id)
        .options(contains_eager(Conversation.shipment))
        .where(tuple_(Shipment.tenant_id, Shipment.awb).in_(list(events)))
        .order_by(Conversation.started_at)
    ):
        chats[c.shipment.tenant_id, c.shipment.awb].append(c)

    found: dict[str, Handled] = {}
    for key, rows in events.items():
        for e in rows:
            # A parcel can fail twice. The event belongs to the chat that was open at the time.
            c = next((c for c in reversed(chats[key]) if c.started_at <= e.created_at), None)
            if c is None:
                continue
            row = found.setdefault(c.id, Handled(c, e.created_at, e.created_at))
            row.last_at = e.created_at
            who = (e.detail or {}).get("staff")
            if who and who not in row.staff:
                row.staff.append(who)
            if DID[e.type] not in row.did:
                row.did.append(DID[e.type])
    since = _since(days) if days else None
    out = [
        row
        for row in found.values()
        if (not staff or staff in row.staff) and (since is None or row.last_at >= since)
    ]
    return sorted(out, key=lambda row: row.last_at, reverse=True)


def totals(rows: list[Handled]) -> Totals:
    times = [row.took_s for row in rows if row.took_s is not None]
    states = [row.state for row in rows]
    return Totals(
        handled=len(rows),
        resolved=states.count("resolved"),
        booked=sum(row.c.status == "booked" for row in rows),
        open=states.count("open"),
        opted_out=states.count("opted_out"),
        median_s=median(times) if times else None,
    )
