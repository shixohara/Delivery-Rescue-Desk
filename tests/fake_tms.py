"""A pretend TMS with the real one's bad habits: random 500s, 429s, lost replies.

Follows the ASSUMED shapes in app/tms/contract.py. Update both together.
"""

import json
import random
import re
from collections import Counter
from pathlib import Path

import httpx

DATA = Path(__file__).parent.parent / "data" / "ndr_events.jsonl"


class FakeTms:
    def __init__(self, events: list[dict] | None = None, seed: int = 1):
        events = events or [json.loads(x) for x in DATA.read_text("utf-8").splitlines()]
        self.events = [json.loads(json.dumps(e)) for e in events]
        self.by_awb = {e["awb"]: e for e in self.events}
        self.random = random.Random(seed)
        self.error_rate = self.limit_rate = self.drop_rate = 0.0
        self.script: list[
            str
        ] = []  # force the next results: "500", "429", "drop", "ok"
        self.replies: dict[str, dict] = {}  # Idempotency-Key -> first answer
        self.applied: list[tuple[str, str, dict]] = []  # writes that really happened
        self.calls: list[tuple[str, str]] = []
        self.keys_seen: list[str | None] = []
        self.unserviceable = {"999999"}

    def applied_count(self, awb: str) -> Counter:
        return Counter(a for x, a, _ in self.applied if x == awb)

    def _fate(self) -> str:
        if self.script:
            return self.script.pop(0)
        roll = self.random.random()
        for name, rate in (
            ("500", self.error_rate),
            ("429", self.limit_rate),
            ("drop", self.drop_rate),
        ):
            if roll < rate:
                return name
            roll -= rate
        return "ok"

    def handle(
        self, method, path, params, headers, body
    ) -> tuple[int, dict | None, dict]:
        """Returns status, JSON, headers. JSON None means the reply was lost."""
        self.calls.append((method, path))
        headers = {k.lower(): v for k, v in headers.items()}
        if not headers.get("authorization"):
            return 401, {"error": "no key"}, {}
        fate = self._fate()
        if fate == "500":
            return 500, {"error": "oops"}, {}
        if fate == "429":
            return 429, {"error": "slow down"}, {"Retry-After": "1"}
        status, answer = self._answer(method, path, params, headers, body)
        return (504, None, {}) if fate == "drop" else (status, answer, {})

    def _answer(self, method, path, params, headers, body):
        if path == "/v1/ndrs":
            page, size = int(params.get("page", 1)), 50
            rows = self.events[(page - 1) * size : page * size]
            return 200, {
                "data": [self._public(e) for e in rows],
                "page": page,
                "has_more": page * size < len(self.events),
            }
        if m := re.fullmatch(r"/v1/pincodes/(\w+)", path):
            pin = m[1]
            if not re.fullmatch(r"[1-9]\d{5}", pin):
                return 422, {"error": "bad pincode"}
            return 200, {"pincode": pin, "serviceable": pin not in self.unserviceable}
        m = re.fullmatch(r"/v1/shipments/([^/]+)(?:/([\w-]+))?", path)
        if not m or m[1] not in self.by_awb:
            return 404, {"error": "not found"}
        event = self.by_awb[m[1]]
        if method == "GET":
            return 200, self._public(event)
        action = {"address": "address_update", "opt-out": "opt_out"}.get(m[2], m[2])
        key = headers.get("idempotency-key")
        self.keys_seen.append(key)
        if key and key in self.replies:
            return 200, self.replies[key]
        self.applied.append(
            (m[1], action, body)
        )  # no key, or a new key: really happens
        if action == "opt_out":
            event["opted_out"] = True
        else:
            event["resolution"] = {"action": action, "details": body}
        answer = {"ok": True, "action": action}
        if key:
            self.replies[key] = answer
        return 200, answer

    @staticmethod
    def _public(event: dict) -> dict:
        return {"resolution": None, "opted_out": False, **event}

    # ----- plug into httpx -----
    def transport(self) -> httpx.MockTransport:
        def respond(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content) if request.content else {}
            status, answer, headers = self.handle(
                request.method,
                request.url.path,
                dict(request.url.params),
                dict(request.headers),
                body,
            )
            if answer is None:
                raise httpx.ReadTimeout("reply lost", request=request)
            return httpx.Response(status, json=answer, headers=headers)

        return httpx.MockTransport(respond)
