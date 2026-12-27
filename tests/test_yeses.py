"""Answers to a read-back, in eval/yeses.txt: each one books, or must not book."""

from datetime import datetime
from pathlib import Path

import pytest

from app.agent import address, rules, state_machine

NOW = datetime(2026, 12, 29, 10)  # a Tuesday
FILE = Path(__file__).parent.parent / "eval" / "yeses.txt"
ASKED = {
    "address": (
        "ADDRESS_ISSUE",
        "address_update",
        {"line1": "Flat 12, Green Towers, MG Road", "landmark": "City Mall", "pincode": "400013"},
    ),
    "prepaid": ("COD_NOT_READY", "prepaid", {}),
    "slot": ("CUSTOMER_NOT_REACHABLE", "reattempt", {"date": "2026-12-30", "slot": "morning"}),
    "return": ("CUSTOMER_REFUSED", "rto", {}),
}


def cases():
    for line in FILE.read_text("utf-8").splitlines():
        if line[:2] in ("+ ", "- "):
            kind, *messages = line[2:].split("|")
            for text in messages:
                yield pytest.param(kind, text, line[0] == "+", id=f"{line[0]}{kind}-{text}")


@pytest.mark.parametrize("kind, text, books", list(cases()))
def test_only_a_real_yes_books(kind, text, books):
    reason, action, payload = ASKED[kind]
    state = state_machine.new_state(reason)
    pending = {"action": action, "payload": payload, "template": f"confirm_{action}"}
    state.update(stage="confirming", asked=[], pending=pending, draft=dict(payload))
    intent = rules.read(
        text, NOW.date(), asked=" ".join(str(v) for v in payload.values()), pending=action
    )
    context = state_machine.Context(
        reason=reason, brand="B", item="I", lang="en", now=NOW, pincode_ok=lambda _pin: True
    )
    step = state_machine.step(state, intent, address.parse(text), context)
    assert (step.book == (action, payload)) if books else (step.book is None)
