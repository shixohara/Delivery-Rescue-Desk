"""The timeline: every event on a shipment, with personal data already masked."""

from sqlalchemy.orm import Session

from app.db import session
from app.ledger.models import TimelineEvent
from app.safety.mask import mask_text


def _clean(value):
    if isinstance(value, str):
        return mask_text(value)[:300]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


def add(
    tenant_id: int | None, awb: str, type_: str, s: Session | None = None, **detail
) -> None:
    """Record one event. Text is masked again here as a safety net."""
    event = TimelineEvent(
        tenant_id=tenant_id, awb=awb, type=type_, detail=_clean(detail)
    )
    if s is not None:
        s.add(event)
        return
    with session() as own:
        own.add(event)
