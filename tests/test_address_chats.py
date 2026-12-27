"""Whole address chats from eval/address_chats.txt: messy order, corrections, spoken pincodes."""

import re
from datetime import datetime
from pathlib import Path

import pytest

from app.agent import address, rules, state_machine

NOW = datetime(2026, 12, 22, 10)
BLOCKS = re.split(r"\n\s*\n", Path("eval/address_chats.txt").read_text(encoding="utf-8"))


def chats():
    for block in BLOCKS[1:]:
        says, wants = block.strip().split("\n= ")
        yield pytest.param(says.removeprefix("> ").split("\n> "), wants, id=says[2:60])


def same(value):
    return re.sub(r"[\s,.]+", " ", value).strip().casefold()


@pytest.mark.parametrize("says, wants", chats())
def test_address_chat(says, wants):
    ctx = state_machine.Context(
        reason="ADDRESS_ISSUE", brand="B", item="I", lang="en", now=NOW, pincode_ok=lambda _pin: True
    )  # fmt: skip
    state = state_machine.new_state(ctx.reason)
    log = []
    for text in says:
        expecting = frozenset(state["asked"])
        pending = state["pending"] or {}
        asked = " ".join(map(str, pending.get("payload", {}).values()))
        intent = rules.read(text, NOW.date(), expecting, asked, pending=pending.get("action", ""))
        step = state_machine.step(state, intent, address.parse(text, expecting), ctx)
        state = step.state
        log.append((text, intent.action, [k for k, _ in step.say], step.book))
        assert step.book is None or text == says[-1], log
    if wants == "nothing":
        assert step.book is None, log
        return
    assert step.book, log
    got = step.book[1]
    line1, landmark, pincode = wants.split(" | ")
    assert [same(got[k]) for k in ("line1", "landmark", "pincode")] == [
        same(line1), same(landmark), pincode
    ], log  # fmt: skip
