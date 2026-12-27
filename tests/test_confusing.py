"""When we can't tell what the customer wants: ask once more, then a person decides."""

import json
from datetime import date

import httpx
import pytest

from app import config, service
from app.agent import address, interpret, rules
from app.db import session
from app.ledger.models import Conversation

TODAY = date(2026, 12, 28)
TWO_DAYS = "tomorrow the function, day after tomorrow the puja, evening"


def chat(tms, reason, *texts):
    awb = next(a for a, e in tms.by_awb.items() if e["reason_code"] == reason)
    cid, _ = service.start_for_awb(awb, "key")
    for text in texts:
        service.handle_customer_message(cid, text)
    with session() as s:
        return s.get(Conversation, cid).status, [a for _, a, _ in tms.applied]


@pytest.mark.parametrize(
    "texts",
    [
        ("blah blah", "blah blah"),
        ("tomorrow or not, let me see", "hmm", "hmm"),
        ("tomorrow or day after, not sure which",) * 3,
        ("tomorrow morning", "hmm", "not sure"),
    ],
)
def test_a_confusing_chat_goes_to_the_desk_and_books_nothing(tms, texts):
    assert chat(tms, "CUSTOMER_NOT_REACHABLE", *texts) == ("desk", [])


def test_one_unclear_message_is_only_asked_again(tms):
    assert chat(tms, "CUSTOMER_NOT_REACHABLE", "blah blah")[0] == "active"
    status, booked = chat(tms, "CUSTOMER_NOT_REACHABLE", "blah", "tomorrow morning", "yes")
    assert (status, booked) == ("booked", ["reattempt"])


@pytest.mark.parametrize(("ai_day", "day"), [(1, 1), (2, 2), (3, None)])
def test_the_ai_may_only_choose_a_day_the_customer_named(env, ai_day, day):
    env.setenv("CF_ACCOUNT_ID", "account")
    env.setenv("CF_API_TOKEN", "token")
    config.get_settings.cache_clear()
    content = json.dumps({"action": "reattempt", "day_offset": ai_day, "slot": "evening"})
    result = {"choices": [{"message": {"content": content}}], "usage": {}}
    answer = httpx.MockTransport(lambda _r: httpx.Response(200, json={"result": result}))
    env.setattr(interpret, "TRANSPORT", answer)
    assert rules.read(TWO_DAYS, TODAY).two_times
    assert interpret.read(TWO_DAYS, TWO_DAYS, TODAY, last_question="a slot").day_offset == day


def test_away_till_a_day_is_not_the_day_they_want():
    text = "I'm at the hospital till tomorrow. Please schedule it for day after tomorrow, evening"
    assert rules.find_when(text, TODAY) == (2, "evening")


@pytest.mark.parametrize(
    ("text", "action"),
    [
        ("please discontinue all messages", "opt_out"),
        ("whatsapp karna chhod do", "opt_out"),
        ("bot se nahi hoga", "human"),
        ("please arrange a call", "human"),
        ("सौ रुपये कम कर दो", "discount"),
        ("can I use my bank app", "prepaid"),
    ],
)
def test_more_everyday_wordings(text, action):
    assert rules.read(text, TODAY).action == action


@pytest.mark.parametrize(
    "text",
    ["call kiya tha, band tha", "message me for good news", "my phone is permanently off",
     "dukaan band hai, call karo", "office ka phone kharab hai"],
)  # fmt: skip
def test_these_are_not_a_stop_or_a_call_for_a_person(text):
    assert rules.read(text, TODAY).action not in ("opt_out", "human")


@pytest.mark.parametrize(
    ("text", "line1", "landmark"),
    [
        ("wo purana hai, ab hum House 7, Rana Marg me rehte hai", "House 7, Rana Marg", None),
        ("Flat 9, Hill Road, landmark SBI Bank, 560038 ku anupunga", "Flat 9, Hill Road", "SBI Bank"),
        ("landmark is Axis Bank not HDFC Bank", None, "Axis Bank"),
    ],
)  # fmt: skip
def test_chatter_stays_out_of_the_address(text, line1, landmark):
    parts = address.parse(text)
    assert (parts.line1, parts.landmark) == (line1, landmark)
