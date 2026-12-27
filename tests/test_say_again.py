""" "Can you repeat that?" gets the same question again, not a person (heard on a voice call)."""

from datetime import date

import pytest

from app import service
from app.agent import rules
from app.db import session
from app.ledger.models import Conversation, Message

TODAY = date(2026, 12, 28)
AGAIN = """repeat that I didn't get it
Can you repeat that? I didn't get it.
I just wanted you to repeat the question
say that again please
pardon?
what did you say
sorry, I couldn't hear you
I don't understand
phir se boliye
ek baar aur bolo
kya bola aapne?
samajh nahi aaya
फिर से बोलिए
समझ नहीं आया
क्या कहा आपने?
மறுபடியும் சொல்லுங்க
புரியல
என்ன சொன்னீங்க?
thirumba sollunga
enna sonneenga"""
NOT_AGAIN = """repeat the order
come again tomorrow evening
dobara bhejo
phir se bhej do
I didn't get my parcel
don't repeat this
say that again and I will complain
repeat that, tomorrow evening
stop repeating messages
kya bola, kal shaam ko aana"""


def talk(tms, reason, *texts):
    awb = next(a for a, e in tms.by_awb.items() if e["reason_code"] == reason)
    cid, _ = service.start_for_awb(awb, "key")
    said = [service.handle_customer_message(cid, text) for text in texts]
    with session() as s:
        return said, s.get(Conversation, cid).status, [a for _, a, _ in tms.applied]


@pytest.mark.parametrize("text", AGAIN.split("\n"))
def test_understood_as_say_it_again(text):
    got = rules.read(text, TODAY)
    assert (got.action, got.about) == ("question", "again")
    assert rules.read(text, TODAY, pending="reattempt").about == "again"


@pytest.mark.parametrize("text", NOT_AGAIN.split("\n"))
def test_anything_more_is_read_as_before(text):
    assert rules.read(text, TODAY).about != "again"


@pytest.mark.parametrize(
    "reason", ["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "COD_NOT_READY", "CUSTOMER_REFUSED"]
)
def test_the_question_comes_again_and_the_chat_goes_on(tms, reason):
    said, status, booked = talk(tms, reason, "repeat that, I didn't get it", "say that again")
    assert said[0] and said[0] == said[1]
    assert (status, booked) == ("active", [])


def test_a_read_back_is_repeated_and_never_booked_by_it(tms):
    said, status, booked = talk(
        tms, "CUSTOMER_NOT_REACHABLE", "tomorrow evening", "what did you say?"
    )
    assert said[0] == said[1] and (status, booked) == ("active", [])


def test_yes_after_the_repeat_books_once(tms):
    texts = ("tomorrow evening", "repeat that", "yes")
    _, status, booked = talk(tms, "CUSTOMER_NOT_REACHABLE", *texts)
    assert (status, booked) == ("booked", ["reattempt"])


def test_after_booking_it_says_the_booking_again(tms):
    texts = ("tomorrow evening", "yes", "say that again")
    said, status, booked = talk(tms, "CUSTOMER_NOT_REACHABLE", *texts)
    assert said[-1] and (status, booked) == ("booked", ["reattempt"])


def test_it_does_not_repeat_for_ever(tms):
    assert talk(tms, "CUSTOMER_NOT_REACHABLE", *["repeat that"] * 3)[1] == "active"
    assert talk(tms, "CUSTOMER_NOT_REACHABLE", *["repeat that"] * 4)[1] == "desk"


def test_a_confused_customer_still_reaches_a_person(tms):
    texts = ("blah blah", "repeat that", "blah blah")
    assert talk(tms, "CUSTOMER_NOT_REACHABLE", *texts)[1] == "desk"
    with session() as s:
        assert s.query(Message).filter_by(sender="agent").count()
