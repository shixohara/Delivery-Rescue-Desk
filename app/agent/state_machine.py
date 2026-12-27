"""Decides what to do next in a conversation. Plain code: no network, no database.

Stages: open (finding out what they want) -> confirming (read back, waiting for a yes)
-> done (booked). Side exits: desk (a person takes it) and closed (ended politely).
"""

import copy
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app.agent import replies
from app.agent.address import (
    AddressParts,
    correct_number,
    join_street,
    looks_like_line,
    replace_number,
)
from app.agent.validate import MAX_DAYS_AHEAD, SLOT_ENDS, check_day
from app.domain import SHIPMENT_ACTIONS, Intent, Lang

OFF_TOPIC_TRIES = 3
AGAIN_TRIES = 3  # times we repeat a question for someone who asks us to
UNCLEAR_TRIES = 1  # ask once more; still confusing, a person decides
ADDRESS_FIELDS = ("line1", "landmark", "pincode")


@dataclass
class Context:
    """Facts about this shipment that the decisions need."""

    reason: str
    brand: str
    item: str
    lang: Lang
    now: datetime  # India time
    amount: int = 0  # cash to pay on delivery; 0 when there is none or we don't know
    booked: bool = True  # after a yes: has the TMS confirmed it yet?
    allowed: tuple[str, ...] = SHIPMENT_ACTIONS
    # Asks the TMS about a pincode. True/False, or None when it could not answer.
    pincode_ok: Callable[[str], bool | None] = lambda _pin: None


@dataclass
class Step:
    """What should happen now."""

    state: dict
    say: list[tuple[str, dict]] = field(default_factory=list)  # (template, params)
    book: tuple[str, dict] | None = None  # (action, payload)
    opt_out: bool = False
    close: bool = False
    desk: str | None = None  # why a person is needed
    disputed: bool = False


def new_state(reason: str = "") -> dict:
    asked = list(ADDRESS_FIELDS) if reason == "ADDRESS_ISSUE" else []
    return {
        "stage": "open",
        "draft": {},
        "pending": None,
        "asked": asked,
        "off": 0,
        "unclear": 0,
    }


def last_open_day(today: date) -> date:
    day = today + timedelta(days=MAX_DAYS_AHEAD)
    return day - timedelta(days=1) if day.weekday() == 6 else day


def opening(ctx: Context) -> list[tuple[str, dict]]:
    key = f"open_{ctx.reason}"
    return [(key if key in replies.KEYS else "open_CUSTOMER_NOT_REACHABLE", {})]


def params(ctx: Context, extra: dict) -> dict:
    """Fill in dates and names in the customer's language."""
    today, out = ctx.now.date(), dict(extra)
    if "date" in out:
        out["day"] = replies.day_label(date.fromisoformat(out["date"]), today, ctx.lang)
    if out.get("slot"):
        out["slot"] = replies.slot_label(out["slot"], ctx.lang)
    if "missing" in out:
        out["missing"] = replies.parts_label(out["missing"], ctx.lang)
    out["last_day"] = replies.day_label(last_open_day(today), today, ctx.lang)
    return {**out, "brand": ctx.brand, "item": ctx.item, "amount": f"{ctx.amount:,}"}


def step(state: dict, intent: Intent, parts: AddressParts, ctx: Context) -> Step:
    """Decide, and when we end up at the very question we asked, ask it as a yes or no."""
    s = _step(state, intent, parts, ctx)
    if intent.request and not (s.book or s.opt_out or s.desk):
        s.state["request_told"] = True
        s.say.insert(0, ("request_noted", {}))
    asked_again = (
        state["stage"] == s.state["stage"] == "confirming"
        and s.state["pending"] == state["pending"]
        and s.book is None
        and not s.opt_out
        and intent.action not in ("off_topic", "question")  # they have their own reply
        and not intent.request
    )
    if not asked_again:
        return _stuck(s, state, intent)
    s.state["unclear"] = state["unclear"] + 1
    if s.state["unclear"] > UNCLEAR_TRIES:
        s.say = []
        return _to_desk(s, "no clear yes or no from the customer")
    # Keep the reason if they asked again for a day we can't do ("No Sundays").
    why = [x for x in s.say if x[0].startswith("bad_")] or [("not_a_clear_yes", {})]
    s.say = [*why, (s.state["pending"]["template"], s.state["pending"]["payload"])]
    return s


def _stuck(s: Step, before: dict, intent: Intent) -> Step:
    """Two answers in a row that told us nothing new: a person takes over, so we never guess."""
    told = ("off_topic", "discount", "thanks", "request")  # these have their own reply
    vague = intent.action not in told and not (intent.action == "question" and intent.about)
    now = s.state
    same = all(now[k] == before[k] for k in ("stage", "draft", "pending"))
    if (
        now["stage"] not in ("open", "confirming")
        or s.book
        or s.opt_out
        or intent.action == "unclear"
    ):
        return s
    if not (vague and same):
        return s
    now["unclear"] = before["unclear"] + 1
    if now["unclear"] > UNCLEAR_TRIES:
        s.say = []
        return _to_desk(s, "the chat is confusing: no new answer after we asked again")
    return s


def _step(state: dict, intent: Intent, parts: AddressParts, ctx: Context) -> Step:
    s = Step(copy.deepcopy(state))
    stage = s.state["stage"]

    if intent.action == "opt_out":
        s.opt_out = True
        return s
    if stage == "done":
        return _after_booking(s, intent, ctx)
    if stage == "desk":
        s.say.append(("with_desk", {}))
        return s
    if stage == "closed":  # they came back after a polite close
        s.state["stage"] = stage = "open"

    if intent.action not in ("off_topic", "unclear") and intent.about != "again":
        s.state["unclear"] = 0
    if intent.action == "dispute":
        s.disputed = True
        return _to_desk(s, "customer disputes the failed delivery", "disputed")
    if intent.action == "human":
        return _to_desk(s, "customer asked for a person")
    if intent.action == "abuse":
        s.state.update(stage="closed", pending=None)
        s.close = True
        s.say.append(("close_politely", {}))
        return s
    if stage == "confirming" and _is_yes(s.state["pending"], intent, ctx):
        return _book(s, ctx)
    line = s.state["draft"].get("line1")
    confirming_address = stage == "confirming" and s.state["pending"]["action"] == "address_update"
    if line and (confirming_address or parts.number_fix):
        fixed = correct_number(line, parts.numbers)
        if fixed and (parts.number_fix or not parts.line1):
            s.state["draft"]["line1"] = fixed
            return _address(s, AddressParts(), ctx)
    if confirming_address and parts.only_number:  # "The flat number is 12"
        s.state["draft"]["line1"] = replace_number(line, parts.only_number) or line
        return _address(s, AddressParts(), ctx)
    new_pin = parts.pincode and parts.pincode != s.state["draft"].get("pincode")
    if confirming_address and intent.action == "deny" and new_pin:  # "pin galat hai, 302012"
        return _address(s, parts, ctx)
    if (
        confirming_address
        and intent.action in ("deny", "unclear")
        and parts.line1
        and looks_like_line(parts.line1)
    ):  # "No, Flat 62/3, Lake Road": a new line straight away
        return _address(s, parts, ctx)
    draft = s.state["draft"]
    if (intent.not_slot and draft.get("slot")) or (intent.not_day and draft.get("date")):
        # "Not in the morning" after we offered the morning: forget it, and ask again.
        for name, ruled_out in (("slot", intent.not_slot), ("date", intent.not_day)):
            if ruled_out:
                draft.pop(name, None)
        return _reattempt(s, intent, ctx)

    if intent.action == "discount":
        _drop_pending(s)
        s.say.append(("no_promise", {}))
        return s
    if intent.action == "off_topic":
        s.state["off"] += 1
        if s.state["off"] > OFF_TOPIC_TRIES:
            return _to_desk(s, "off-topic too many times")
        s.say.append(("off_topic", {}))
        return _ask_again(s, ctx)
    if intent.action == "request":  # step() adds the reply about it
        return _ask_again(s, ctx)
    if intent.about == "again":  # they didn't hear or follow us: the same question once more
        s.state["again"] = s.state.get("again", 0) + 1
        if s.state["again"] > AGAIN_TRIES:
            return _to_desk(s, "customer could not follow the question")
        return _ask_again(s, ctx)
    if intent.action == "question":
        if intent.about == "pay" and not ctx.amount:
            return _to_desk(s, "customer asks what to pay")
        if intent.about:  # "can I return it later?": we have no answer, so repeat our question
            s.say.append((f"about_{intent.about}", {}))
        return _ask_again(s, ctx)
    if intent.action == "unclear":
        s.state["unclear"] += 1
        if s.state["unclear"] > UNCLEAR_TRIES:
            return _to_desk(s, "could not understand the customer")
        s.say.append(("unclear", {}))
        return _ask_again(s, ctx)

    if intent.action in SHIPMENT_ACTIONS and intent.action not in ctx.allowed:
        return _to_desk(s, f"{intent.action} is not allowed for this brand")
    if intent.action == "reattempt":
        return _reattempt(s, intent, ctx)
    if intent.action == "address_update":
        if intent.new_place:  # what we have is the old place
            for name in (*ADDRESS_FIELDS, "street"):
                s.state["draft"].pop(name, None)
        return _address(s, parts, ctx)
    if intent.action == "prepaid":
        return _read_back(s, "prepaid", {}, "confirm_prepaid")
    if intent.action == "rto":
        key = "confirm_rto_not_ordered" if intent.never_ordered else "confirm_rto"
        return _read_back(s, "rto", {}, key)

    # Left: confirm, deny, wants_parcel, thanks.
    paying_online = stage == "confirming" and s.state["pending"]["action"] == "prepaid"
    if intent.no_cash and not paying_online and "prepaid" in ctx.allowed and ctx.amount:
        _drop_pending(s)
        s.state["draft"].pop("date", None)
        s.say.append(("ask_cod", {}))
        return s
    if stage == "confirming":
        if intent.action == "deny":
            _drop_pending(s)
            s.say.append(("ask_change", {}))
            return s
        pending = s.state["pending"]["action"]
        if intent.action == "wants_parcel" and (
            pending == "rto" or (intent.cash and pending == "prepaid")
        ):
            _drop_pending(s)
            return _reattempt(s, Intent(action="reattempt"), ctx)
        return _ask_again(s, ctx)
    if intent.action == "deny" and ctx.reason == "CUSTOMER_REFUSED" and "rto" in ctx.allowed:
        return _read_back(s, "rto", {}, "confirm_rto")
    if intent.action == "wants_parcel" and not s.state["asked"] and ctx.reason != "ADDRESS_ISSUE":
        return _reattempt(s, Intent(action="reattempt"), ctx)
    if intent.action == "confirm" and ctx.reason == "CUSTOMER_REFUSED":
        return _reattempt(s, Intent(action="reattempt"), ctx)
    return _ask_again(s, ctx)


def waits_for_time(state: dict) -> bool:
    """We know the day, and our last question was what time suits them."""
    draft = state.get("draft") or {}
    asked = state.get("asked") or state.get("pending")
    return state["stage"] == "open" and bool(draft.get("date")) and not draft.get("slot") and not asked  # fmt: skip


def booked(state: dict) -> dict:
    return {**state, "stage": "done", "draft": {}, "asked": []}


def booking_failed(state: dict) -> dict:
    return {**state, "stage": "desk", "pending": None}


# ----------------------------------------------------------------------------- helpers
def _to_desk(s: Step, why: str, template: str = "to_desk") -> Step:
    s.state.update(stage="desk", pending=None)
    s.desk = why
    s.say.append((template, {}))
    return s


def _drop_pending(s: Step) -> None:
    s.state.update(stage="open", pending=None)


def _is_yes(pending: dict, intent: Intent, ctx: Context) -> bool:
    """Only a clear yes that the rules read. The AI's guess is never enough to book."""
    clear = intent.yes or pending["action"] in intent.yes_for
    if intent.action == "confirm":
        return clear
    if intent.action == "wants_parcel" and clear:  # "Yes, send it"
        return pending["action"] != "rto"
    if intent.action != pending["action"]:
        return False
    if intent.action == "rto":  # "I said cancel it": they insist, so we don't argue
        return intent.source == "rules"
    if not clear:
        return False
    if intent.action == "prepaid":
        return True
    if intent.action == "reattempt":  # "Yes, tomorrow evening" repeating the same details
        # Count from today: "tomorrow" means another day when they answer a day later.
        ahead = (date.fromisoformat(pending["payload"]["date"]) - ctx.now.date()).days
        same_day = intent.day_offset in (None, ahead)
        return same_day and intent.slot in (None, pending["payload"]["slot"])
    return False


def _book(s: Step, ctx: Context) -> Step:
    pending = s.state["pending"]
    if pending["action"] == "reattempt":  # a late yes: is that slot still possible?
        day, slot = date.fromisoformat(pending["payload"]["date"]), pending["payload"]["slot"]
        if check_day(day, slot, ctx.now).problem:
            s.state["draft"].update(date=day.isoformat(), slot=slot)
            return _reattempt(s, Intent(action="reattempt"), ctx)
    s.book = (pending["action"], pending["payload"])
    return s


def _after_booking(s: Step, intent: Intent, ctx: Context) -> Step:
    # Until the TMS confirms, never say it is booked.
    all_set = "already_done" if ctx.booked else "saving"
    change = "change_after_booking" if ctx.booked else "to_desk"
    if intent.not_day or intent.not_slot or intent.request:  # "can I get it later?"
        return _to_desk(s, "customer wants a change after booking", change)
    if intent.action in (
        "confirm",
        "thanks",
        "wants_parcel",
        "unclear",
        "off_topic",
        "abuse",
    ):
        s.say.append((all_set, {}))
        return s
    if intent.action == "question":
        if intent.about == "pay" and not ctx.amount:
            return _to_desk(s, "customer asks what to pay")
        if not intent.about:
            return _to_desk(s, "customer has a question after booking", change)
        if intent.about == "again":
            s.say.append((all_set, {}))
            return s
        s.say += [(f"about_{intent.about}", {}), (all_set, {})]
        return s
    if intent.action == "discount":
        if not ctx.booked:
            return _to_desk(s, "customer asks about the price")
        s.say.append(("no_promise_booked", {}))
        return s
    if intent.action == "dispute":
        s.disputed = True
        return _to_desk(s, "customer disputes the failed delivery", "disputed")
    if intent.action == "human":
        return _to_desk(s, "customer asked for a person")
    return _to_desk(s, "customer wants a change after booking", change)


def _read_back(s: Step, action: str, payload: dict, template: str, **extra) -> Step:
    s.state.update(stage="confirming", asked=[])
    s.state["pending"] = {
        "action": action,
        "payload": payload,
        "template": template,
        **extra,
    }
    s.say.append((template, payload))
    return s


def _from_now(hours: float, now: datetime) -> tuple[int, str | None]:
    """ "In 3 hours" as a day and slot. An hour is kept spare, so the courier is not early."""
    then = now + timedelta(hours=hours + 1)
    days = (then.date() - now.date()).days
    if then.hour < 6:
        return days, None  # the middle of the night: ask what time suits them that day
    for slot, end in SLOT_ENDS.items():
        if then.hour < end:
            return days, slot
    return days + 1, None  # too late that night: the next day, and we ask what time


def _reattempt(s: Step, intent: Intent, ctx: Context) -> Step:
    if intent.in_hours is not None:
        day_offset, slot = _from_now(intent.in_hours, ctx.now)
        s.state["draft"].pop("slot", None)
        intent = intent.model_copy(
            update={"day_offset": day_offset, "slot": slot, "in_hours": None}
        )
    draft, today = s.state["draft"], ctx.now.date()
    s.state.update(stage="open", pending=None, asked=[])
    slot = draft["slot"] = intent.slot or draft.get("slot")
    if intent.day_offset is not None:
        day = today + timedelta(days=intent.day_offset)
    elif draft.get("date"):
        day = date.fromisoformat(draft["date"])
    else:
        s.say.append(("ask_day", {"slot": slot}) if slot else ("ask_day_slot", {}))
        return s

    check = check_day(day, slot, ctx.now)
    draft["date"] = check.day.isoformat()
    payload = {"date": draft["date"], "slot": slot}
    if check.problem:
        s.say.append((f"bad_{check.problem}", {}))
    if not slot:
        s.say.append(
            (
                "nearest_ask_slot" if check.problem else "ask_slot",
                {"date": draft["date"]},
            )
        )
        return s
    template = "nearest_confirm" if check.problem else "confirm_reattempt"
    return _read_back(s, "reattempt", payload, template)


def _address(s: Step, parts: AddressParts, ctx: Context) -> Step:
    draft = s.state["draft"]
    s.state.update(stage="open", pending=None)
    for name in parts.wrong:  # they said it is wrong: use the new one, or ask for it
        draft.pop(name, None)
    for name in ADDRESS_FIELDS:
        if getattr(parts, name):
            draft[name] = getattr(parts, name)
    if parts.street:  # the number and the street can come in two messages, in any order
        draft["street"] = parts.street
    if draft.get("line1") and draft.get("street"):
        draft["line1"] = join_street(draft["line1"], draft.pop("street"))
    if parts.landmark_guess and not draft.get("landmark"):
        draft["landmark"] = parts.landmark_guess
    if parts.bad_pincode:
        draft.pop("pincode", None)
    missing = [f for f in ADDRESS_FIELDS if not draft.get(f)]
    s.state["asked"] = missing

    if parts.bad_pincode:
        s.say.append(("bad_pincode", {"pincode": parts.bad_pincode}))
        if rest := [m for m in missing if m != "pincode"]:
            s.say.append(("ask_address_parts", {"missing": rest}))
        return s
    if draft.get("pincode"):
        served = ctx.pincode_ok(draft["pincode"])
        if served is None:
            return _to_desk(s, "could not check the pincode with the TMS")
        if not served:
            s.say.append(("pincode_not_served", {"pincode": draft.pop("pincode")}))
            s.state["asked"] = [*missing, "pincode"]
            return s
    if missing:
        s.say.append(("ask_address_parts", {"missing": missing}))
        return s
    return _read_back(s, "address_update", {f: draft[f] for f in ADDRESS_FIELDS}, "confirm_address")


def _ask_again(s: Step, ctx: Context) -> Step:
    """Repeat the question we are waiting on."""
    pending, draft = s.state["pending"], s.state["draft"]
    if pending:
        s.say.append((pending["template"], pending["payload"]))
    elif s.state["asked"] or ctx.reason == "ADDRESS_ISSUE":
        missing = s.state["asked"] or [f for f in ADDRESS_FIELDS if not draft.get(f)]
        s.state["asked"] = missing
        s.say.append(("ask_address_parts", {"missing": missing}))
    elif draft.get("date"):
        s.say.append(("ask_slot", {"date": draft["date"]}))
    elif draft.get("slot"):
        s.say.append(("ask_day", {"slot": draft["slot"]}))
    elif ctx.reason == "COD_NOT_READY":
        s.say.append(("ask_cod", {}))
    elif ctx.reason == "CUSTOMER_REFUSED":
        s.say.append(("ask_refused", {}))
    else:
        s.say.append(("ask_day_slot", {}))
    return s
