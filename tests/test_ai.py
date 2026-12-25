"""The AI reader: what we send, what we accept, and what happens when it lets us down."""

import json
from datetime import date

import httpx
import pytest

from app import config
from app.agent import interpret

ODD = (
    "my cousin's wedding wraps up a day from now, "
    "so whenever the sun has gone down that date suits me"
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


def test_clear_messages_never_reach_the_ai(ai):
    sent = ai("")
    assert read("tomorrow evening", "tomorrow evening").action == "reattempt"
    assert sent == []
