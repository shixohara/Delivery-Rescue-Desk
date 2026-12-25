"""The receipt: what was said, what we understood and what we booked, in plain words.

It only repeats facts already saved (masked messages, timeline, ledger). It never guesses:
a line with no fact behind it is left out.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from app.ledger.models import Booking, Conversation, Message, TimelineEvent

READ_BACKS = (
    "confirm_reattempt",
    "nearest_confirm",
    "confirm_address",
    "confirm_prepaid",
    "confirm_rto",
    "confirm_rto_not_ordered",
)
UNDERSTOOD = {
    "address_update": "Correct the address (hidden here for privacy)",
    "prepaid": "Pay online instead of cash",
    "rto": "Send the parcel back to the seller",
}
COURIER_WORDS = {
    "CUSTOMER_NOT_REACHABLE": "Customer not reachable",
    "ADDRESS_ISSUE": "Problem with the address",
    "FUTURE_DELIVERY_REQUESTED": "Customer wants a later day",
    "CUSTOMER_REFUSED": "Customer refused the parcel",
    "COD_NOT_READY": "Cash was not ready",
}


@dataclass
class Line:
    label: str
    text: str
    at: datetime | None = None
    tone: str = ""  # good | bad | ""


@dataclass
class Receipt:
    lines: list[Line] = field(default_factory=list)
    mismatch: bool = False  # the courier and the customer tell different stories
    double_bookings: int = 0


def build(
    c: Conversation,
    messages: Sequence[Message],
    events: Sequence[TimelineEvent],
    bookings: Sequence[Booking],
) -> Receipt:
    out = Receipt(mismatch=c.disputed)
    sh = c.shipment
    remark = sh.courier_remark or COURIER_WORDS.get(sh.reason_code, "No remark given")
    out.lines.append(Line("Courier said", f"{remark} (attempt {sh.attempt_no})", sh.attempted_at))

    fixes = [b for b in bookings if b.action != "opt_out"]
    out.double_bookings = max(0, sum(b.status == "confirmed" for b in fixes) - 1)
    fix = fixes[-1] if fixes else None
    said = [m for m in messages if m.sender == "customer"]

    if fix is None:
        if said:
            out.lines.append(_quote("Customer said", said[-1]))
        out.lines.append(_ending_without_booking(c))
        return out

    # The yes is the last thing the customer wrote before the booking was saved. The question
    # it answers is our last read-back before that, and the request is what came before it.
    yes = _last(said, fix.created_at)
    asked = _last([m for m in messages if m.template in READ_BACKS], yes and yes.created_at)
    request = _last(said, asked and asked.created_at)
    if request:
        out.lines.append(_quote("Customer said", request))
    out.lines.append(Line("We understood", _understood(fix)))
    if asked:
        out.lines.append(_quote("We asked", asked))
    if yes and yes is not request:
        out.lines.append(_quote("Customer said", yes))
    out.lines.append(_booking_line(fix, events))
    if c.status in ("desk", "opted_out"):
        out.lines.append(_ending_without_booking(c, label="After that"))
    return out


def _last(messages: Sequence[Message], before: datetime | None) -> Message | None:
    if before is None:
        return None
    return next((m for m in reversed(messages) if m.created_at <= before), None)


def _quote(label: str, m: Message) -> Line:
    return Line(label, f"\u201c{m.text_masked}\u201d", m.created_at)


def _understood(b: Booking) -> str:
    if b.action == "reattempt" and b.payload.get("date"):
        day = date.fromisoformat(b.payload["date"])
        return f"Deliver on {day:%A} {day.day} {day:%B}, {b.payload.get('slot', '')}"
    return UNDERSTOOD.get(b.action, b.action)


def _booking_line(b: Booking, events: Sequence[TimelineEvent]) -> Line:
    if b.status == "failed":
        return Line("Not booked", "The TMS refused it, so a person took over", b.updated_at, "bad")
    if b.status != "confirmed":
        text = "The TMS has not confirmed it yet. We keep checking, and the customer was not told"
        return Line("Not confirmed", f"{text} it is booked", b.updated_at, "bad")
    checked = any(
        e.type == "read_back"
        and e.detail.get("action") == b.action
        and e.detail.get("result") == "recorded"
        and e.created_at >= b.created_at
        for e in events
    )
    text = "Once"
    if checked:
        text = "Once. The TMS's reply got lost, so we looked it up, and the booking was there"
    elif b.attempts > 1:
        text = "Once. The TMS had trouble, so we sent it again with the same reference number"
    return Line("We booked it", text, b.updated_at, "good")


def _ending_without_booking(c: Conversation, label: str = "What happened") -> Line:
    if c.status == "opted_out":
        return Line(label, "The customer asked us to stop, so nobody messages them", c.resolved_at)
    if c.status == "desk":
        why = (c.desk_reason or "needs a person").rstrip(".")
        return Line(label, f"Passed to the desk: {why}", c.updated_at)
    if c.status == "closed":
        return Line(label, "Closed politely. Nothing was booked", c.resolved_at)
    if c.status == "waiting":
        return Line(label, "Waiting for the customer's first reply", c.started_at)
    return Line(label, "Still talking. Nothing is booked until the customer says yes")
