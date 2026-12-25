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
