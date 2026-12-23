"""Delivery-day rules: today to 3 days ahead, no Sundays, India time."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from app.domain import Slot

MAX_DAYS_AHEAD = 3
SLOT_ENDS: dict[Slot, int] = {"morning": 12, "afternoon": 16, "evening": 21}
Problem = Literal["sunday", "too_far", "past", "slot_over"]


@dataclass(frozen=True)
class DayCheck:
    day: date  # the day asked for, or the nearest valid one
    problem: Problem | None


def _open(day: date, slot: Slot | None, now: datetime) -> bool:
    offset = (day - now.date()).days
    if not 0 <= offset <= MAX_DAYS_AHEAD or day.weekday() == 6:
        return False
    return offset > 0 or now.hour < SLOT_ENDS[slot or "evening"]


def check_day(day: date, slot: Slot | None, now: datetime) -> DayCheck:
    """`now` must be India time."""
    if _open(day, slot, now):
        return DayCheck(day, None)
    offset = (day - now.date()).days
    problem: Problem = (
        "past"
        if offset < 0
        else "too_far"
        if offset > MAX_DAYS_AHEAD
        else "sunday"
        if day.weekday() == 6
        else "slot_over"
    )
    choices = [now.date() + timedelta(days=n) for n in range(MAX_DAYS_AHEAD + 1)]
    choices = [d for d in choices if _open(d, slot, now)]
    # Nearest first; when two are equally near, the later one.
    return DayCheck(min(choices, key=lambda d: (abs((d - day).days), -d.toordinal())), problem)
