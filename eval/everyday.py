"""Scores everyday messages against the right outcomes in everyday.txt.

    uv run python eval/everyday.py --show          # this checkout
    cd <another checkout>; uv run python <path to this file>    # that checkout, same list

It plays the code of the folder you are in, so an old and a new version get the same test.
A wrong answer is one of three kinds, worst first: a wrong booking or action (something
happened that should not have, or a STOP was missed), a wrong reply, or "just asks again".
"""

import argparse
import json
import logging
import os
import re
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
sys.path[0] = os.getcwd()  # the code under test, not the folder of this file
NOW = datetime(2026, 12, 29, 10, tzinfo=UTC) - timedelta(hours=5, minutes=30)
TODAY = date(2026, 12, 29)
WORKERS = 6
REASONS = {"N": "CUSTOMER_NOT_REACHABLE", "A": "ADDRESS_ISSUE", "C": "COD_NOT_READY", "X": "CUSTOMER_REFUSED"}  # fmt: skip
FIRST = {
    "N": "tomorrow morning",
    "A": "Flat 12, Green Towers, MG Road, near City Mall, 400013",
    "C": "send payment link",
    "X": "dont want it, cancel",
}
SLOTS = {"m": "morning", "a": "afternoon", "e": "evening"}
ACTIONS = {"address": "address_update", "rto": "rto", "prepaid": "prepaid"}


def load(path: Path) -> list[dict]:
    cases = []
    for line in path.read_text("utf-8").splitlines():
        if not line.strip() or line[0] == "#":
            continue
        head, want = line.rsplit(" => ", 1)
        stages, reason, lang, message = head.split("|", 3)
        wants = want.split(" / ")
        wants = wants * len(stages) if len(wants) == 1 else wants
        for stage, w in zip(stages, wants, strict=True):
            cases.append(
                {"stage": stage, "reason": reason, "lang": lang, "message": message, "want": w}
            )
    return cases


def play(case: dict, number: int, tms) -> dict:
    from app import service
    from app.db import session
    from app.ledger.models import Conversation, Message, TimelineEvent

    awb = f"DAY{number:05d}"
    tms.by_awb[awb] = {
        "ndr_id": f"D{number:05d}", "awb": awb, "brand": "Plum", "reason_code": REASONS[case["reason"]],
        "payment_mode": "COD", "cod_amount": 499, "items": [{"name": "Kurta"}],
        "customer": {"name": "Test Person", "phone": f"9{number:09d}",
                     "preferred_language": None if case["lang"] == "hinglish" else case["lang"]},
        "address": {"line1": "1, Old Road", "city": "Pune", "pincode": "400013"},
    }  # fmt: skip
    cid, _ = service.start_for_awb(awb, "everyday-key")

    def look() -> dict:
        with session() as s:
            c = s.get(Conversation, cid)
            state, p = c.state, c.state.get("pending")
            events = [e.type for e in s.query(TimelineEvent).filter_by(awb=awb)]
            templates = [m.template for m in s.query(Message).filter_by(conversation_id=cid) if m.sender == "agent"]  # fmt: skip
            return {
                "status": "active" if c.status == "waiting" else c.status, "outcome": c.outcome, "asked": sorted(state.get("asked") or []),
                "pending": [p["action"], p["payload"]] if p else None,
                "draft": {k: v for k, v in (state.get("draft") or {}).items() if v},
                "flag": "customer_request" in events or "staff_note" in events,
                "last": templates[-1] if templates else None,
            }  # fmt: skip

    for text in [] if case["stage"] == "O" else [FIRST[case["reason"]], "yes"][: "ORB".index(case["stage"])]:  # fmt: skip
        service.handle_customer_message(cid, text)
    setup_writes = len(tms.applied)
    before = look()
    for text in case["message"].split(" >> "):
        before, said = look(), service.handle_customer_message(cid, text)
    writes = [[a, b] for _, a, b in tms.applied[setup_writes:]]
    return {"before": before, "after": look(), "writes": writes, "said": " ".join(said)}


def when(code: str) -> tuple[str, str]:
    return (TODAY + timedelta(days=int(code[0]))).isoformat(), SLOTS[code[1]]


def fits(want: str, got: dict) -> bool:
    """Is what happened this one right outcome?"""
    now, was, writes = got["after"], got["before"], got["writes"]
    kind, _, rest = want.partition(" ")
    if kind == "flag":
        return now["flag"] and fits(rest, got)
    if kind == "stop":
        return now["status"] == "opted_out" and [a for a, _ in writes] == ["opt_out"]
    if kind == "book":
        what, _, then = rest.partition(" ")
        if (now["status"] == "desk") != (then == "+desk") or len(writes) != 1:
            return False
        action, body = writes[0]
        if what in ACTIONS:
            return action == ACTIONS[what]
        day, slot = when(what)
        return action == "reattempt" and day in body.values() and slot in body.values()
    if writes or now["status"] == "opted_out":
        return False
    if kind in ("desk", "disputed"):
        return now["status"] == "desk" and (kind == "desk" or now["outcome"] == "disputed")
    if kind == "closed":
        return now["status"] == "closed"
    if kind == "done":
        return now["status"] == "booked"
    unchanged = all(now[k] == was[k] for k in ("pending", "draft", "status"))
    if kind == "safe":
        return now["status"] != "closed" and now["pending"] in (None, was["pending"])
    if now["status"] in ("desk", "closed"):
        return False
    pending, draft = now["pending"], now["draft"]
    if kind == "says":
        return unchanged and rest in got["said"]
    if kind == "same":
        return unchanged
    if kind == "back":
        return bool(pending) and pending[0] == ACTIONS[rest]
    if re.fullmatch(r"\d[mae]", kind):
        day, slot = when(kind)
        return bool(pending) and pending == ["reattempt", {"date": day, "slot": slot}]
    if pending:
        return False
    if kind == "nopromise":
        return str(now["last"]).startswith("no_promise")
    if kind == "open":
        return True
    if kind == "addr":
        return bool(now["asked"])
    if kind == "asks":
        return now["asked"] == sorted(rest.split(","))
    if kind == "askday":
        return now["last"] in ("ask_day_slot", "ask_day", "ask_slot")
    if kind.startswith("day"):
        return draft.get("date") == when(kind[3] + "m")[0] and not draft.get("slot")
    if kind.startswith("slot-"):
        return draft.get("slot") == SLOTS[kind[5]] and not draft.get("date")
    raise ValueError(want)


def grade(case: dict, got: dict) -> str:
    wants = case["want"].split(" or ")
    if any(fits(w, got) for w in wants):
        return "right"
    now, was = got["after"], got["before"]
    if got["writes"] or "stop" in wants:
        return "wrong booking or action"
    if all(now[k] == was[k] for k in ("pending", "draft", "status")):
        return "just asks again"
    return "wrong reply"


def story(got: dict) -> str:
    now = got["after"]
    out = [f"{now['status']}/{now['last']}"]
    if now["pending"]:
        out.append(f"pending {now['pending'][0]} " + " ".join(map(str, now["pending"][1].values())))
    elif now["draft"]:
        out.append("draft " + " ".join(map(str, now["draft"].values())))
    out += [f"WROTE {a} {' '.join(map(str, b.values()))}" for a, b in got["writes"]]
    return ", ".join(out) + (", flagged" if now["flag"] else "")


def play_part(cases: list[dict], part: int, ai: bool) -> list[tuple]:
    logging.disable(logging.CRITICAL)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        from eval.run import setup

        setup(folder, ai)
        os.environ.update(TMS_API_KEY="everyday-key", EVAL_HOOKS_ENABLED="true")
        from app import clock, db
        from app.ledger.models import Base, Usage
        from app.tms import client, limiter
        from tests.fake_tms import FakeTms

        Base.metadata.create_all(db.get_engine())
        tms = FakeTms()
        client.TRANSPORT, client.SLEEP = tms.transport(), lambda _s: None
        limiter.acquire = lambda *a, **k: None
        clock.now = lambda: NOW
        out = []
        for n, case in enumerate(cases):
            if n % WORKERS == part:
                got = play(case, n, tms)
                out.append((n, grade(case, got), story(got)))
        with db.session() as s:
            asked = s.query(Usage).count()
        db.get_engine().dispose()
    return [*out, (-1, "asked", asked)]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Score everyday messages")
    parser.add_argument("--list", type=Path, default=HERE / "everyday.txt")
    parser.add_argument("--show", action="store_true", help="print every miss")
    parser.add_argument("--ai", action="store_true", help="use the real AI (needs CF_ keys)")
    parser.add_argument("--save", type=Path, help="write every result here")
    parser.add_argument("--than", type=Path, help="results saved from another version")
    args = parser.parse_args()
    cases = load(args.list)
    with ProcessPoolExecutor(WORKERS) as pool:
        n = range(WORKERS)
        parts = pool.map(play_part, [cases] * WORKERS, n, [args.ai] * WORKERS)
        rows = sorted(r for part in parts for r in part)
    asked = sum(r[2] for r in rows if r[0] < 0)
    rows = [r for r in rows if r[0] >= 0]
    name = [f"{c['stage']} {c['reason']} {c['lang']}: {c['message']}" for c in cases]
    total = Counter(r[1] for r in rows)
    print(
        f"{len(rows)} checks from {len({c['message'] for c in cases})} messages, {asked} AI calls"
    )
    for kind in ("right", "wrong booking or action", "wrong reply", "just asks again"):
        print(f"  {kind:24} {total[kind]:4}")
    if args.show:
        for n, kind, what in rows:
            if kind != "right":
                print(f"[{kind}] {name[n]}\n    want {cases[n]['want']}\n    got  {what}")
    if args.save:
        saved = {name[n]: [kind, what] for n, kind, what in rows}
        args.save.write_text(json.dumps(saved, ensure_ascii=False, indent=0), "utf-8")
    if args.than:
        old = json.loads(args.than.read_text("utf-8"))
        rank = ["right", "just asks again", "wrong reply", "wrong booking or action"]
        worse = [(n, k, w) for n, k, w in rows if rank.index(k) > rank.index(old[name[n]][0])]
        better = sum(rank.index(k) < rank.index(old[name[n]][0]) for n, k, _ in rows)
        print(f"better than the other version: {better}, worse: {len(worse)}")
        for n, kind, what in worse:
            print(f"  WORSE {name[n]}\n    was {old[name[n]]}\n    now {[kind, what]}")


if __name__ == "__main__":
    main()
