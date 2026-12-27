"""After a read-back only a clear yes books. Anything else gets the same question again."""

import json
from datetime import UTC, datetime

import httpx
import pytest

from app import clock, config, service
from app.agent import interpret, replies
from app.db import session
from app.domain import LANGS
from app.ledger.models import Conversation, Message
from app.web import chat

SLOT = ("CUSTOMER_NOT_REACHABLE", ["tomorrow morning"], "reattempt")
ADDRESS = (
    "ADDRESS_ISSUE",
    ["Flat 12, Green Towers, MG Road, near City Mall, 400013"],
    "address_update",
)
PREPAID = ("COD_NOT_READY", ["send payment link"], "prepaid")
RETURN = ("CUSTOMER_REFUSED", ["dont want it, cancel"], "rto")
KINDS = pytest.mark.parametrize("kind", [SLOT, ADDRESS, PREPAID, RETURN], ids=lambda k: k[2])


@pytest.fixture
def talk(tms, env):
    """Start a chat, get to the read-back, then say more. Returns what was booked."""
    env.setattr(clock, "now", lambda: datetime(2026, 12, 29, 5, tzinfo=UTC))  # Tuesday morning

    class Talk:
        def start(self, kind, lang="en"):
            reason, before, self.action = kind
            awb = next(a for a, e in tms.by_awb.items() if e["reason_code"] == reason)
            tms.by_awb[awb]["customer"]["preferred_language"] = lang
            self.cid, _ = service.start_for_awb(awb, "key")
            for text in before:
                self.last = self.say(text)
            assert self.state["stage"] == "confirming"

        def say(self, text):
            return service.handle_customer_message(self.cid, text)

        @property
        def state(self):
            with session() as s:
                return s.get(Conversation, self.cid).state

        @property
        def status(self):
            with session() as s:
                return s.get(Conversation, self.cid).status

        @property
        def booked(self):
            return [a for _, a, _ in tms.applied]

    return Talk()


@pytest.mark.parametrize(
    "text",
    ["not sure", "good morning", "good evening", "ok not now", "ok later",
     "ok I will think", "ok thanks I will think", "ok I will tell you", "isn't correct", "not fine",
     "ok who is this", "ok how much", "sure about that", "yes if he calls", "yes I can't",
     "ok my address changed", "ok bye", "ok new slot", "ok different time", "yes return", "haan wapas", "aama return", "ஆமா மாத்துங்க", "yes now", "yes correct but call me first",
     "yes send it if he calls", "haan bhej do guard ko", "ok update my address", "yes new address", "haan naya address save karo", "hmm", "hmmm", "haan bolo", "ji boliye",
     "haan kaun", "haan sochta hu", "ok baad me", "हाँ बोलिए", "जी कौन", "अच्छा देखता हूं",
     "சரி பாக்கலாம்", "சரி யோசிக்கிறேன்", "seri paakalam", "aama sollunga", "ok yosichu solren",
     "👍?"],
)  # fmt: skip
def test_not_a_clear_yes_books_nothing_and_asks_again(talk, text):
    talk.start(SLOT)
    before = talk.state["pending"]
    reply = " ".join(talk.say(text))
    assert talk.booked == []
    assert talk.state["stage"] == "confirming"  # the chat page shows its buttons in this stage
    assert talk.state["pending"] == before
    assert reply
    talk.say("yes")
    assert talk.booked == ["reattempt"]


def test_yes_i_moved_asks_for_the_new_address_and_books_nothing(talk):
    talk.start(SLOT)
    reply = " ".join(talk.say("yes I moved"))
    assert "pincode" in reply
    talk.say("yes")  # the old plan is gone, so this yes has nothing to book
    assert talk.booked == []


@KINDS
@pytest.mark.parametrize("text", ["not sure", "good morning", "ok I will think", "hmm"])
def test_every_kind_of_booking_waits_for_the_yes(talk, kind, text):
    talk.start(kind)
    talk.say(text)
    assert talk.booked == []
    talk.say("yes")
    assert talk.booked == [kind[2]]


@KINDS
@pytest.mark.parametrize("lang", LANGS)
def test_the_question_comes_back_as_yes_or_no_in_their_language(talk, kind, lang):
    talk.start(kind, None if lang == "hinglish" else lang)
    with session() as s:
        s.get(Conversation, talk.cid).language = lang
    state = talk.state
    [reply] = talk.say("🤔")
    assert reply.startswith(replies.render("not_a_clear_yes", lang, {}))
    assert talk.state["pending"] == state["pending"]
    assert len(reply) > len(replies.render("not_a_clear_yes", lang, {})) + 20  # and the question
    with session() as s:
        last = s.query(Message).filter_by(conversation_id=talk.cid, sender="agent").all()[-1]
        assert last.template == state["pending"]["template"]


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes!", "yess", "yes yes", "yep", "yeah", "y", "ok", "Okay", "k", "sure", "correct",
     "that's correct", "yes that's right", "yes please", "ok book it", "yes, please book it",
     "yes go ahead", "please go ahead", "ok thanks", "yes thank you", "ok done", "yes confirm",
     "I confirm", "yes send it", "yes deliver it", "ok that works", "yes that works for me",
     "sounds good", "yes tomorrow morning", "ok tomorrow morning is fine", "good morning, yes",
     "yes, I will be home", "yes of course", "yes I'm sure", "👍", "ok 👍", "✅",
     "haan", "haan ji", "ji", "theek hai", "thik h", "sahi hai", "acha", "haan bhej do",
     "haan kar do", "haan book kar do", "bilkul", "haan sahi hai bhai", "haan dhanyavaad", "haan shukriya", "ஆமா நன்றி", "हाँ धन्यवाद",
     "हाँ", "जी हाँ", "ठीक है", "हाँ भेज दो", "हाँ सही है", "हाँ बुक कर दो",
     "sari", "seri", "seringa", "aama", "ok seri", "ஆம்", "ஆமா", "சரி", "சரிங்க", "ஓகே",
     "ஆமா சரி", "ஆம் அனுப்புங்க"],
)  # fmt: skip
def test_a_clear_yes_books_the_first_time(talk, text):
    talk.start(SLOT)
    talk.say(text)
    assert talk.booked == ["reattempt"]


@pytest.mark.parametrize("text", ["yes", "ok", "haan", "சரி", "हाँ", "👍", "yes please"])
@KINDS
def test_a_clear_yes_books_every_kind(talk, kind, text):
    talk.start(kind)
    talk.say(text)
    assert talk.booked == [kind[2]]


@pytest.mark.parametrize(
    "text",
    ["yes send the link", "yes, payment link please", "haan link bhej do", "aama link anupunga"],
)
def test_yes_with_the_link(talk, text):
    talk.start(PREPAID)
    talk.say(text)
    assert talk.booked == ["prepaid"]


def test_a_clear_change_still_changes_the_slot(talk):
    talk.start(SLOT)
    talk.say("not sure")
    talk.say("ok but evening")
    assert talk.booked == []
    assert talk.state["pending"]["payload"]["slot"] == "evening"
    assert talk.state["unclear"] == 0
    talk.say("yes")
    assert talk.booked == ["reattempt"]


@pytest.mark.parametrize("text", ["not sure", "thanks", "hmm", "good morning", "blah blah"])
def test_asked_twice_then_a_person_takes_it(talk, text):
    talk.start(SLOT)
    for _ in range(2):
        talk.say(text)
        assert talk.status == "active"
    talk.say(text)
    assert (talk.status, talk.booked) == ("desk", [])


def test_no_after_the_repeat_asks_what_to_change(talk):
    talk.start(SLOT)
    talk.say("not sure")
    talk.say("no")
    assert (talk.state["stage"], talk.booked) == ("open", [])


@KINDS
def test_the_ai_alone_is_never_a_yes(talk, tms, env, kind):
    """The AI guesses "confirm", or repeats the very action we asked about."""
    talk.start(kind)
    env.setenv("CF_ACCOUNT_ID", "acc")
    env.setenv("CF_API_TOKEN", "token")
    config.get_settings.cache_clear()
    for action in ("confirm", kind[2]):
        answer = {"action": action, "day_offset": None, "slot": None, "never_ordered": False}
        body = {"result": {"response": json.dumps(answer)}}
        env.setattr(
            interpret,
            "TRANSPORT",
            httpx.MockTransport(lambda r, b=body: httpx.Response(200, json=b)),
        )
        talk.say("maybe")
        assert talk.booked == []


def test_the_chat_page_keeps_its_buttons_on_the_repeat(talk):
    talk.start(SLOT)
    talk.say("not sure")
    with session() as s:
        assert chat._stage(s.get(Conversation, talk.cid)) == "confirming"


@pytest.mark.parametrize(
    "text", ["YES RETURN", "yep go ahead and return", "haa pakka return", "हाँ रिटर्न", "aama return"]
)
def test_yes_return_is_a_yes_to_a_return_only(talk, text):
    talk.start(RETURN)
    talk.say(text)
    assert talk.booked == ["rto"]


@pytest.mark.parametrize(
    "text",
    ["yes now its right", "ippo correct", "இப்போ சரி", "Yes kindly proceed", "haan final",
     "yes everything is correct", "yes looks good", "haan confirm karo", "ok super", "सब सही है", "yes save it", "haan save kar do", "yes that is my new address",
     "ஆமா அட்ரஸ் கரெக்ட்", "yes corect", "haan jaldi bhejo",
     "yes that is right, blue door", "yes correct address, blue door", "yes 400013", "haan green towers", "ok flat 12"],
)  # fmt: skip
def test_more_ways_to_say_the_address_is_right(talk, text):
    talk.start(ADDRESS)
    talk.say(text)
    assert talk.booked == ["address_update"]


@pytest.mark.parametrize("text", ["yes 400014", "ok flat 13", "haan red towers"])
def test_a_yes_with_other_details_is_not_a_yes(talk, text):
    talk.start(ADDRESS)
    talk.say(text)
    assert talk.booked == []
