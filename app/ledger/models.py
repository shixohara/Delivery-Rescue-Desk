"""Database tables."""

import secrets
import uuid
from datetime import UTC, datetime
from typing import ClassVar

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app import clock


class UTCDateTime(TypeDecorator):
    """Always timezone-aware UTC, on Postgres and SQLite alike."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC) if value is not None else None

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: UTCDateTime, dict: JSON, list: JSON}


def _now() -> datetime:
    return clock.now()


class Tenant(Base):
    """One TMS API key. Each has its own rate limit and its own opt-out list."""

    __tablename__ = "tenants"
    id: Mapped[int] = mapped_column(primary_key=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    api_key: Mapped[str] = mapped_column(String(300))
    is_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_seq: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[datetime | None]
    poll_page: Mapped[int] = mapped_column(Integer, default=1)
    last_poll_at: Mapped[datetime | None]


class TmsCall(Base):
    """One row per TMS call in the last minute: this is how the rate limit is counted."""

    __tablename__ = "tms_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    called_at: Mapped[datetime]
    __table_args__ = (Index("ix_tms_calls_tenant_time", "tenant_id", "called_at"),)


class Shipment(Base):
    __tablename__ = "shipments"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    ndr_id: Mapped[str] = mapped_column(String(80))
    awb: Mapped[str] = mapped_column(String(80), index=True)
    brand: Mapped[str] = mapped_column(String(80), default="")
    reason_code: Mapped[str] = mapped_column(String(40))
    payment_mode: Mapped[str] = mapped_column(String(20), default="COD")
    cod_amount: Mapped[int] = mapped_column(Integer, default=0)
    item_name: Mapped[str] = mapped_column(String(200), default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    preferred_language: Mapped[str | None] = mapped_column(String(10))
    attempted_at: Mapped[datetime | None]
    attempt_no: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    courier_remark: Mapped[str] = mapped_column(String(300), default="", server_default="")
    customer_hash: Mapped[str] = mapped_column(String(64), index=True)
    phone_masked: Mapped[str] = mapped_column(String(20), default="")
    # Used only to mask these values out of messages. Erased after the retention period.
    customer_name: Mapped[str | None] = mapped_column(String(200))
    address_line: Mapped[str | None] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    __table_args__ = (UniqueConstraint("tenant_id", "ndr_id"),)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    token: Mapped[str] = mapped_column(
        String(64), unique=True, default=lambda: secrets.token_urlsafe(24)
    )
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id"), index=True)
    language: Mapped[str] = mapped_column(String(10))
    # waiting | active | booking | booked | closed | desk | opted_out
    status: Mapped[str] = mapped_column(String(20), default="waiting", index=True)
    state: Mapped[dict] = mapped_column(default=dict)
    outcome: Mapped[str | None] = mapped_column(String(30))
    desk_reason: Mapped[str | None] = mapped_column(String(60))
    disputed: Mapped[bool] = mapped_column(Boolean, default=False)
    taken_over_by: Mapped[str | None] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(default=_now)
    updated_at: Mapped[datetime] = mapped_column(default=_now, onupdate=_now)
    last_customer_at: Mapped[datetime | None]
    reminded_at: Mapped[datetime | None]
    resolved_at: Mapped[datetime | None]
    busy_until: Mapped[datetime | None]
    busy_token: Mapped[str | None] = mapped_column(String(32))
    # When a person was first needed, and who closed the chat by hand.
    desk_since: Mapped[datetime | None]
    desk_closed_at: Mapped[datetime | None]
    desk_closed_by: Mapped[str | None] = mapped_column(String(80))
    desk_closed_reason: Mapped[str | None] = mapped_column(String(30))
    shipment: Mapped[Shipment] = relationship(lazy="joined")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    sender: Mapped[str] = mapped_column(String(10))  # customer | agent | staff
    text_masked: Mapped[str] = mapped_column(Text)
    template: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Booking(Base):
    """The ledger. A row is saved here before anything is sent to the TMS."""

    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    ndr_id: Mapped[str] = mapped_column(String(80))
    awb: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(default=dict)
    # pending | sent | unclear | confirmed | failed
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(300))
    lease_until: Mapped[datetime | None]
    customer_told: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    updated_at: Mapped[datetime] = mapped_column(default=_now, onupdate=_now)
    __table_args__ = (
        # The database itself refuses a second live booking for the same failed delivery.
        Index(
            "uq_one_live_booking_per_ndr",
            "tenant_id",
            "ndr_id",
            unique=True,
            postgresql_where=text("status <> 'failed' AND action <> 'opt_out'"),
            sqlite_where=text("status <> 'failed' AND action <> 'opt_out'"),
        ),
    )


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(Integer)
    awb: Mapped[str] = mapped_column(String(80), index=True)
    type: Mapped[str] = mapped_column(String(50))
    detail: Mapped[dict] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class OptOut(Base):
    __tablename__ = "opt_outs"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    customer_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    __table_args__ = (UniqueConstraint("tenant_id", "customer_hash"),)


class Usage(Base):
    __tablename__ = "usage"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str | None] = mapped_column(String(32), index=True)
    model: Mapped[str] = mapped_column(String(100))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_inr: Mapped[float] = mapped_column(Float, default=0)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class BrandSetting(Base):
    __tablename__ = "brand_settings"
    brand: Mapped[str] = mapped_column(String(80), primary_key=True)
    tone: Mapped[str] = mapped_column(String(20), default="friendly")  # friendly | formal
    allowed_actions: Mapped[list] = mapped_column(default=list)
    languages: Mapped[list] = mapped_column(default=list)


# --- Console login ------------------------------------------------------------


class StaffSession(Base):
    """One login. Only a keyed hash of the cookie is kept, so a leaked table logs nobody in."""

    __tablename__ = "staff_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(default=_now)


class LoginGuard(Base):
    """Wrong password tries from one (scrambled) internet address."""

    __tablename__ = "login_guards"
    client_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    tries: Mapped[int] = mapped_column(Integer, default=0)
    last_try_at: Mapped[datetime] = mapped_column(default=_now)
    locked_until: Mapped[datetime | None]


class LoginSettings(Base):
    """A single row (id 1). No row means the defaults."""

    __tablename__ = "login_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    max_tries: Mapped[int] = mapped_column(Integer)
    lock_minutes: Mapped[int] = mapped_column(Integer)
    idle_minutes: Mapped[int] = mapped_column(Integer)


class SettingChange(Base):
    __tablename__ = "setting_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    changed_by: Mapped[str] = mapped_column(String(40))
    summary: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(default=_now)
