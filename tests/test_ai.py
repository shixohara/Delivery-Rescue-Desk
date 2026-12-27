"""The AI reader: what we send, what we accept, and what happens when it lets us down."""

import json
from datetime import date

import httpx
import pytest

from app import config
from app.agent import interpret

ODD = (
    "my cousin's wedding wraps up a day from now, "
    "so whenever the stars have come out that date suits me"
)


@pytest.fixture
def ai(env):
    """Returns a function that sets the model's answer. Collects the requests we send."""
    env.setenv("CF_ACCOUNT_ID", "account")
    env.setenv("CF_API_TOKEN", "token")
    config.get_settings.cache_clear()
    sent = []

    def answers(content, status=200):
        def respond(request):
            sent.append(json.loads(request.content))
            message = {"role": "assistant", "content": content}
            result = {"choices": [{"message": message}], "usage": {"prompt_tokens": 430}}
            return httpx.Response(status, json={"result": result})

        env.setattr(interpret, "TRANSPORT", httpx.MockTransport(respond))
        return sent

    return answers


def read(text=ODD, masked=ODD):
    return interpret.read(text, masked, date(2026, 12, 25), last_question="a new slot")


def test_reads_the_answer_and_turns_thinking_off(ai):
    sent = ai('{"action":"reattempt","day_offset":1,"slot":"evening","never_ordered":false}')
    intent = read()
    assert (intent.action, intent.day_offset, intent.slot) == ("reattempt", 1, "evening")
    assert intent.source == "ai"
    assert sent[0]["chat_template_kwargs"] == {"enable_thinking": False}
    assert sent[0]["response_format"]["json_schema"]["name"]


def test_only_the_masked_text_is_sent(ai):
    sent = ai('{"action":"unclear","day_offset":null,"slot":null,"never_ordered":false}')
    read(text=ODD + " says Kavya", masked=ODD + " says [NAME]")
    assert "Kavya" not in json.dumps(sent)


@pytest.mark.parametrize("content", [None, "", "I think", '{"action":"give_refund"}'])
def test_a_bad_answer_becomes_unclear(ai, content):
    ai(content)
    assert read().action == "unclear"


def test_ai_down_becomes_unclear(ai):
    ai("", status=500)
    assert read().action == "unclear"


def test_the_ai_says_a_new_place(ai):
    ai('{"action":"address_update","new_place":true,"never_ordered":false}')
    intent = read("deliver to my office instead")
    assert intent.action == "address_update" and intent.new_place


def test_no_ai_means_no_new_place(ai):
    ai("", status=500)
    assert read("deliver to my office instead").action == "unclear"


def test_clear_messages_never_reach_the_ai(ai):
    sent = ai("")
    assert read("tomorrow evening", "tomorrow evening").action == "reattempt"
    assert sent == []


# ------------------------------------------------------------- dates
def test_the_model_gets_a_calendar(ai):
    sent = ai('{"action":"unclear","day_offset":null,"slot":null,"never_ordered":false}')
    read()
    user = sent[0]["messages"][1]["content"]
    assert "0 = Friday 25 December (today)" in user
    assert "1 = Saturday 26 December (tomorrow)" in user
    assert "7 = Friday 1 January" in user


# ------------------------------------------------------------- half-understood messages
HALF = [
    "tomorrow works, but only once the kids are back from their tuition",
    "kal bhejna, bachche tuition se nikal jaye tab milunga",
    "घर पर ताला लगा रहेगा, परसों आरती खत्म होने पर ही कोई मिलेगा",
    "நாளைக்கு பசங்க விளையாடி முடிச்ச பிறகு தான் வீட்டில் ஆள் இருப்பாங்க",
]
NOW_READ = [  # the rules read these now, so they need no AI
    "tomorrow works, but only once it gets dark",
    "kal bhejna, duty se lautne ke baad hi milunga",
    "घर पर ताला लगा रहेगा, परसों सूरज ढलने के बाद ही कोई मिलेगा",
    "நாளைக்கு சூரியன் மறைந்த பிறகு தான் வீட்டில் ஆள் இருப்பாங்க",
]


def says(action="reattempt", day="null", slot='"evening"'):
    return f'{{"action":"{action}","day_offset":{day},"slot":{slot},"never_ordered":false}}'


@pytest.mark.parametrize("text", HALF)
def test_ai_fills_in_the_missing_time(ai, text):
    sent = ai(says())
    intent = read(text, text)
    assert (intent.action, intent.slot, intent.source) == ("reattempt", "evening", "rules+ai")
    assert intent.day_offset in (1, 2) and len(sent) == 1


@pytest.mark.parametrize("text", NOW_READ)
def test_times_in_other_words_need_no_ai(ai, text):
    sent = ai(says())
    intent = read(text, text)
    assert intent.day_offset in (1, 2) and intent.slot == "evening" and sent == []


def test_ai_never_changes_what_the_rules_found(ai):
    ai(says(day=3))
    assert read(HALF[0], HALF[0]).day_offset == 1


@pytest.mark.parametrize(
    "answer", [says("rto"), says("opt_out"), says("unclear"), says(slot="null"), "", "nonsense"]
)
def test_an_unhelpful_answer_leaves_the_rules_reading(ai, answer):
    ai(answer)
    intent = read(HALF[0], HALF[0])
    assert (intent.action, intent.day_offset, intent.slot) == ("reattempt", 1, None)
    assert intent.source == "rules"


@pytest.mark.parametrize(
    "text",
    ["tomorrow", "kal bhej do please", "कल भेज दीजिए", "நாளைக்கு அனுப்புங்க", "evening please"],
)
def test_short_plain_messages_do_not_use_the_ai(ai, text):
    sent = ai(says())
    assert read(text, text).source == "rules"
    assert sent == []


@pytest.mark.parametrize("text", ["stop messaging me", "band karo ye sab messages"])
def test_stop_never_waits_for_the_ai(ai, text):
    sent = ai(says())
    assert read(text, text).action == "opt_out"
    assert sent == []
