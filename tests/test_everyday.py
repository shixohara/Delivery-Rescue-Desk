"""Everyday messages: what the rules read, and the near misses that must stay as they were."""

from datetime import date

import pytest

from app.agent import rules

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
    ["cash", "I have cash now", "no online, cash only", "cash hi dunga", "cash dhan kudupen", "नकद"],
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
