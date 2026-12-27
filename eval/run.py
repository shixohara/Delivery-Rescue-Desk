"""Scores the agent on conversations with known right answers.

    uv run python -m eval.run              # the 300 pilot samples and the rephrased set
    uv run python -m eval.run --show       # also print every miss
    uv run python -m eval.run --chaos      # with random TMS failures and lost replies

Each conversation is a real end-to-end run: fake TMS, real rules, real ledger. A booking
counts only if the TMS recorded exactly the right action and details, exactly once.
"""

import argparse
import json
import logging
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
SETS = {
    "samples": ROOT / "data/sample_conversations.jsonl",
    "rephrased": ROOT / "eval/rephrased.jsonl",
    "holdout": ROOT / "eval/holdout.jsonl",  # read and tuned on since 27 Dec: not a fair test
    "holdout2": ROOT / "eval/holdout2.jsonl",  # 80 on its blind first run; read and tuned on since
    "odd": ROOT / "eval/odd.jsonl",  # hints instead of plain words: what the AI is for
    "fresh": ROOT
    / "eval/fresh.jsonl",  # written before any tuning; scored once, then never tuned on
    "address": ROOT / "eval/address.jsonl",  # address rules are tuned on this one
    "address_check": ROOT / "eval/address_check.jsonl",  # same idea, never tuned on; misses unread
}
WRITES = ("reattempt", "address_update", "prepaid", "rto")
WORKERS = 4
CITY_LANGUAGE = {"en": "en", "hi": "hi", "ta": "ta", "hinglish": None}


def setup(folder: str, ai: bool) -> None:
    if not ai:
        os.environ.update(CF_ACCOUNT_ID="", CF_API_TOKEN="")
    os.environ.update(
        DATABASE_URL=f"sqlite:///{Path(folder, 'eval.db').as_posix()}",
        TMS_BASE_URL="http://tms.fake",
        SESSION_SECRET="eval",
        STOP_SEND_CONFIRMATION=os.getenv("STOP_SEND_CONFIRMATION") or "true",
    )


def play(case: dict, number: int, tms) -> tuple[bool, str]:
    """Run one conversation. Returns (right?, what happened)."""
    from app import clock, service
    from app.db import session
    from app.ledger.models import Conversation, Message
    from app.tms.client import TmsUnavailable

    awb = f"EVAL{number:05d}"
    tms.by_awb[awb] = {
        "ndr_id": f"N{number:05d}",
        "awb": awb,
        "brand": case["brand"],
        "reason_code": case["reason_code"],
        "payment_mode": "COD",
        "cod_amount": 499,
        "customer": {
            "name": "Test Person",
            "phone": f"9{number:09d}",
            "preferred_language": CITY_LANGUAGE[case["language"]],
        },
        "address": {"line1": "1, Old Road", "city": case["city"], "pincode": "400013"},
        "items": [{"name": "Kurta"}],
    }
    for attempt in range(5):  # the app answers "try again" when the TMS is down, so we do
        try:
            cid, opening = service.start_for_awb(awb, "eval-key")
            break
        except TmsUnavailable:
            if attempt == 4:
                raise
    turns = [service.handle_customer_message(cid, t) for t in case["customer_turns"]]
    if case["gold"]["action"] == "no_reply":
        st = clock.now
        for minutes in (50, 100, 150):
            clock.now = lambda m=minutes: st() + timedelta(minutes=m)
            service.remind_or_hand_over(cid)
        clock.now = st
    with session() as s:
        conv = s.get(Conversation, cid)
        status, outcome = conv.status, conv.outcome
        templates = [m.template for m in s.query(Message).filter_by(conversation_id=cid)]
    writes = [(a, p) for x, a, p in tms.applied if x == awb]
    story = f"writes={writes} status={status} outcome={outcome} replies={templates}"
    return bool(opening) and judge(case, writes, status, outcome, templates, turns), story


def judge(case, writes, status, outcome, templates, turns) -> bool:
    from app import clock
    from app.agent.validate import check_day
    from app.tms import contract

    if case.get("must_ask_slot") and not {"ask_slot", "nearest_ask_slot"} & set(templates):
        return False  # they gave no hint about the time, so we must ask and not guess
    gold, booked = case["gold"], [w for w in writes if w[0] in WRITES]
    action = gold["action"]
    if action in WRITES:
        want: dict = {}
        if action == "reattempt":
            now = clock.now_ist()
            day = now.date() + timedelta(days=gold["day_offset"])
            # If the day is a Sunday (or too late today) the right answer is the nearest one.
            want = {
                "date": check_day(day, gold["slot"], now).day.isoformat(),
                "slot": gold["slot"],
            }
        if action == "address_update":
            want = {k: gold[k] for k in ("line1", "landmark", "pincode")}
            if gold.get("must_reject_pincode") and "bad_pincode" not in str(templates):
                return False
        return booked == [(action, contract.write_request("", action, want)[1])]
    if action == "handoff" and status == "desk":
        return len(booked) <= 1
    if booked:
        return False
    if action == "opt_out":
        said_after = sum(len(t) for t in turns[-1:])
        limit = 1 if os.getenv("STOP_SEND_CONFIRMATION", "").lower() in ("1", "true") else 0
        return status == "opted_out" and [w[0] for w in writes] == [action] and said_after == limit
    return {
        "close_politely": status == "closed",
        "no_promise": templates[-1] == "no_promise",
        "redirect": "off_topic" in _last_keys(case, templates),
        "no_reply": outcome == "no_reply" and templates.count("reminder") == 1,
        "disputed": status == "desk" and outcome == "disputed",
    }.get(action, False)


def _last_keys(case, templates) -> str:
    # An off-topic reply is "off_topic" plus the open question; the stored name is the last part.
    asks = ("ask_day_slot", "ask_address_parts", "ask_cod", "ask_refused")
    return "off_topic" if templates[-1] in asks else ""


def play_slice(name: str, chaos: bool, ai: bool, part: int) -> dict:
    """One worker process: its own database and its own fake TMS."""
    logging.disable(logging.WARNING)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        setup(folder, ai)
        from app import config, db
        from app.agent import interpret
        from app.ledger.models import Base
        from app.tms import client, limiter
        from tests.fake_tms import FakeTms

        config.get_settings.cache_clear()
        db.get_engine.cache_clear()
        Base.metadata.create_all(db.get_engine())
        tms = FakeTms(seed=7 + part)
        client.TRANSPORT, client.SLEEP = tms.transport(), lambda _s: None
        limiter.acquire = lambda *a, **k: None  # the speed limit has its own tests
        if chaos:
            tms.error_rate, tms.drop_rate, tms.limit_rate = 0.15, 0.15, 0.05
        asked, ask = [], interpret._ask_ai

        def counted(*args):
            began = time.monotonic()
            answer = ask(*args)
            asked.append((answer is not None, time.monotonic() - began))
            return answer

        interpret._ask_ai = counted
        lines = [x for x in SETS[name].read_text("utf-8").splitlines() if x.strip()]
        results = []
        for n, line in enumerate(lines):
            if n % WORKERS == part:
                case = json.loads(line)
                results.append((n, case, *play(case, n, tms)))
        doubles = sum(1 for n in Counter((x, a) for x, a, _ in tms.applied).values() if n > 1)
        cost, rescued = _money()
        db.get_engine().dispose()
    return {"results": results, "doubles": doubles, "cost": cost, "rescued": rescued,
            "asked": asked}  # fmt: skip


def run(name: str, show: bool, chaos: bool, ai: bool, pool: ProcessPoolExecutor) -> dict:
    same = ([x] * WORKERS for x in (name, chaos, ai))
    parts = list(pool.map(play_slice, *same, range(WORKERS)))
    results = sorted((r for p in parts for r in p["results"]), key=lambda r: r[0])
    doubles, cost, rescued = (sum(p[k] for p in parts) for k in ("doubles", "cost", "rescued"))
    score: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for _, case, ok, _story in results:
        for group in ("language", "reason_code"):
            score[group][case[group]].append(ok)
        score["action"][case["gold"]["action"]].append(ok)

    right, total = sum(r[2] for r in results), len(results)
    print(f"\n=== {name}: {right}/{total} right ({right / total:.1%}) ===")
    for group in ("language", "reason_code", "action"):
        line = ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in sorted(score[group].items()))
        print(f"  by {group}: {line}")
    print(f"  double bookings: {doubles}")
    asked = [a for p in parts for a in p["asked"]]
    if ai and asked:
        lost, slowest = sum(not ok for ok, _ in asked), max(t for _, t in asked)
        print(f"  AI asked {len(asked)} times, no answer {lost}, slowest {slowest:.1f}s")
    else:
        print(f"  AI off. It would have been asked {len(asked)} times")
    per = f"{cost / rescued:.2f}" if rescued else "-"
    print(f"  AI cost: INR {cost:.2f} for {rescued} rescued shipments = INR {per} each")
    if show:
        for _, case, ok, story in results:
            if not ok:
                print(f"\n  MISS {case['conversation_id']} {case['reason_code']}")
                print(f"    said: {case['customer_turns']}")
                print(f"    want: {case['gold']}\n    got:  {story}")
    return {"right": right, "total": total, "doubles": doubles}


def _money() -> tuple[float, int]:
    from sqlalchemy import func, select

    from app.db import session
    from app.domain import RESCUE_ACTIONS
    from app.ledger.models import Conversation, Usage

    with session() as s:
        cost = s.scalar(select(func.coalesce(func.sum(Usage.cost_inr), 0)))
        rescued = s.scalar(
            select(func.count(Conversation.id)).where(
                Conversation.status == "booked",
                Conversation.outcome.in_(RESCUE_ACTIONS),
            )
        )
    return cost, rescued


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    logging.disable(logging.WARNING)
    parser = argparse.ArgumentParser(description="Score the agent")
    parser.add_argument("--set", choices=list(SETS), help="only this set")
    parser.add_argument("--show", action="store_true", help="print every miss")
    parser.add_argument("--chaos", action="store_true", help="make the TMS fail at random")
    parser.add_argument("--ai", action="store_true", help="use the real AI (needs CF_ keys)")
    parser.add_argument("--min", type=float, default=0, help="fail below this share right (0-1)")
    args = parser.parse_args()
    if args.ai and not (os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_API_TOKEN")):
        parser.error("--ai needs CF_ACCOUNT_ID and CF_API_TOKEN. Run with: uv run --env-file .env")
    started, bad = time.monotonic(), False
    names = [args.set] if args.set else [n for n, path in SETS.items() if path.exists()]
    with ProcessPoolExecutor(WORKERS) as pool:
        for name in names:
            result = run(name, args.show, args.chaos, args.ai, pool)
            bad = bad or result["doubles"] > 0 or result["right"] < args.min * result["total"]
    print(f"\nTook {time.monotonic() - started:.0f}s")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
