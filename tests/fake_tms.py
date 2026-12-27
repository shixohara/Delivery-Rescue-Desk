"""A pretend TMS with the real one's bad habits: random 500s, 429s, lost replies.

Copies the paths and answers the real sandbox gave on 25 Dec 2026. Keep it in step with
app/tms/contract.py.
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
        self.shipments: dict[str, dict] = {}
        self.random = random.Random(seed)
        self.error_rate = self.limit_rate = self.drop_rate = 0.0
        self.script: list[str] = []  # force the next results: "500", "429", "drop", "ok"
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

    def handle(self, method, path, params, headers, body) -> tuple[int, dict | None, dict]:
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
        if fate == "429-long":  # the real one can ask for most of a minute
            return 429, {"error": "slow down"}, {"Retry-After": "55"}
        status, answer = self._answer(method, path, params, headers, body)
        return (504, None, {}) if fate == "drop" else (status, answer, {})

    def _answer(self, method, path, params, headers, body):
        if path == "/v1/ndr":
            if awb := params.get("awb"):
                rows = [self.by_awb[awb]] if awb in self.by_awb else []
            else:
                rows = [e for e in self.events if self._status(e) == params["status"]]
            page, size = int(params.get("page", 1)), int(params.get("per_page", 50))
            return 200, {
                "data": [
                    {**e, "status": self._status(e)} for e in rows[(page - 1) * size : page * size]
                ],
                "page": page,
                "per_page": size,
                "total": len(rows),
                "next_page": page + 1 if page * size < len(rows) else None,
            }
        if m := re.fullmatch(r"/v1/pincodes/(\w+)", path):
            pin = m[1]
            valid = bool(re.fullmatch(r"[1-9]\d{5}", pin))
            served = valid and pin not in self.unserviceable
            return 200, {"pincode": pin, "valid": valid, "serviceable": served}
        m = re.fullmatch(r"/v1/shipments/([^/]+)(?:/([\w-]+))?", path)
        if not m or m[1] not in self.by_awb:
            return 404, {"error": "not found"}
        shipment = self._shipment(m[1])
        if method == "GET":
            return 200, json.loads(json.dumps(shipment))
        action = {
            "reattempt": "reattempt",
            "address": "address_update",
            "payment-mode": "prepaid",
            "rto": "rto",
            "opt-out": "opt_out",
        }.get(m[2])
        if action is None:
            return 404, {"error": {"code": "NOT_FOUND"}}
        key = headers.get("idempotency-key")
        self.keys_seen.append(key)
        if key and key in self.replies:
            return 200, self.replies[key]
        self.applied.append((m[1], action, body))  # no key, or a new key: really happens
        if action == "reattempt":
            shipment |= {"status": "REATTEMPT_SCHEDULED", "next_attempt": body}
        elif action == "address_update":
            shipment["address"] = {**shipment["address"], **body}
        elif action == "prepaid":
            assert body == {"mode": "prepaid"}
            shipment["payment_mode"] = "PREPAID_PENDING"
        elif action == "rto":
            assert body["reason"]
            shipment["status"] = "RTO_CONFIRMED"
        else:
            shipment["opted_out"] = True
        answer = json.loads(json.dumps(shipment))
        if key:
            self.replies[key] = answer
        return 200, answer

    def _shipment(self, awb: str) -> dict:
        event = self.by_awb[awb]
        return self.shipments.setdefault(
            awb,
            {
                "awb": awb,
                "brand": event.get("brand"),
                "status": "NDR",
                "payment_mode": event.get("payment_mode"),
                "cod_amount": event.get("cod_amount"),
                "address": dict(event.get("address") or {}),
                "next_attempt": None,
                "opted_out": False,
            },
        )

    def _status(self, event: dict) -> str:
        """Like the real one: only a new slot or a return closes the failed delivery."""
        shipment = self.shipments.get(event["awb"])
        return "closed" if shipment and shipment["status"] != "NDR" else "open"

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
