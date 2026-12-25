"""Everyday messages: what the rules read, and the near misses that must stay as they were."""

from datetime import UTC, date, datetime

import pytest

from app import clock, service
from app.agent import interpret, replies, rules
from app.db import session
from app.domain import LANGS, Intent
from app.ledger.models import Conversation
from app.safety.promise_guard import breaks_promise_rule
from app.web import queries

TODAY = date(2026, 12, 29)  # a Tuesday


def read(text, **more):
    return rules.read(text, TODAY, **more)


@pytest.mark.parametrize(
    "text",
    [
        "don't call me, message me",
        "don't call, I'm in a meeting",
        "dont call now i am driving",
        "don't message, just deliver tomorrow",
        "stop sending the wrong delivery boy",
        "call mat karo, message karo",
        "फोन मत करो, मैसेज करो",
        "phone pannadhinga, message pannunga",
    ],
)
def test_how_to_reach_them_is_not_a_stop(text):
    assert read(text).action != "opt_out"


@pytest.mark.parametrize(
    "text",
    [
        "don't call me",
        "don't call or message me",
        "don't message me",
        "don't message me, just leave me alone",
        "stop sending me messages",
        "message pannadhinga",
        "msg pannadheenga",
        "I don't want to hear from you again",
        "enough of these messages",
        "not interested in your messages",
        "ok stop",
        "call mat karo",
    ],
)
def test_a_real_stop_is_still_a_stop(text):
    assert read(text).action == "opt_out"


@pytest.mark.parametrize("text", ["pareshan mat karo", "परेशान मत करो", "thollai pannadhinga"])
def test_dont_bother_me_closes_politely_like_the_pilot_data(text):
    assert read(text).action == "abuse"


@pytest.mark.parametrize(
    "text",
    [
        "cancel the return",
        "stop the return please",
        "return cancel karo",
        "रिटर्न कैंसिल करो",
        "return vendam",
        "cancel mat karo",
        "I didn't refuse",
        "my father refused by mistake",
        "maine mana nahi kiya",
        "galti se mana kar diya",
        "मैंने मना नहीं किया",
        "நான் வேண்டாம்னு சொல்லல",
        "vendam nu sollala",
    ],
)
def test_they_want_to_keep_the_parcel(text):
    assert read(text).action == "wants_parcel"


@pytest.mark.parametrize(
    "text",
    ["cancel", "return it", "cancel and return", "mana kar diya", "வேண்டாம்", "vendam"],
)
def test_a_real_return_is_still_a_return(text):
    assert read(text).action == "rto"


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("come tomorrow else cancel it", 1, None),
        ("tomorrow evening or cancel the order", 1, "evening"),
        ("if not delivered tomorrow, cancel", 1, None),
        ("cancel if you can't come today", 0, None),
        ("agar kal nahi aaye to cancel kar dena", 1, None),
        ("अगर कल नहीं आए तो कैंसिल कर दो", 1, None),
        ("naalaiku vaanga illana cancel pannunga", 1, None),
        ("kal subah nahi, aaj shaam", 0, "evening"),
        ("before 5 tomorrow", 1, "afternoon"),
        ("kal 5 baje se pehle", 1, "afternoon"),
        ("before 12 tomorrow", 1, "morning"),
        ("I will be home by 7 tomorrow", 1, "evening"),
        ("I'm in office tomorrow, come in the evening", 1, "evening"),
        ("naalaiku office la irupen, evening vaanga", 1, "evening"),
        ("I'm at work tomorrow morning", 1, None),
    ],
)
def test_the_day_they_really_ask_for(text, day, slot):
    got = read(text)
    assert (got.action, got.day_offset, got.slot) == ("reattempt", day, slot)


@pytest.mark.parametrize(
    "text",
    [
        "if I am not home tomorrow, cancel it",
        "not tomorrow, cancel it",
        "cancel it",
        "I don't need it tomorrow or ever, cancel",
    ],
)
def test_a_cancel_that_is_not_a_second_choice(text):
    assert read(text).action == "rto"


@pytest.mark.parametrize(
    "text",
    [
        "I'm at work in the morning",
        "mai subah office me hota hu",
        "मैं सुबह ऑफिस में रहता हूं",
        "kaalaila office la irupen",
        "any time except morning",
    ],
)
def test_a_time_they_cannot_do_is_ruled_out(text):
    got = read(text)
    assert got.action == "wants_parcel" and got.not_slot and got.slot is None


@pytest.mark.parametrize("text", ["இப்போ வேண்டாம் அப்புறம்", "abhi nahi chahiye, baad mein"])
def test_not_now_later_is_not_a_return(text):
    got = read(text)
    assert got.action == "wants_parcel" and got.not_day


@pytest.mark.parametrize(
    "text",
    [
        "I already paid online",
        "I have paid",
        "maine to paise de diye",
        "मैंने पैसे दे दिए",
        "நான் ஏற்கனவே பணம் கட்டிட்டேன்",
    ],
)
def test_already_paid_goes_to_a_person(text):
    assert read(text).action == "human"


@pytest.mark.parametrize("text", ["I want to pay online", "pay kar du online?", "upi se de dunga"])
def test_wanting_to_pay_is_not_already_paid(text):
    assert read(text).action == "prepaid"


@pytest.mark.parametrize("text", ["I am out of town", "I will be out", "can it be earlier"])
def test_after_booking_these_are_a_change(text):
    assert read(text).not_day


@pytest.mark.parametrize(
    "text",
    [
        "cash",
        "I have cash now",
        "no online, cash only",
        "cash hi dunga",
        "cash dhan kudupen",
        "नकद",
    ],
)
def test_cash_is_not_a_payment_link(text):
    got = read(text)
    assert got.action == "wants_parcel" and got.cash


@pytest.mark.parametrize("text", ["I don't have cash", "cash nahi hai", "no cash", "kaasu illa"])
def test_no_cash_is_not_cash(text):
    assert not read(text).cash


@pytest.mark.parametrize("text", ["link", "online", "link please"])
def test_one_word_for_the_payment_link(text):
    assert read(text).action == "prepaid"


@pytest.mark.parametrize("text", ["n", "👎", "❌"])
def test_the_shortest_no(text):
    assert read(text).action == "deny"


def test_i_dont_know_is_not_about_the_address():
    assert read("pata nahi").action != "address_update"


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("tomorrow at 9", 1, "morning"),
        ("tomorrow at 7", 1, "evening"),
        ("bring it at 9", None, "morning"),
        ("tonight", 0, "evening"),
        ("asap", 0, None),
        ("right now please", 0, None),
        ("jaldi se jaldi", 0, None),
        ("சீக்கிரம் அனுப்புங்க", 0, None),
        ("tomorrow end of day", 1, "evening"),
        ("2moro aftrnoon", 1, "afternoon"),
        ("tommorow mornig", 1, "morning"),
        ("kal subha", 1, "morning"),
        ("kal dopeher", 1, "afternoon"),
        ("kal lunch ke baad", 1, "afternoon"),
        ("kal raat ke khane ke baad", 1, "evening"),
        ("kal office se aane ke baad", 1, "evening"),
        ("ऑफिस के बाद", None, "evening"),
        ("narso", 3, None),
        ("somvar ko", 6, None),
        ("weekend", 4, None),
        ("31 evening", 2, "evening"),
        ("any day after 6", None, "evening"),
        ("I'm at work till 6", None, "evening"),
        ("naalaiku office mudinju", 1, "evening"),
        ("நாளைக்கு ராத்திரி", 1, "evening"),
        ("nalanniku madhiyam", 2, "afternoon"),
        ("inaiku night", 0, "evening"),
        ("day after tomorrow", 2, None),
    ],
)
def test_everyday_times(text, day, slot):
    got = read(text)
    assert (got.action, got.day_offset, got.slot) == ("reattempt", day, slot)


@pytest.mark.parametrize(
    ("text", "slot"),
    [("5", "evening"), ("9", "morning"), ("1", "afternoon"), ("any", "morning")],
)
def test_a_bare_number_is_a_time_only_when_we_asked_for_one(text, slot):
    assert read(text, asked_time=True).slot == slot
    assert read(text).slot is None


@pytest.mark.parametrize("text", ["what time is morning?", "yes asap", "30", "no, not now"])
def test_these_are_not_a_new_time(text):
    got = read(text)
    assert got.day_offset is None and got.slot is None


@pytest.mark.parametrize("text", ["at 12 Gandhi Street", "Flat at 5 Park Road"])
def test_a_house_number_is_not_a_time(text):
    assert read(text).slot is None


@pytest.mark.parametrize(
    ("text", "about"),
    [
        ("who is this?", "who"),
        ("ok who is this", "who"),
        ("is this a scam?", "who"),
        ("fraud to nahi hai na", "who"),
        ("aap kaun", "who"),
        ("आप कौन हैं", "who"),
        ("யார் நீங்க", "who"),
        ("which order?", "order"),
        ("what's in the parcel?", "order"),
        ("kaunsa order", "order"),
        ("कौन सा ऑर्डर", "order"),
        ("எந்த ஆர்டர்", "order"),
        ("how much do I pay?", "pay"),
        ("sure, how much?", "pay"),
        ("kitna paisa dena hai", "pay"),
        ("कितने पैसे देने हैं", "pay"),
        ("எவ்வளவு பணம்", "pay"),
    ],
)
def test_questions_we_may_answer(text, about):
    got = read(text)
    assert (got.action, got.about, got.yes) == ("question", about, False)


@pytest.mark.parametrize(
    ("text", "action"),
    [
        ("this is a scam", "abuse"),
        ("you are frauds", "abuse"),
        ("how much longer", "unclear"),
        ("how much discount", "discount"),
        ("which day?", "unclear"),
        ("are you a bot?", "human"),
        ("who is this, I never ordered anything", "rto"),
    ],
)
def test_these_are_not_those_questions(text, action):
    assert read(text).action == action


@pytest.fixture
def chat(tms, env):
    """Start a chat with a customer the courier could not reach."""
    env.setattr(clock, "now", lambda: datetime(2026, 12, 29, 5, tzinfo=UTC))

    class Chat:
        writes = property(lambda self: [(a, b) for _, a, b in tms.applied])

        def start(self, lang="en", **changes):
            awb, ndr = next(
                x for x in tms.by_awb.items() if x[1]["reason_code"] == "CUSTOMER_NOT_REACHABLE"
            )
            ndr.update(brand="Plum", payment_mode="COD", cod_amount=1499, items=[{"name": "Kurta"}])
            ndr.update(changes)
            ndr["customer"]["preferred_language"] = lang
            self.cid, _ = service.start_for_awb(awb, "key")

        def say(self, text):
            return " ".join(service.handle_customer_message(self.cid, text))

        @property
        def now(self):
            with session() as s:
                return s.get(Conversation, self.cid)

    return Chat()


ASK = {
    "en": ("who is this?", "which order?", "how much do I pay?"),
    "hinglish": ("aap kaun ho", "kaunsa order hai", "kitna paisa dena hai"),
    "hi": ("आप कौन हैं", "कौन सा ऑर्डर", "कितने पैसे देने हैं"),
    "ta": ("யார் நீங்க", "எந்த ஆர்டர்", "எவ்வளவு பணம்"),
}


@pytest.mark.parametrize("lang", LANGS)
def test_a_short_answer_then_the_same_question(chat, lang):
    chat.start(lang)
    asked = chat.say("tomorrow evening")
    pending = chat.now.state["pending"]
    who, order, pay = (chat.say(q) for q in ASK[lang])
    assert "Plum" in who and "Kurta" in who and "Kurta" in order and "₹1,499" in pay
    for answer in (who, order, pay):
        assert "http" not in answer and not breaks_promise_rule(answer)
        assert answer.count("?") >= 1 and len(answer) < len(asked) + 200
    assert chat.now.state["pending"] == pending and chat.writes == []
    chat.say("yes")
    assert [a for a, _ in chat.writes] == ["reattempt"]


def test_the_ai_cannot_turn_message_me_into_a_stop(chat, env):
    answer = Intent(action="opt_out", source="ai")
    env.setattr(interpret, "_ask_ai", lambda *a: answer)
    chat.start()
    chat.say("don't call me, message me")
    assert chat.now.status == "active" and chat.writes == []
    chat.say("please let me be")  # its reading of anything else still counts
    assert chat.now.status == "opted_out"


def test_we_never_guess_an_amount(chat):
    chat.start(payment_mode="PREPAID", cod_amount=0)
    chat.say("how much do I pay?")
    assert chat.now.status == "desk"


CALL, GUARD = "call before coming", "give it to a guard or neighbour"


@pytest.mark.parametrize(
    ("text", "request_", "action"),
    [
        ("call me before coming", CALL, "request"),
        ("before you come please call", CALL, "request"),
        ("aane se pehle call karna", CALL, "request"),
        ("आने से पहले फोन करना", CALL, "request"),
        ("வர்றதுக்கு முன்னாடி கால் பண்ணுங்க", CALL, "request"),
        ("varathuku munnadi call pannunga", CALL, "request"),
        ("give it to my neighbour", GUARD, "request"),
        ("can you leave it with the security guard", GUARD, "request"),
        ("guard ko de dena", GUARD, "request"),
        ("गार्ड को दे देना", GUARD, "request"),
        ("பக்கத்து வீட்டுல குடுங்க", GUARD, "request"),
        ("security kitta kudunga", GUARD, "request"),
        ("yes but call me before coming", CALL, "confirm"),
        ("haan par aane se pehle call karna", CALL, "confirm"),
        ("tomorrow evening, call before you come", CALL, "reattempt"),
        ("don't call me", "", "opt_out"),
        ("don't deliver to my neighbour", "", "wants_parcel"),
        ("call me", "", "human"),
        ("guard ko de diya tha kya", "", "unclear"),
    ],
)
def test_a_wish_for_the_courier_is_read_beside_the_rest(text, request_, action):
    got = read(text)
    assert (got.request, got.action) == (request_, action)


@pytest.mark.parametrize("lang", LANGS)
def test_a_wish_is_booked_after_a_yes_and_waits_for_the_desk(chat, lang):
    chat.start(lang)
    chat.say("tomorrow evening")
    said = chat.say("call me before coming")
    assert chat.writes == [] and not breaks_promise_rule(said)
    assert said.startswith(replies.render("request_noted", chat.now.language, {}))
    said = chat.say("yes")
    assert [a for a, _ in chat.writes] == ["reattempt"]
    assert replies.render("request_noted", chat.now.language, {}) not in said  # told once
    assert chat.now.status == "booked" and chat.now.desk_reason == f"customer's request: {CALL}"
    with session() as s:
        assert chat.cid in [c.id for c in queries.desk_queue(s, True)[0]]

    service.take_over(chat.cid, "Asha")
    service.hand_back(chat.cid)
    with session() as s:
        assert queries.desk_queue(s, True)[0] == []


def test_yes_and_a_wish_in_one_message(chat):
    chat.start()
    chat.say("tomorrow evening")
    said = chat.say("yes, but give it to my neighbour")
    assert [a for a, _ in chat.writes] == ["reattempt"]
    assert "Our team will see your request" in said and "can't promise" in said
    assert chat.now.desk_reason == f"customer's request: {GUARD}"


def test_a_wish_after_booking_goes_to_the_desk(chat):
    chat.start()
    for text in ("tomorrow evening", "yes", "call me before coming"):
        chat.say(text)
    assert chat.now.status == "desk" and len(chat.writes) == 1


def test_a_normal_booking_is_not_in_the_queue(chat):
    chat.start()
    chat.say("tomorrow evening")
    chat.say("yes")
    with session() as s:
        assert chat.now.desk_reason is None
        assert queries.desk_queue(s, True)[0] == []
