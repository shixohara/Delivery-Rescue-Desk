"""Read-only database questions the web pages ask. No page writes SQL of its own."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app import clock
from app.domain import RESCUE_ACTIONS
from app.ledger.models import (
    Booking,
    BrandSetting,
    Conversation,
    Message,
    Shipment,
    Tenant,
    TimelineEvent,
    Usage,
)

PAGE_SIZE = 50
QUEUE_SIZE = 12
FIRST_MESSAGE_TARGET_S = 30 * 60


def _in_scope(query: Select, test_runs: bool) -> Select:
    """Keep only our pilot key's data, or only the graders' test runs."""
    return (
        query.join(Shipment, Conversation.shipment_id == Shipment.id)
        .join(Tenant, Tenant.id == Shipment.tenant_id)
        .where(Tenant.is_pilot.is_(not test_runs))
    )


# --- Customer chat ----------------------------------------------------------


def conversation_by_token(s: Session, token: str) -> Conversation | None:
    return s.scalar(select(Conversation).where(Conversation.token == token))


def messages(s: Session, conversation_id: str, after: int = 0) -> list[Message]:
    query = select(Message).where(Message.conversation_id == conversation_id, Message.id > after)
    return list(s.scalars(query.order_by(Message.id)))


# --- Console: list ----------------------------------------------------------


@dataclass(frozen=True)
class Filters:
    status: str = ""
    reason: str = ""
    brand: str = ""
    language: str = ""
    city: str = ""
    awb: str = ""
    days: str = ""  # "" = all, "1" = today, "7" or "30" = that many days, today included
    test_runs: bool = False
    page: int = 1

    @property
    def active(self) -> bool:
        return bool(self.status or self.awb or self.about)

    @property
    def about(self) -> list[str]:
        """The filters that also narrow the numbers. Status and AWB would distort percentages."""
        return [x for x in (self.brand, self.city, self.reason, self.language, self.days) if x]


def _since(days: str) -> datetime:
    """The start of a day in India, `days` days back, counting today as 1."""
    today = clock.now_ist().replace(hour=0, minute=0, second=0, microsecond=0)
    return today - timedelta(days=int(days) - 1)


def _needs_a_person():
    """Handed to the desk, stuck in a booking, booked with a request for the courier, or held
    by staff (the agent is paused)."""
    return or_(
        Conversation.status == "desk",
        and_(
            Conversation.status.in_(("booking", "booked")),
            Conversation.desk_reason.is_not(None),
        ),
        and_(
            Conversation.taken_over_by.is_not(None),
            Conversation.status.not_in(("closed", "opted_out")),
        ),
    )


def _filtered(query: Select, f: Filters) -> Select:
    query = _about(_in_scope(query, f.test_runs), f)
    if f.status == "desk":  # the same rule as the queue, so "See all" shows all of them
        query = query.where(_needs_a_person())
    elif f.status:
        query = query.where(Conversation.status == f.status)
    if f.awb:
        query = query.where(Shipment.awb.icontains(f.awb, autoescape=True))
    return query


def _about(query: Select, f: Filters) -> Select:
    for column, wanted in (
        (Shipment.reason_code, f.reason),
        (Shipment.brand, f.brand),
        (Conversation.language, f.language),
        (Shipment.city, f.city),
    ):
        if wanted:
            query = query.where(column == wanted)
    return query.where(Conversation.started_at >= _since(f.days)) if f.days else query


def conversation_page(s: Session, f: Filters) -> tuple[list[Conversation], int]:
    total = s.scalar(_filtered(select(func.count(Conversation.id)), f)) or 0
    query = (
        _filtered(select(Conversation), f)
        .options(contains_eager(Conversation.shipment))
        .order_by(Conversation.updated_at.desc(), Conversation.id)
        .limit(PAGE_SIZE)
        .offset((f.page - 1) * PAGE_SIZE)
    )
    return list(s.scalars(query)), total


def export_rows(s: Session, f: Filters, limit: int) -> list[Conversation]:
    query = (
        _filtered(select(Conversation), f)
        .options(contains_eager(Conversation.shipment))
        .order_by(Conversation.started_at.desc(), Conversation.id)
        .limit(limit)
    )
    return list(s.scalars(query))


def desk_queue(s: Session, test_runs: bool) -> tuple[list[Conversation], int]:
    """Last chance first: nobody on it, most failed attempts, most cash, longest wait."""
    needs = _needs_a_person()
    total = s.scalar(_in_scope(select(func.count(Conversation.id)), test_runs).where(needs)) or 0
    query = (
        _in_scope(select(Conversation), test_runs)
        .where(needs)
        .options(contains_eager(Conversation.shipment))
        .order_by(
            Conversation.taken_over_by.is_not(None),
            Shipment.attempt_no.desc(),
            Shipment.cod_amount.desc(),
            func.coalesce(Conversation.desk_since, Conversation.updated_at),
        )
        .limit(QUEUE_SIZE)
    )
    return list(s.scalars(query)), total


def held_total(s: Session, test_runs: bool) -> int:
    """How many of the queue a person is already resolving."""
    query = _in_scope(select(func.count(Conversation.id)), test_runs)
    return s.scalar(query.where(_needs_a_person(), Conversation.taken_over_by.is_not(None))) or 0


def filter_choices(s: Session, test_runs: bool) -> dict[str, list[str]]:
    def distinct(column):
        query = (
            _in_scope(select(column).select_from(Conversation), test_runs)
            .where(column != "")
            .distinct()
        )
        return list(s.scalars(query.order_by(column)))

    return {"brands": distinct(Shipment.brand), "cities": distinct(Shipment.city)}


def list_version(s: Session) -> str:
    """Changes whenever anything on the list page could have changed. One cheap query."""
    row = s.execute(
        select(
            select(func.count(Conversation.id)).scalar_subquery(),
            select(func.max(Conversation.updated_at)).scalar_subquery(),
            select(func.max(Message.id)).scalar_subquery(),
            select(func.max(Booking.updated_at)).scalar_subquery(),
            select(func.max(Usage.id)).scalar_subquery(),
        )
    ).one()
    return _version(row)


def _version(row) -> str:
    return "-".join(
        str(int(v.timestamp() * 1000)) if hasattr(v, "timestamp") else str(v or 0) for v in row
    )


# --- Console: numbers --------------------------------------------------------


@dataclass(frozen=True)
class Metrics:
    contacted: int
    resolved: int
    rescued: int
    rescued_pct: float | None
    replied_pct: float | None
    median_s: float | None
    p90_s: float | None
    first_message_pct: float | None  # None when we never heard about a failure in time
    rto: int
    no_reply: int
    opted_out: int
    disputed: int
    desk_takeovers: int
    desk_closed: int
    inr_per_rescue: float | None
    double_bookings: int


def _percent(part: int, whole: int) -> float | None:
    return 100 * part / whole if whole else None


def metrics(s: Session, f: Filters) -> Metrics:
    """Numbers for the chosen brand, city, reason, language and days."""
    test_runs = f.test_runs
    per_conversation = (
        select(
            Message.conversation_id,
            func.min(case((Message.sender == "agent", Message.created_at))).label("first_agent_at"),
            func.sum(case((Message.sender == "staff", 1), else_=0)).label("staff_messages"),
        )
        .group_by(Message.conversation_id)
        .subquery()
    )
    rows = s.execute(
        _about(
            _in_scope(
                select(
                    Conversation.status,
                    Conversation.outcome,
                    Conversation.disputed,
                    Conversation.taken_over_by,
                    Conversation.started_at,
                    Conversation.resolved_at,
                    Conversation.last_customer_at,
                    Shipment.attempted_at,
                    Shipment.created_at,
                    per_conversation.c.first_agent_at,
                    per_conversation.c.staff_messages,
                    Conversation.desk_closed_by,
                ),
                test_runs,
            ),
            f,
        ).outerjoin(per_conversation, per_conversation.c.conversation_id == Conversation.id)
    ).all()

    contacted = sum(r.first_agent_at is not None for r in rows)
    rescued = sum(r.status == "booked" and r.outcome in RESCUE_ACTIONS for r in rows)
    times = sorted((r.resolved_at - r.started_at).total_seconds() for r in rows if r.resolved_at)

    # Only fair for failures we heard about in time. Old sample data is left out.
    heard_in_time = [
        r
        for r in rows
        if r.attempted_at
        and 0 <= (r.created_at - r.attempted_at).total_seconds() <= FIRST_MESSAGE_TARGET_S
    ]
    on_time = sum(
        r.first_agent_at is not None
        and (r.first_agent_at - r.attempted_at).total_seconds() <= FIRST_MESSAGE_TARGET_S
        for r in heard_in_time
    )
    cost = (
        s.scalar(
            _about(
                _in_scope(
                    select(func.sum(Usage.cost_inr)).join(
                        Conversation, Conversation.id == Usage.conversation_id
                    ),
                    test_runs,
                ),
                f,
            )
        )
        or 0
    )
    return Metrics(
        contacted=contacted,
        resolved=len(times),
        rescued=rescued,
        rescued_pct=_percent(rescued, contacted),
        replied_pct=_percent(sum(r.last_customer_at is not None for r in rows), contacted),
        median_s=median(times) if times else None,
        p90_s=times[math.ceil(0.9 * len(times)) - 1] if times else None,
        first_message_pct=_percent(on_time, len(heard_in_time)),
        rto=sum(r.outcome == "rto" for r in rows),  # set only once the TMS confirmed it
        no_reply=sum(r.outcome == "no_reply" for r in rows),
        opted_out=sum(r.status == "opted_out" for r in rows),
        disputed=sum(bool(r.disputed) for r in rows),
        desk_takeovers=sum(
            bool(r.taken_over_by or r.staff_messages or r.desk_closed_by) for r in rows
        ),
        desk_closed=sum(bool(r.desk_closed_by) for r in rows),
        inr_per_rescue=cost / rescued if rescued else None,
        double_bookings=double_bookings(s, test_runs),
    )


def double_bookings(s: Session, test_runs: bool) -> int:
    """Failed deliveries with more than one confirmed booking. Must always be 0."""
    doubled = (
        select(Booking.ndr_id)
        .join(Tenant, Tenant.id == Booking.tenant_id)
        .where(
            Tenant.is_pilot.is_(not test_runs),
            Booking.status == "confirmed",
            Booking.action != "opt_out",
        )
        .group_by(Booking.tenant_id, Booking.ndr_id)
        .having(func.count(Booking.id) > 1)
        .subquery()
    )
    return s.scalar(select(func.count()).select_from(doubled)) or 0


# --- Console: one conversation ------------------------------------------------


def timeline(s: Session, shipment: Shipment) -> list[TimelineEvent]:
    query = select(TimelineEvent).where(
        TimelineEvent.tenant_id == shipment.tenant_id, TimelineEvent.awb == shipment.awb
    )
    return list(s.scalars(query.order_by(TimelineEvent.id.desc()).limit(300)))


def bookings(s: Session, conversation_id: str) -> list[Booking]:
    query = select(Booking).where(Booking.conversation_id == conversation_id)
    return list(s.scalars(query.order_by(Booking.id)))


def conversation_version(s: Session, conversation: Conversation) -> str:
    shipment, cid = conversation.shipment, conversation.id
    row = s.execute(
        select(
            select(func.max(Message.id)).where(Message.conversation_id == cid).scalar_subquery(),
            select(func.max(TimelineEvent.id))
            .where(
                TimelineEvent.tenant_id == shipment.tenant_id,
                TimelineEvent.awb == shipment.awb,
            )
            .scalar_subquery(),
            select(func.max(Booking.updated_at))
            .where(Booking.conversation_id == cid)
            .scalar_subquery(),
        )
    ).one()
    return _version([conversation.updated_at, *row])


# --- Console: brands ------------------------------------------------------------


def brand_names(s: Session) -> list[str]:
    in_shipments = select(Shipment.brand).join(Tenant).where(Tenant.is_pilot, Shipment.brand != "")
    return sorted(
        set(s.scalars(in_shipments.distinct())) | set(s.scalars(select(BrandSetting.brand)))
    )


def brand_settings(s: Session) -> dict[str, BrandSetting]:
    return {row.brand: row for row in s.scalars(select(BrandSetting))}


def save_brand(s: Session, brand: str, tone: str, actions: list[str], languages: list[str]) -> None:
    s.merge(BrandSetting(brand=brand, tone=tone, allowed_actions=actions, languages=languages))
