"""The desk's console: list, one conversation, takeover, brand settings."""

import csv
import io
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response

from app import clock, db, service
from app.config import get_settings
from app.domain import LANGS, SHIPMENT_ACTIONS
from app.ledger.models import Conversation
from app.web import history, queries, sessions
from app.web import receipt as receipts
from app.web.auth import (
    SECURITY_HEADERS,
    WINDOW_HEADERS,
    FormBody,
    LoggedIn,
    Staff,
    StaffPost,
    first,
    render,
    templates,
)
from app.web.queries import Filters
from app.web.saved_replies import SAVED_REPLIES

router = APIRouter(prefix="/console")

STATUSES = {
    "waiting": "Waiting for reply",
    "active": "Talking",
    "booking": "Booking",
    "booked": "Booked",
    "desk": "Needs a human",
    "closed": "Closed",
    "opted_out": "Opted out",
}
REASONS = {
    "CUSTOMER_NOT_REACHABLE": "Not reachable",
    "ADDRESS_ISSUE": "Address issue",
    "FUTURE_DELIVERY_REQUESTED": "Wants a later day",
    "CUSTOMER_REFUSED": "Refused",
    "COD_NOT_READY": "Cash not ready",
}
OUTCOMES = {
    "reattempt": "New delivery slot",
    "address_update": "Address correction",
    "prepaid": "Online payment",
    "rto": "Return to seller",
    "opt_out": "Opted out",
    "close_politely": "Closed politely",
    "no_reply": "No reply",
    "handoff": "Passed to the desk",
    "disputed": "Disputed",
}
LANGUAGES = {"en": "English", "hinglish": "Hinglish", "hi": "Hindi", "ta": "Tamil"}

# The timeline is stored masked. This is a second guard: these never reach the page.
HIDDEN_DETAILS = {
    "address", "address_line", "api_key", "customer_name", "landmark", "line1", "line2",
    "name", "payload", "phone", "pincode",
}  # fmt: skip


def details(detail: dict | None) -> list[tuple[str, str]]:
    return [
        (key, str(value))
        for key, value in (detail or {}).items()
        if key.lower() not in HIDDEN_DETAILS
        and isinstance(value, str | int | float)
        and value != ""
    ]


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    if seconds < 90 * 60:
        return f"{seconds / 60:.0f} min"
    if seconds < 48 * 3600:
        return f"{seconds / 3600:.1f} h"
    return f"{seconds / 86400:.1f} days"


DAYS = {"1": "Today", "7": "Last 7 days", "30": "Last 30 days"}
EVENTS = {
    "tms_call": "Asked the courier system",
    "ndr_received": "Failed delivery reported",
    "message_sent": "Message sent",
    "message_received": "Customer wrote",
    "call_requested": "Voice call asked for by the desk",
    "call_ringing": "Voice call rang on the chat page",
    "call_answered": "Voice call answered",
    "call_declined": "Voice call declined",
    "call_missed": "Voice call not answered",
    "understood": "Message understood",
    "customer_said_yes": "Customer said yes",
    "booking_saved": "Booking saved, not sent yet",
    "booking_sent": "Booking sent",
    "booking_confirmed": "Booking confirmed",
    "booking_unclear": "No clear answer yet",
    "booking_failed": "Booking refused",
    "read_back": "Checked the parcel in the courier system",
    "handed_to_desk": "Passed to the desk",
    "customer_request": "Request for the courier",
    "taken_over": "Taken over by staff",
    "handed_back": "Handed back to the agent",
    "staff_message_sent": "Staff message sent",
    "staff_message_blocked": "Staff message blocked",
    "staff_note": "Desk note",
    "desk_resolved": "Resolved by the desk",
    "desk_booked": "Booked by the desk for the customer",
}
LONG_WAIT_S = 2 * 60 * 60


def waited(since: datetime | None) -> float:
    return (clock.now() - since).total_seconds() if since else 0


def bookable_days() -> list[tuple[str, str]]:
    """Today to 3 days ahead in India, without Sundays."""
    days = [clock.today_ist() + timedelta(days=n) for n in range(4)]
    return [(d.isoformat(), d.strftime("%A %d %b")) for d in days if d.weekday() != 6]


templates.env.filters.update(details=details, duration=duration, waited=waited)
templates.env.globals.update(
    STATUSES=STATUSES,
    REASONS=REASONS,
    OUTCOMES=OUTCOMES,
    LANGUAGES=LANGUAGES,
    DAYS=DAYS,
    EVENTS=EVENTS,
    LONG_WAIT_S=LONG_WAIT_S,
    CLOSE_REASONS=service.CLOSE_REASONS,
    SAVED_REPLIES=SAVED_REPLIES,
    DESK_ACTIONS=service.DESK_ACTIONS,
    bookable_days=bookable_days,
    same_person=sessions.same_person,
)


# --- List ---------------------------------------------------------------------


def read_filters(
    status: str = "",
    reason: str = "",
    brand: str = "",
    language: str = "",
    city: str = "",
    awb: str = "",
    days: str = "",
    runs: str = "",
    page: str = "1",
) -> Filters:
    return Filters(
        status=status,
        reason=reason,
        brand=brand,
        language=language,
        city=city,
        awb=awb.strip(),
        days=days if days in DAYS else "",
        test_runs=runs == "test",
        page=min(max(int(page), 1), 10_000) if page.isdecimal() else 1,
    )


ListFilters = Annotated[Filters, Depends(read_filters)]


def _query_string(f: Filters, **changes) -> str:
    values = {
        "status": f.status,
        "reason": f.reason,
        "brand": f.brand,
        "language": f.language,
        "city": f.city,
        "awb": f.awb,
        "days": f.days,
        "runs": "test" if f.test_runs else "",
        "page": f.page if f.page > 1 else "",
    } | changes
    return urlencode({k: v for k, v in values.items() if v})


def _list_view(s, f: Filters) -> dict:
    rows, total = queries.conversation_page(s, f)
    queue, queue_total = queries.desk_queue(s, f.test_runs)
    return {
        "f": f,
        "rows": rows,
        "total": total,
        "pages": max(1, -(-total // queries.PAGE_SIZE)),
        "queue": queue,
        "queue_total": queue_total,
        "held_total": queries.held_total(s, f.test_runs),
        "m": queries.metrics(s, f),
        "about": [{**REASONS, **LANGUAGES, **DAYS}.get(value, value) for value in f.about],
        "version": queries.list_version(s),
        "link": lambda **changes: "/console?" + _query_string(f, **changes),
        "live_query": _query_string(f),
    }


@router.get("")
def list_page(
    request: Request,
    f: ListFilters,
    staff: LoggedIn,
) -> Response:
    with db.session() as s:
        view = _list_view(s, f)
        choices = queries.filter_choices(s, f.test_runs)
    return render(request, "console_list.html", staff=staff, choices=choices, **view)


@router.get("/live")
def list_live(
    request: Request,
    f: ListFilters,
    staff: LoggedIn,
    v: str = "",
) -> Response:
    with db.session() as s:
        if v == queries.list_version(s):
            return Response(status_code=204, headers=SECURITY_HEADERS)
        view = _list_view(s, f)
    return render(request, "_list_live.html", staff=staff, oob=True, **view)


MAX_EXPORT = 5000


def _cell(value) -> str:
    """Stop a spreadsheet from running text that looks like a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/export.csv")
def export(f: ListFilters, staff: LoggedIn) -> Response:
    """The filtered list for a spreadsheet. No names, phones, addresses, messages or notes."""
    with db.session() as s:
        rows = queries.export_rows(s, f, MAX_EXPORT)
    out = io.StringIO()
    sheet = csv.writer(out)
    sheet.writerow(
        ["AWB", "Status", "Result", "Reason", "Brand", "City", "Language", "Failed attempts"]
        + ["Started (India time)", "Resolved (India time)", "Closed by desk"]
    )
    for c in rows:
        times = [
            t.astimezone(clock.IST).strftime("%Y-%m-%d %H:%M") if t else ""
            for t in (c.started_at, c.resolved_at)
        ]
        cells = [
            c.shipment.awb,
            STATUSES.get(c.status, c.status),
            OUTCOMES.get(c.outcome, c.outcome),
            REASONS.get(c.shipment.reason_code, c.shipment.reason_code),
            c.shipment.brand,
            c.shipment.city,
            LANGUAGES.get(c.language, c.language),
            c.shipment.attempt_no,
            *times,
            service.CLOSE_REASONS.get(c.desk_closed_reason),
        ]
        sheet.writerow([_cell(x) for x in cells])
    name = f"rescue-desk-{clock.today_ist().isoformat()}.csv"
    return Response(
        "\ufeff" + out.getvalue(),  # the mark makes Excel read Hindi and Tamil correctly
        media_type="text/csv; charset=utf-8",
        headers={**SECURITY_HEADERS, "Content-Disposition": f'attachment; filename="{name}"'},
    )


# --- Chats handled by people ---------------------------------------------------


ENDINGS = {"resolved": "Resolved", "open": "Still open", "opted_out": "Opted out"}


@router.get("/history")
def history_page(
    request: Request, staff: LoggedIn, days: str = "", person: str = "", ended: str = ""
) -> Response:
    days = days if days in DAYS else ""
    with db.session() as s:
        everything = history.handled(s)
        rows = history.handled(s, days, person) if days or person else everything
        people = sorted({name for row in everything for name in row.staff})
        shown = [row for row in rows if not ended or row.state == ended]
    return render(
        request,
        "history.html",
        staff=staff,
        t=history.totals(rows),
        rows=shown[: history.SHOWN],
        total=len(shown),
        people=people,
        days=days,
        person=person,
        ended=ended,
        ENDINGS=ENDINGS,
    )


# --- One conversation -----------------------------------------------------------


def _load(s, conversation_id: str) -> Conversation:
    conversation = s.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "No such conversation.")
    return conversation


def _holder_away(s, c: Conversation) -> bool:
    """Whoever took it over logged out or went idle, so a colleague may take it from them."""
    return bool(c.taken_over_by) and not sessions.is_here(s, c.taken_over_by)


def _version(s, c: Conversation) -> str:
    return f"{queries.conversation_version(s, c)}-{int(_holder_away(s, c))}"


def _in_charge(c: Conversation, away: bool) -> str:
    """The message box is redrawn only when this changes."""
    return f"{c.taken_over_by or ''}|{c.status == 'opted_out'}|{away}"


def _conversation_view(s, conversation_id: str) -> dict:
    c = _load(s, conversation_id)
    away = _holder_away(s, c)
    messages = queries.messages(s, c.id)
    events = queries.timeline(s, c.shipment)
    bookings = queries.bookings(s, c.id)
    return {
        "c": c,
        "messages": messages,
        "events": events,
        "bookings": bookings,
        "receipt": receipts.build(c, messages, events, bookings),
        "version": _version(s, c),
        "away": away,
        "in_charge": _in_charge(c, away),
        # Whoever opens it can write as the customer, so only on a test site, never a real one.
        "customer_page": get_settings().eval_hooks_enabled,
    }


def _conversation_update(
    request: Request,
    staff: Staff,
    conversation_id: str,
    error: str = "",
    draft: str = "",
) -> Response:
    """Fresh copies of every part of the page, sent back after a staff action."""
    with db.session() as s:
        view = _conversation_view(s, conversation_id)
    return render(
        request,
        "_conversation_live.html",
        staff=staff,
        oob=True,
        with_composer=True,
        error=error,
        draft=draft,
        **view,
    )


@router.get("/c/{conversation_id}")
def open_conversation(request: Request, conversation_id: str, staff: LoggedIn) -> Response:
    return conversation_page(request, conversation_id, staff)


def conversation_page(request, conversation_id, staff, *, windowed: bool = False) -> Response:
    with db.session() as s:
        if s.get(Conversation, conversation_id) is None:
            return render(request, "not_found.html", 404)
        view = _conversation_view(s, conversation_id)
    return render(
        request, "conversation.html", staff=staff, error="", draft="", windowed=windowed, **view
    )


@router.get("/c/{conversation_id}/window")
def conversation_window(request: Request, conversation_id: str, staff: LoggedIn) -> Response:
    """The same chat without the menu, for a window on top of the console or a pop-out."""
    answer = conversation_page(request, conversation_id, staff, windowed=True)
    answer.headers.update(WINDOW_HEADERS)
    return answer


@router.get("/c/{conversation_id}/live")
def conversation_live(
    request: Request,
    conversation_id: str,
    staff: LoggedIn,
    v: str = "",
    by: str = "",
) -> Response:
    with db.session() as s:
        c = _load(s, conversation_id)
        if v == _version(s, c):
            return Response(status_code=204, headers=SECURITY_HEADERS)
        view = _conversation_view(s, conversation_id)
    # The message box is replaced only when who is in charge changed, so a half-written
    # message is never lost.
    return render(
        request,
        "_conversation_live.html",
        staff=staff,
        oob=True,
        with_composer=by != view["in_charge"],
        error="",
        draft="",
        **view,
    )


@router.post("/c/{conversation_id}/take-over")
def take_over(request: Request, conversation_id: str, staff: StaffPost) -> Response:
    return _staff_action(
        request,
        staff,
        conversation_id,
        lambda: service.take_over(conversation_id, staff.name),
    )


@router.post("/c/{conversation_id}/call")
def call_customer(request: Request, conversation_id: str, staff: StaffPost) -> Response:
    return _staff_action(
        request, staff, conversation_id, lambda: service.request_call(conversation_id, staff.name)
    )


@router.post("/c/{conversation_id}/hand-back")
def hand_back(request: Request, conversation_id: str, staff: StaffPost) -> Response:
    return _staff_action(
        request, staff, conversation_id, lambda: service.hand_back(conversation_id, staff.name)
    )


@router.post("/c/{conversation_id}/resolve")
def resolve(request: Request, conversation_id: str, staff: StaffPost, form: FormBody) -> Response:
    reason = first(form, "reason")
    return _staff_action(
        request,
        staff,
        conversation_id,
        lambda: service.resolve(conversation_id, reason, staff.name),
    )


@router.post("/c/{conversation_id}/book")
def book(request: Request, conversation_id: str, staff: StaffPost, form: FormBody) -> Response:
    return _staff_action(
        request,
        staff,
        conversation_id,
        lambda: service.book_for_customer(
            conversation_id,
            first(form, "action"),
            staff.name,
            agreed=first(form, "agreed") == "yes",
            day=first(form, "day"),
            slot=first(form, "slot"),
        ),
    )


@router.post("/c/{conversation_id}/notes")
def add_note(request: Request, conversation_id: str, staff: StaffPost, form: FormBody) -> Response:
    """Sends back only the timeline and the note box, so a half-written message stays put."""
    text, error = first(form, "note"), ""
    with db.session() as s:
        _load(s, conversation_id)
    try:
        service.add_note(conversation_id, text, staff.name)
        text = ""
    except service.Blocked as blocked:
        error = blocked.reason
    with db.session() as s:
        view = _conversation_view(s, conversation_id)
    return render(
        request, "_notes.html", staff=staff, oob=True, note=text, note_error=error, **view
    )


@router.post("/c/{conversation_id}/messages")
def staff_message(
    request: Request,
    conversation_id: str,
    staff: StaffPost,
    form: FormBody,
) -> Response:
    text = first(form, "text")
    if not text or len(text) > 1000:
        return _conversation_update(
            request,
            staff,
            conversation_id,
            "Write between 1 and 1,000 characters.",
            text,
        )
    return _staff_action(
        request,
        staff,
        conversation_id,
        lambda: service.send_staff_message(conversation_id, text, staff.name),
        draft=text,
    )


def _staff_action(request, staff, conversation_id, action, draft: str = "") -> Response:
    with db.session() as s:
        _load(s, conversation_id)
    try:
        action()
    except service.Blocked as blocked:
        return _conversation_update(request, staff, conversation_id, blocked.reason, draft)
    return _conversation_update(request, staff, conversation_id)


# --- Login settings -----------------------------------------------------------


@router.post("/stay")
def stay_logged_in(staff: StaffPost) -> Response:
    """The page calls this while someone types, so writing a long message counts as activity."""
    return Response(status_code=204, headers=SECURITY_HEADERS)


def _settings_page(request, staff, values, status=200, error="", saved=False) -> Response:
    with db.session() as s:
        changes = sessions.recent_changes(s)
    return render(
        request,
        "settings.html",
        status,
        staff=staff,
        values=values,
        ranges=sessions.RANGES,
        changes=changes,
        error=error,
        saved=saved,
    )


@router.get("/settings")
def settings_page(request: Request, staff: LoggedIn, saved: str = "") -> Response:
    with db.session() as s:
        values = asdict(sessions.limits(s))
    return _settings_page(request, staff, values, saved=saved == "yes")


@router.post("/settings")
def save_settings(request: Request, staff: StaffPost, form: FormBody) -> Response:
    values = {name: first(form, name) for name in sessions.RANGES}
    for name, (low, high) in sessions.RANGES.items():
        raw = values[name]
        if not (raw.isascii() and raw.isdigit() and low <= int(raw[:6]) <= high):
            error = f"{name.replace('_', ' ').capitalize()} must be from {low} to {high}."
            return _settings_page(request, staff, values, 400, error)
    with db.session() as s:
        new = sessions.Limits(**{name: int(raw) for name, raw in values.items()})
        sessions.save_limits(s, new, staff.name)
    return RedirectResponse("/console/settings?saved=yes", 303)


# --- Brand settings ----------------------------------------------------------------


def _brand_view(brand: str, saved) -> dict:
    """An empty list in the database means "not limited yet", so everything shows ticked."""
    return {
        "name": brand,
        "tone": saved.tone if saved else "friendly",
        "actions": (saved and saved.allowed_actions) or list(SHIPMENT_ACTIONS),
        "languages": (saved and saved.languages) or list(LANGS),
    }


@router.get("/brands")
def brands_page(request: Request, staff: LoggedIn) -> Response:
    with db.session() as s:
        saved = queries.brand_settings(s)
        brands = [_brand_view(name, saved.get(name)) for name in queries.brand_names(s)]
    return render(request, "brands.html", staff=staff, brands=brands, all_actions=SHIPMENT_ACTIONS)


@router.post("/brands")
def save_brand(
    request: Request,
    staff: StaffPost,
    form: FormBody,
) -> Response:
    name, tone = first(form, "brand"), first(form, "tone")
    actions = [a for a in SHIPMENT_ACTIONS if a in form.get("actions", [])]
    languages = [x for x in LANGS if x in form.get("languages", [])]
    error = ""
    if tone not in ("friendly", "formal"):
        error = "Choose a tone."
    elif not actions or not languages:
        error = "Tick at least one action and one language."
    with db.session() as s:
        if name not in queries.brand_names(s):
            raise HTTPException(404, "No such brand.")
        if not error:
            queries.save_brand(s, name, tone, actions, languages)
    return render(
        request,
        "_brand_form.html",
        staff=staff,
        b={"name": name, "tone": tone, "actions": actions, "languages": languages},
        all_actions=SHIPMENT_ACTIONS,
        error=error,
        saved=not error,
    )
