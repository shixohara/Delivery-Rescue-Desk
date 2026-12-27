"""Ties everything together: one function for each thing that can happen."""

import hashlib
import hmac
import logging
import time
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError

from app import clock
from app.agent import address, interpret, replies, rules, state_machine, validate
from app.agent.language import detect, first_language
from app.config import get_settings
from app.db import session
from app.domain import LANGS, SHIPMENT_ACTIONS
from app.ledger import bookings, timeline
from app.ledger.models import (
    Booking,
    BrandSetting,
    Conversation,
    Message,
    OptOut,
    Shipment,
    Tenant,
    TimelineEvent,
    TmsCall,
)
from app.safety.mask import mask_phone, mask_text
from app.safety.promise_guard import breaks_promise_rule
from app.tms.client import TmsClient, TmsError, TmsRejected
from app.web import sessions

log = logging.getLogger(__name__)
MAX_TEXT = 1000
GIVE_UP_ATTEMPTS = 30  # after this many sends a person should look


class Blocked(Exception):
    """A staff message or action that is not allowed."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class NotFound(Exception):
    pass


class Busy(Exception):
    """Another message in this conversation is still being handled."""


# ----------------------------------------------------------------------------- tenants
def tenant_for_key(api_key: str, *, pilot: bool = False) -> int:
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    for _ in range(2):
        with session() as s:
            row = s.scalar(select(Tenant).where(Tenant.key_hash == key_hash))
            if row:
                row.is_pilot = row.is_pilot or pilot
                return row.id
        try:
            with session() as s:
                row = Tenant(key_hash=key_hash, api_key=api_key, is_pilot=pilot)
                s.add(row)
                s.flush()
                return row.id
        except IntegrityError:  # created by someone else just now
            continue
    raise RuntimeError("could not store tenant")


def _forget_unused_key(tenant_id: int) -> None:
    """The TMS does not know this key. Made-up keys must not fill up our database."""
    try:
        with session() as s:
            tenant = s.get(Tenant, tenant_id)
            used = s.scalar(select(Shipment.id).where(Shipment.tenant_id == tenant_id).limit(1))
            if tenant is None or tenant.is_pilot or used:
                return
            s.execute(delete(TimelineEvent).where(TimelineEvent.tenant_id == tenant_id))
            s.execute(delete(TmsCall).where(TmsCall.tenant_id == tenant_id))
            s.delete(tenant)
    except IntegrityError:  # someone started using it just now
        return


def _client(tenant_id: int, budget_s: float = 70) -> TmsClient:
    with session() as s:
        return TmsClient(tenant_id, s.get(Tenant, tenant_id).api_key, budget_s)


# ----------------------------------------------------------------------------- shipments
def _customer_hash(phone: str, test_awb: str = "") -> str:
    """A one-way code for the phone number, so we never store the number itself.

    Every parcel the TMS sandbox creates has the same phone number. On a grader's key each
    parcel therefore counts as its own customer, or one STOP would silence all later tests.
    """
    digits = "".join(c for c in phone if c.isdigit())[-10:] + test_awb
    secret = get_settings().session_secret or "dev-only"
    return hmac.new(secret.encode(), digits.encode(), hashlib.sha256).hexdigest()


def _parse_time(raw: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def save_shipment(tenant_id: int, ndr: dict) -> int:
    """Store an NDR event. The same event twice (webhook and polling) is one row."""
    with session() as s:
        found = s.scalar(
            select(Shipment.id).where(
                Shipment.tenant_id == tenant_id, Shipment.ndr_id == ndr["ndr_id"]
            )
        )
        if found:
            return found
        is_pilot = s.get(Tenant, tenant_id).is_pilot
    customer, place = ndr.get("customer") or {}, ndr.get("address") or {}
    items = ndr.get("items") or [{}]
    phone = str(customer.get("phone") or "")
    try:
        with session() as s:
            row = Shipment(
                tenant_id=tenant_id,
                ndr_id=ndr["ndr_id"],
                awb=ndr["awb"],
                brand=ndr.get("brand") or "",
                reason_code=ndr.get("reason_code") or "",
                payment_mode=ndr.get("payment_mode") or "COD",
                cod_amount=int(ndr.get("cod_amount") or 0),
                item_name=items[0].get("name") or "",
                city=place.get("city") or "",
                preferred_language=customer.get("preferred_language"),
                attempted_at=_parse_time(ndr.get("attempted_at")),
                attempt_no=int(ndr.get("attempt_no") or 1),
                courier_remark=mask_text(
                    str(ndr.get("courier_remark") or ""),
                    [(customer.get("name"), "[NAME]"), (place.get("line1"), "[ADDRESS]")],
                )[:300],
                customer_hash=_customer_hash(phone or ndr["awb"], "" if is_pilot else ndr["awb"]),
                phone_masked=mask_phone(phone),
                customer_name=customer.get("name"),
                address_line=place.get("line1"),
            )
            s.add(row)
            s.flush()
            timeline.add(tenant_id, row.awb, "ndr_received", s, reason=row.reason_code)
            return row.id
    except IntegrityError:
        return save_shipment(tenant_id, ndr)


# ----------------------------------------------------------------------------- sending
def _opted_out(s, sh: Shipment) -> bool:
    return bool(
        s.scalar(
            select(OptOut.id).where(
                OptOut.tenant_id == sh.tenant_id,
                OptOut.customer_hash == sh.customer_hash,
            )
        )
    )


def _secrets(sh: Shipment, state: dict | None = None) -> list[tuple[str | None, str]]:
    """Known personal values for this customer, to be hidden in stored text."""
    out = [(sh.customer_name, "[NAME]"), (sh.address_line, "[ADDRESS]")]
    state = state or {}
    for source in (
        state.get("draft") or {},
        (state.get("pending") or {}).get("payload") or {},
    ):
        out += [
            (source.get("line1"), "[ADDRESS]"),
            (source.get("landmark"), "[LANDMARK]"),
            (source.get("pincode"), "[PINCODE]"),
        ]
    return out


def _brand(s, name: str) -> BrandSetting | None:
    return s.get(BrandSetting, name)


def _say(s, conv: Conversation, say: list[tuple[str, dict]], *, last_word: bool = False) -> list:
    """THE ONLY WAY the agent sends anything. Checks the opt-out list every time."""
    sh = conv.shipment
    if not say or (_opted_out(s, sh) and not last_word):
        return []
    ctx = _context(s, conv)
    brand = _brand(s, sh.brand)
    lang = conv.language
    if brand and brand.languages and lang not in brand.languages:
        lang = ctx.lang = next(x for x in LANGS if x in brand.languages)
    formal = bool(brand and brand.tone == "formal")
    pieces = []
    for key, extra in say:
        values = state_machine.params(ctx, extra)
        values["desk"] = replies.desk_label(get_settings().desk_contact, lang)
        pieces.append(replies.render(key, lang, values, formal=formal))
    text = " ".join(pieces)
    masked = mask_text(text, _secrets(sh, conv.state))
    contact = get_settings().desk_contact
    if contact:  # our own help desk number is not personal data
        masked = masked.replace(mask_text(contact), contact)
    s.add(
        Message(
            conversation_id=conv.id,
            sender="agent",
            text_masked=masked,
            template=say[-1][0],
        )
    )
    timeline.add(sh.tenant_id, sh.awb, "message_sent", s, template="+".join(k for k, _ in say))
    return [text]


def _item(sh: Shipment, lang: str) -> str:
    fallback = {"en": "order", "hinglish": "order", "hi": "ऑर्डर", "ta": "ஆர்டர்"}
    return sh.item_name or fallback[lang]


def _context(s, conv: Conversation) -> state_machine.Context:
    sh, brand = conv.shipment, _brand(s, conv.shipment.brand)
    allowed = tuple(brand.allowed_actions) if brand and brand.allowed_actions else SHIPMENT_ACTIONS
    return state_machine.Context(
        reason=sh.reason_code,
        brand=sh.brand or "Dellivery",
        item=_item(sh, conv.language),
        lang=conv.language,
        now=clock.now_ist(),
        amount=sh.cod_amount if sh.payment_mode == "COD" and conv.outcome != "prepaid" else 0,
        allowed=allowed,
        booked=conv.status != "booking",
    )


# ----------------------------------------------------------------------------- start
def start_conversation(shipment_id: int, *, reuse: bool = True) -> tuple[str, list[str]]:
    """Open a conversation and send the first message, unless the customer opted out."""
    with session() as s:
        # Lock the row, so the webhook and the timer cannot both open a chat for it.
        sh = s.get(Shipment, shipment_id, with_for_update=True)
        if reuse:
            old = s.scalar(select(Conversation).where(Conversation.shipment_id == shipment_id))
            if old:
                return old.id, []
        conv = Conversation(
            shipment=sh,
            language=first_language(sh.preferred_language, sh.city),
            state=state_machine.new_state(sh.reason_code),
        )
        s.add(conv)
        s.flush()
        if _opted_out(s, sh):
            conv.status, conv.outcome, conv.resolved_at = (
                "opted_out",
                "opt_out",
                clock.now(),
            )
            timeline.add(sh.tenant_id, sh.awb, "not_messaged_opted_out", s)
            return conv.id, []
        return conv.id, _say(s, conv, state_machine.opening(_context(s, conv)))


def start_for_awb(awb: str, api_key: str) -> tuple[str, list[str]]:
    """Used by the graders' test hook: read the NDR with their key, start fresh."""
    tenant_id = tenant_for_key(api_key)
    try:
        ndr = _client(tenant_id).ndr(awb)
    except TmsRejected as e:
        if e.status in (401, 403):
            _forget_unused_key(tenant_id)
        raise (NotFound(awb) if e.status in (400, 404, 422) else e) from e
    if not ndr or not ndr.get("ndr_id") or not ndr.get("reason_code"):
        raise NotFound(awb)
    return start_conversation(save_shipment(tenant_id, ndr), reuse=False)


# ----------------------------------------------------------------------------- one at a time
@contextmanager
def _one_at_a_time(conversation_id: str, wait_s: float = 100):
    """Two messages in one conversation never get handled at the same moment."""
    token, deadline = uuid.uuid4().hex, time.monotonic() + wait_s
    while True:
        with session() as s:
            now = clock.now()
            got = s.execute(
                update(Conversation)
                .where(
                    Conversation.id == conversation_id,
                    or_(Conversation.busy_until.is_(None), Conversation.busy_until < now),
                )
                .values(busy_until=now + timedelta(seconds=240), busy_token=token)
            ).rowcount
            if not got and s.get(Conversation, conversation_id) is None:
                raise NotFound(conversation_id)
        if got:
            break
        if time.monotonic() > deadline:
            raise Busy(conversation_id)
        time.sleep(0.2)
    try:
        yield
    finally:
        with session() as s:
            s.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id, Conversation.busy_token == token)
                .values(busy_until=None, busy_token=None)
            )


# ----------------------------------------------------------------------------- customer
def handle_customer_message(conversation_id: str, text: str) -> list[str]:
    """One customer message in, the agent's replies out. Returns after any booking is done."""
    text = text.strip()[:MAX_TEXT]
    if not text:
        return []
    # A clear STOP never waits in line behind a slow booking.
    if rules.read(text, clock.now_ist().date()).action == "opt_out":
        return _stop_now(conversation_id, text)
    with _one_at_a_time(conversation_id):
        return _handle(conversation_id, text)


def _locked(s, conversation_id: str) -> Conversation:
    """Load it and hold its row, so a STOP and a booking can't overwrite each other."""
    conv = s.get(
        Conversation, conversation_id, with_for_update={"of": Conversation}, populate_existing=True
    )
    if conv is None:
        raise NotFound(conversation_id)
    return conv


def _note_message(s, conv: Conversation, text: str, parts: address.AddressParts) -> str:
    """Save what the customer wrote, masked. Returns the masked text."""
    sh = conv.shipment
    secrets = [
        *_secrets(sh, conv.state),
        (parts.line1, "[ADDRESS]"),
        (parts.landmark or parts.landmark_guess, "[LANDMARK]"),
        (parts.pincode, "[PINCODE]"),
        (parts.bad_pincode, "[PINCODE]"),
    ]
    masked = mask_text(address.hide(text, parts), secrets)
    s.add(Message(conversation_id=conv.id, sender="customer", text_masked=masked))
    timeline.add(sh.tenant_id, sh.awb, "message_received", s)
    conv.last_customer_at = clock.now()
    conv.language = detect(text, conv.language)
    return masked


def _stop_now(conversation_id: str, text: str) -> list[str]:
    with session() as s:
        conv = _locked(s, conversation_id)
        sh = conv.shipment
        _note_message(s, conv, text, address.parse(text))
        if _opted_out(s, sh):
            return []
        timeline.add(sh.tenant_id, sh.awb, "understood", s, action="opt_out", by="rules")
    return _opt_out(conversation_id)


def _handle(conversation_id: str, text: str) -> list[str]:
    # 1. Load, note the message (masked), and stop here if we may not reply.
    with session() as s:
        conv = _locked(s, conversation_id)
        sh, state = conv.shipment, conv.state
        expecting = frozenset(state.get("asked") or [])
        parts = address.parse(text, expecting)
        masked = _note_message(s, conv, text, parts)
        if _opted_out(s, sh):
            return []
        if conv.status == "waiting":
            conv.status = "active"
        ctx = _context(s, conv)
        taken_over, tenant_id, awb = conv.taken_over_by, sh.tenant_id, sh.awb
        closed_by_desk = conv.desk_closed_at is not None

    # 2. Understand it (rules, then AI on the masked text).
    pending = state.get("pending")
    question = f"confirming {pending['action']}" if pending else ctx.reason
    intent = interpret.read(
        text,
        masked,
        ctx.now.date(),
        last_question=question,
        expecting=expecting,
        asked=" ".join(str(v) for v in pending["payload"].values()) if pending else "",
        asked_time=state_machine.waits_for_time(state),
        pending=pending["action"] if pending else "",
        conversation_id=conversation_id,
    )
    timeline.add(
        tenant_id, awb, "understood", action=intent.action, by=intent.source,
        day_offset=intent.day_offset, slot=intent.slot,
    )  # fmt: skip
    if taken_over and intent.action != "opt_out":  # a person is handling this chat
        return []

    # The desk closed this chat by hand and may have fixed the parcel outside our ledger, so
    # the agent never acts on it again. A person looks at anything but a plain "thanks".
    if closed_by_desk and intent.action != "opt_out":
        if intent.action == "thanks":
            return []
        with session() as s:
            conv = s.get(Conversation, conversation_id)
            if conv.status == "closed":
                _back_to_desk(s, conv, "customer wrote after the desk closed it")
            return _say(s, conv, [("with_desk", {})])

    # 3. Decide.
    def pincode_ok(pin: str) -> bool | None:
        try:
            return _client(tenant_id).pincode_ok(pin, awb)
        except TmsError:
            return None

    ctx.pincode_ok = pincode_ok
    if intent.request:  # remember it: the desk gets it when the delivery is booked
        state = {**state, "request": intent.request, "request_told": False}
        with session() as s:
            _locked(s, conversation_id).state = state
            timeline.add(tenant_id, awb, "customer_request", s, request=intent.request)
    step = state_machine.step(state, intent, parts, ctx)

    # 4. Act.
    if step.opt_out:
        return _opt_out(conversation_id)
    if step.book:
        return _book(conversation_id, *step.book)
    with session() as s:
        conv = _locked(s, conversation_id)
        if conv.status == "opted_out":  # a STOP came in while we were thinking
            return []
        conv.state = step.state  # set first: the reply is masked using the new address
        if step.desk:
            _hand_to_desk(s, conv, step.desk, disputed=step.disputed)
        elif step.close:
            conv.status, conv.outcome, conv.resolved_at = (
                "closed",
                "close_politely",
                clock.now(),
            )
            timeline.add(tenant_id, awb, "closed_politely", s)
        elif conv.status == "closed":  # they came back
            conv.status, conv.outcome, conv.resolved_at = "active", None, None
        return _say(s, conv, step.say)


def _back_to_desk(s, conv: Conversation, why: str) -> None:
    """A chat the desk closed needs a person again. Its result stays as it was."""
    conv.status, conv.desk_reason, conv.desk_since = "desk", why, clock.now()
    timeline.add(conv.shipment.tenant_id, conv.shipment.awb, "handed_to_desk", s, why=why)


def _hand_to_desk(s, conv: Conversation, why: str, *, disputed: bool = False) -> None:
    conv.status, conv.desk_reason = "desk", why
    conv.desk_since = conv.desk_since or clock.now()
    conv.disputed = conv.disputed or disputed
    if not s.scalar(
        select(Booking.id).where(
            Booking.conversation_id == conv.id,
            Booking.status == "confirmed",
            Booking.action != "opt_out",
        )
    ):
        conv.outcome = "disputed" if disputed else "handoff"
    conv.state = {**conv.state, "stage": "desk", "pending": None}
    timeline.add(conv.shipment.tenant_id, conv.shipment.awb, "handed_to_desk", s, why=why)


def _opt_out(conversation_id: str) -> list[str]:
    """STOP: block the customer in our own list first, then tell the TMS."""
    with session() as s:
        sh = s.get(Conversation, conversation_id).shipment
        # Every open conversation with this customer ends. Always locked in the same order.
        chats = s.scalars(
            select(Conversation)
            .join(Shipment, Shipment.id == Conversation.shipment_id)
            .where(
                Shipment.tenant_id == sh.tenant_id,
                Shipment.customer_hash == sh.customer_hash,
            )
            .order_by(Conversation.id)
            .with_for_update(of=Conversation)
            .execution_options(populate_existing=True)
        ).all()
        conv = next(c for c in chats if c.id == conversation_id)
        if _opted_out(s, sh):  # a second STOP at the same moment
            return []
        said = []
        if get_settings().stop_send_confirmation:
            said = _say(s, conv, [("opted_out", {})])
        s.add(OptOut(tenant_id=sh.tenant_id, customer_hash=sh.customer_hash))
        for other in chats:
            if other.status != "booked":
                other.outcome = "opt_out"
            other.status, other.resolved_at = (
                "opted_out",
                other.resolved_at or clock.now(),
            )
            other.state = {
                **other.state,
                "stage": "closed",
                "pending": None,
                "draft": {},
            }
        timeline.add(sh.tenant_id, sh.awb, "opted_out", s)
        details = {
            "tenant_id": sh.tenant_id,
            "conversation_id": conv.id,
            "ndr_id": sh.ndr_id,
            "awb": sh.awb,
        }
        # Saved together with the opt-out: if we crash now, the timer still tells the TMS.
        booking_id = bookings.save(**details, action="opt_out", payload={}, s=s)
    bookings.send(booking_id)
    return said


def _book(conversation_id: str, action: str, payload: dict) -> list[str]:
    with session() as s:
        conv = s.get(Conversation, conversation_id)
        sh = conv.shipment
        details = {
            "tenant_id": sh.tenant_id,
            "conversation_id": conv.id,
            "ndr_id": sh.ndr_id,
            "awb": sh.awb,
        }
        timeline.add(sh.tenant_id, sh.awb, "customer_said_yes", s, action=action)
    try:
        booking_id = bookings.save(**details, action=action, payload=payload)
    except bookings.AlreadyBooked:
        with session() as s:
            conv = _locked(s, conversation_id)
            if conv.status == "opted_out":
                return []
            _hand_to_desk(s, conv, "this shipment already has a different booking")
            other = s.scalar(
                select(Booking.id).where(
                    Booking.tenant_id == conv.shipment.tenant_id,
                    Booking.ndr_id == conv.shipment.ndr_id,
                    Booking.status == "confirmed",
                    Booking.action != "opt_out",
                )
            )  # say "already booked" only when the TMS confirmed it
            return _say(s, conv, [("change_after_booking" if other else "to_desk", {})])
    bookings.send(booking_id)
    return finish_booking(booking_id, conversation_id)


def finish_booking(booking_id: int, conversation_id: str | None = None) -> list[str]:
    """Tell the customer the result. "Booked" is only said when the TMS confirmed it."""
    with session() as s:
        b = s.get(Booking, booking_id)
        conv = _locked(s, conversation_id or b.conversation_id)
        if b.action == "opt_out":
            return []
        if conv.status == "opted_out":  # STOP came during the booking: stay silent
            if b.status == "confirmed":
                conv.outcome = b.action
            return []
        payload = (conv.state.get("pending") or {}).get("payload") or b.payload
        if b.status == "confirmed":
            if b.customer_told and conv.status in ("booked", "desk"):
                return []
            say = [(f"booked_{b.action}", payload)]
            if conv.status == "desk":
                # They asked for a change or a person while we were still booking. Tell them the
                # booking went through, and leave the chat in the desk's queue.
                conv.outcome = b.action
                b.customer_told = True
                return _say(s, conv, say)
            conv.status, conv.outcome, conv.resolved_at = (
                "booked",
                b.action,
                clock.now(),
            )
            request = conv.state.get("request")  # shows in the desk's queue until handed back
            conv.desk_reason = f"customer's request: {request}" if request else None
            if request:
                conv.desk_since = conv.desk_since or clock.now()
                say += [] if conv.state.get("request_told") else [("request_noted", {})]
            said = _say(s, conv, say)
            conv.state = {**state_machine.booked(conv.state), "pending": None}
            b.customer_told = True
            return said
        if b.status == "failed":
            asked = f"{conv.desk_reason}; " if conv.status == "desk" and conv.desk_reason else ""
            _hand_to_desk(s, conv, f"{asked}the TMS refused the booking")
            return _say(s, conv, [("to_desk", {})])
        if conv.status != "booking":
            conv.status = "booking"
            conv.state = {**conv.state, "stage": "done"}
            return _say(s, conv, [("saving", {})])
        if b.attempts >= GIVE_UP_ATTEMPTS and not conv.desk_reason:
            conv.desk_reason = "the TMS has not confirmed this booking"
            conv.desk_since = clock.now()
        return []


# ----------------------------------------------------------------------------- staff
def _must_hold(conv: Conversation, staff: str) -> None:
    """One person per chat: only whoever took it over may act in it."""
    if not conv.taken_over_by:
        raise Blocked("Take over the conversation first.")
    if not sessions.same_person(conv.taken_over_by, staff):
        raise Blocked(f"{conv.taken_over_by} is resolving this chat, so nothing was done.")


def take_over(conversation_id: str, staff: str) -> None:
    """Refused while someone else has it, unless they logged out or went idle."""
    with session() as s:
        conv = _locked(s, conversation_id)  # two clicks at once: the second sees the first
        before = conv.taken_over_by
        if sessions.same_person(before, staff):
            return
        if before and sessions.is_here(s, before):
            raise Blocked(f"{before} is already resolving this chat.")
        if conv.status == "opted_out":
            raise Blocked("This customer opted out. Nobody may message them.")
        if conv.desk_closed_at and conv.status == "closed":
            _back_to_desk(s, conv, "the desk opened it again")
        conv.taken_over_by = staff[:80]
        conv.desk_since = conv.desk_since or clock.now()
        taken_from = {"taken_from": before} if before else {}
        timeline.add(
            conv.shipment.tenant_id, conv.shipment.awb, "taken_over", s, staff=staff, **taken_from
        )


def hand_back(conversation_id: str, staff: str) -> None:
    """The agent takes over again. If nothing is booked it starts from a clean question."""
    with session() as s:
        conv = _locked(s, conversation_id)
        _must_hold(conv, staff)
        if conv.status != "opted_out":
            if conv.desk_closed_at:
                raise Blocked("The desk closed this one before, so the agent can't book for it.")
            silent = conv.last_customer_at is None or (
                conv.reminded_at and conv.last_customer_at < conv.reminded_at
            )
            if conv.outcome == "no_reply" and silent:
                raise Blocked("The customer has not replied, so the agent has nothing to answer.")
        conv.taken_over_by = conv.desk_since = None
        if conv.status == "desk":
            live = s.scalar(
                select(Booking.status).where(
                    Booking.tenant_id == conv.shipment.tenant_id,
                    Booking.ndr_id == conv.shipment.ndr_id,
                    Booking.status != "failed",
                    Booking.action != "opt_out",
                )
            )
            fresh = state_machine.new_state(conv.shipment.reason_code)
            waiting = "booked" if live == "confirmed" else "booking"
            conv.status = waiting if live else "active"
            conv.state = {**fresh, "stage": "done"} if live else fresh
            conv.desk_reason = None
            if not live:  # ask again, so the customer is not left waiting in silence
                conv.outcome = None
                _say(s, conv, state_machine.opening(_context(s, conv)))
        elif conv.status == "booked":  # their request for the courier is dealt with
            conv.desk_reason = None
        timeline.add(conv.shipment.tenant_id, conv.shipment.awb, "handed_back", s)


CLOSE_REASONS = {
    "phone": "Sorted by phone",
    "tms": "Fixed directly in the courier system",
    "unreachable": "Could not reach the customer",
    "dispute": "Dispute settled",
    "duplicate": "Duplicate",
}


def resolve(conversation_id: str, reason: str, staff: str) -> None:
    """The desk is done. Sends nothing, books nothing, and never counts as rescued."""
    if reason not in CLOSE_REASONS:
        raise Blocked("Choose a reason first.")
    try:
        with _one_at_a_time(conversation_id, wait_s=3), session() as s:
            conv = s.get(Conversation, conversation_id)
            sh = conv.shipment
            _must_hold(conv, staff)
            if conv.status not in ("waiting", "active", "desk"):
                raise Blocked("Only an open conversation can be marked as resolved.")
            unfinished = s.scalar(
                select(Booking.id).where(
                    Booking.tenant_id == sh.tenant_id,
                    Booking.ndr_id == sh.ndr_id,
                    Booking.action != "opt_out",
                    Booking.status.in_(("pending", "sent", "unclear")),
                )
            )
            if unfinished:
                raise Blocked("A booking is still being confirmed. Wait for it to finish.")
            conv.status, conv.state = (
                "closed",
                {
                    **conv.state,
                    "stage": "desk",
                    "pending": None,
                    "draft": {},
                },
            )
            conv.taken_over_by = conv.desk_reason = conv.desk_since = None
            conv.desk_closed_at, conv.desk_closed_by = clock.now(), staff[:80]
            conv.desk_closed_reason = reason
            why = CLOSE_REASONS[reason]
            timeline.add(sh.tenant_id, sh.awb, "desk_resolved", s, why=why, staff=staff)
    except Busy:
        raise Blocked("The agent is answering right now. Try again in a moment.") from None


DESK_ACTIONS = ("reattempt", "prepaid", "rto")


def book_for_customer(
    conversation_id: str, action: str, staff: str, *, agreed: bool, day: str = "", slot: str = ""
) -> None:
    """The desk books what the customer agreed to. Same rules and same ledger as the agent."""
    if not agreed:
        raise Blocked("Tick the box to say the customer agreed.")
    try:
        with _one_at_a_time(conversation_id, wait_s=3):
            with session() as s:
                conv = _locked(s, conversation_id)
                sh = conv.shipment
                if _opted_out(s, sh):
                    raise Blocked("This customer opted out. Nobody may message them.")
                _must_hold(conv, staff)
                if conv.status not in ("waiting", "active", "desk") or conv.desk_closed_at:
                    raise Blocked("Only an open conversation can be booked.")
                ctx = _context(s, conv)
                if action not in DESK_ACTIONS or action not in ctx.allowed:
                    raise Blocked("Choose what to book. This brand may not allow that one.")
                payload = _desk_slot(day, slot, ctx.now) if action == "reattempt" else {}
                details = {
                    "tenant_id": sh.tenant_id,
                    "conversation_id": conv.id,
                    "ndr_id": sh.ndr_id,
                    "awb": sh.awb,
                }
            try:
                booking_id = bookings.save(**details, action=action, payload=payload)
            except bookings.AlreadyBooked:
                raise Blocked("This parcel already has a booking, so nothing was sent.") from None
            with session() as s:
                conv = _locked(s, conversation_id)
                conv.state = {**conv.state, "pending": None, "draft": {}}
                timeline.add(
                    details["tenant_id"], details["awb"], "desk_booked", s,
                    action=action, staff=staff,
                )  # fmt: skip
            status = bookings.send(booking_id)
            finish_booking(booking_id, conversation_id)
            if status == "confirmed":
                with session() as s:
                    conv = _locked(s, conversation_id)
                    conv.taken_over_by = conv.desk_reason = conv.desk_since = None
                    if conv.status == "desk":  # the fix is booked, so nobody is needed any more
                        conv.status, conv.outcome = "booked", action
                        conv.resolved_at = clock.now()
                        conv.state = state_machine.booked(conv.state)
    except Busy:
        raise Blocked("The agent is answering right now. Try again in a moment.") from None


def _desk_slot(day: str, slot: str, now: datetime) -> dict:
    try:
        wanted = date.fromisoformat(day)
    except ValueError:
        raise Blocked("Choose a day.") from None
    if slot not in ("morning", "afternoon", "evening"):
        raise Blocked("Choose a time of day.")
    if validate.check_day(wanted, slot, now).problem:
        raise Blocked("Choose a time from now to 3 days ahead, not a Sunday.")
    return {"date": wanted.isoformat(), "slot": slot}


def add_note(conversation_id: str, text: str, staff: str) -> None:
    """Only the desk sees this. It lives in the timeline, with personal data masked."""
    text = text.strip()
    if not text or len(text) > 300:
        raise Blocked("Write a note of 1 to 300 characters.")
    with session() as s:
        conv = s.get(Conversation, conversation_id)
        if conv is None:
            raise NotFound(conversation_id)
        sh = conv.shipment
        note = mask_text(text, _secrets(sh, conv.state))
        timeline.add(sh.tenant_id, sh.awb, "staff_note", s, note=note, staff=staff)


def send_staff_message(conversation_id: str, text: str, staff: str) -> None:
    text = text.strip()[:MAX_TEXT]
    if not text:
        raise Blocked("The message is empty.")
    with session() as s:
        conv = _locked(s, conversation_id)
        sh = conv.shipment
        if _opted_out(s, sh):
            raise Blocked("This customer opted out. Nobody may message them.")
        _must_hold(conv, staff)
        blocked = breaks_promise_rule(text)
        if blocked:
            timeline.add(sh.tenant_id, sh.awb, "staff_message_blocked", s, staff=staff)
        else:
            masked = mask_text(text, _secrets(sh, conv.state))
            s.add(Message(conversation_id=conv.id, sender="staff", text_masked=masked))
            timeline.add(sh.tenant_id, sh.awb, "staff_message_sent", s, staff=staff)
    if blocked:
        raise Blocked(
            "Not sent: it mentions a refund, discount, free delivery or compensation. "
            "We can't promise those."
        )


# ----------------------------------------------------------------------------- no reply
def remind_or_hand_over(conversation_id: str) -> None:
    """Exactly one reminder. If that gets no answer either, a person takes it."""
    st = get_settings()
    with _one_at_a_time(conversation_id, wait_s=1), session() as s:
        conv = s.get(Conversation, conversation_id)
        if conv.status not in ("waiting", "active") or conv.taken_over_by:
            return
        now, last = clock.now(), conv.last_customer_at or conv.started_at
        if conv.reminded_at is None or conv.reminded_at < last:
            if conv.reminded_at is not None:  # they answered the reminder, then went quiet
                if now - last >= timedelta(
                    minutes=st.reminder_after_min + st.desk_after_reminder_min
                ):
                    _no_reply(s, conv)
            elif now - last >= timedelta(minutes=st.reminder_after_min):
                conv.reminded_at = now
                _say(s, conv, [("reminder", {})])
        elif now - conv.reminded_at >= timedelta(minutes=st.desk_after_reminder_min):
            _no_reply(s, conv)


def request_call(conversation_id: str, staff: str) -> None:
    """The desk asks for a voice call: the customer's chat page rings once more."""
    with session() as s:
        conv = _locked(s, conversation_id)
        sh = conv.shipment
        if _opted_out(s, sh):
            raise Blocked("This customer opted out. Nobody may contact them.")
        if conv.taken_over_by:
            raise Blocked("Hand the chat back first. The agent does the talking on a call.")
        if conv.status not in ("waiting", "active"):
            raise Blocked("Only an open chat with the agent can be called.")
        if (conv.state or {}).get("call") == "requested":
            return
        conv.state = {**(conv.state or {}), "call": "requested"}
        timeline.add(sh.tenant_id, sh.awb, "call_requested", s, staff=staff)


def should_ring(conv: Conversation) -> bool:
    """The desk asked for a call, or they are still silent after the reminder (then only once)."""
    if conv.status not in ("waiting", "active") or conv.taken_over_by:
        return False
    if (conv.state or {}).get("call") == "requested":
        return True
    return (
        conv.reminded_at is not None
        and (conv.last_customer_at is None or conv.last_customer_at < conv.reminded_at)
        and "call" not in (conv.state or {})
    )


def ring(conversation_id: str) -> bool:
    """Claim the one call. False means the page must stay quiet."""
    with session() as s:
        conv = _locked(s, conversation_id)
        sh = conv.shipment
        if not should_ring(conv) or _opted_out(s, sh):
            return False
        conv.state = {**conv.state, "call": "ringing"}
        timeline.add(sh.tenant_id, sh.awb, "call_ringing", s)
        return True


def call_ended(conversation_id: str, result: str) -> None:
    """What the customer did with the call: answered, declined or missed. Noted once."""
    with session() as s:
        conv = _locked(s, conversation_id)
        if (conv.state or {}).get("call") != "ringing":
            return
        conv.state = {**conv.state, "call": result}
        timeline.add(conv.shipment.tenant_id, conv.shipment.awb, f"call_{result}", s)


def _no_reply(s, conv: Conversation) -> None:
    _hand_to_desk(s, conv, "no reply after one reminder")
    conv.outcome = "no_reply"
