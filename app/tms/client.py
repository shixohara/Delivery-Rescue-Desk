"""Calls to the TMS: rate limited, retried, and written to the timeline."""

import logging
import time
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
)
from tenacity.wait import wait_exponential_jitter

from app import clock
from app.config import get_settings
from app.ledger import timeline
from app.tms import contract, limiter

log = logging.getLogger(__name__)

TRANSPORT: httpx.BaseTransport | None = None  # tests put the fake TMS here
SLEEP = time.sleep  # tests make this instant
MAX_TRIES = 5


class TmsError(Exception):
    pass


class TmsUnavailable(TmsError):
    """Could not get an answer. Nothing was changed by this call."""


class TmsUnclear(TmsError):
    """A write may or may not have happened. Read the shipment back."""


class TmsRejected(TmsError):
    """The TMS understood and said no (a 4xx)."""

    def __init__(self, status: int):
        super().__init__(f"TMS answered {status}")
        self.status = status


class _TryAgain(Exception):
    def __init__(self, reason: str, retry_after: float | None = None):
        super().__init__(reason)
        self.retry_after = retry_after


_backoff = wait_exponential_jitter(multiplier=0.5, max=8, jitter=0.5)


def _wait(state: RetryCallState) -> float:
    error = state.outcome.exception()
    after = getattr(error, "retry_after", None)
    return after if after is not None else _backoff(state)


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(raw) - clock.now()).total_seconds())
        except (TypeError, ValueError):
            return None


class TmsClient:
    def __init__(self, tenant_id: int, api_key: str, budget_s: float = 90):
        self.tenant_id = tenant_id
        self.api_key = api_key
        self.budget_s = budget_s

    # ----- the calls -----
    def feed_page(self, page: int) -> tuple[list[dict], bool]:
        path, params = contract.feed_request(page)
        body = self._call("read_feed", "GET", path, params=params, low_priority=True)
        return contract.feed_items(body), contract.feed_has_more(body)

    def ndr(self, awb: str) -> dict | None:
        """The failed delivery for one AWB, or None when this key has no such thing."""
        path, params = contract.ndr_request(awb)
        rows = contract.feed_items(self._call("read_ndr", "GET", path, params=params, awb=awb))
        return next((r for r in rows if r.get("awb") == awb), None)

    def shipment(self, awb: str) -> dict:
        return self._call("read_shipment", "GET", contract.shipment_path(awb), awb=awb)

    def pincode_ok(self, pincode: str, awb: str = "") -> bool:
        try:
            body = self._call("check_pincode", "GET", contract.pincode_path(pincode), awb=awb)
        except TmsRejected as e:
            if e.status in (400, 404, 422):  # unknown pincode
                return False
            raise
        return contract.is_serviceable(body)

    def write(self, awb: str, action: str, payload: dict, idempotency_key: str) -> None:
        path, body = contract.write_request(awb, action, payload)
        self._call(f"write_{action}", "POST", path, json=body, key=idempotency_key, awb=awb)

    # ----- the machinery -----
    def _call(
        self,
        name: str,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        key: str | None = None,
        awb: str = "",
        low_priority: bool = False,
    ) -> Any:
        deadline = time.monotonic() + self.budget_s
        headers = contract.auth_headers(self.api_key)
        if key:
            headers["Idempotency-Key"] = key
        is_write = key is not None
        may_have_landed = False
        retrying = Retrying(
            stop=lambda st: (
                stop_after_attempt(MAX_TRIES)(st) or time.monotonic() + st.upcoming_sleep > deadline
            ),
            wait=_wait,
            retry=retry_if_exception_type(_TryAgain),
            sleep=lambda s: SLEEP(s),
            reraise=True,
        )
        try:
            for attempt in retrying:
                with attempt:
                    number = attempt.retry_state.attempt_number
                    try:
                        limiter.acquire(
                            self.tenant_id,
                            low_priority=low_priority,
                            deadline=deadline,
                            sleep=SLEEP,
                        )
                    except limiter.QueueTimeout as e:
                        if may_have_landed:
                            raise TmsUnclear("queue full after an unclear write") from e
                        raise TmsUnavailable("rate limit queue is full") from e
                    result, body = self._once(method, path, params, json, headers)
                    self._record(awb, name, number, result)
                    if result == "lost":
                        if is_write:
                            raise TmsUnclear("no response to a write")
                        raise _TryAgain("no response")
                    if result == "not_connected":
                        raise _TryAgain("could not connect")
                    status = body.status_code
                    if status == 429:
                        after = _retry_after(body)
                        limiter.block(self.tenant_id, after if after is not None else 2)
                        raise _TryAgain("429", after)
                    if status >= 500 or status == 408:
                        may_have_landed = may_have_landed or is_write
                        raise _TryAgain(str(status))
                    if status >= 400 and may_have_landed:
                        # An earlier 5xx may have booked it. The caller reads it back.
                        raise TmsUnclear(f"{status} after an unclear write")
                    if status >= 400:
                        raise TmsRejected(status)
                    try:
                        return body.json() if body.content else {}
                    except ValueError as e:
                        if is_write:  # a garbled answer to a write is an unclear answer
                            raise TmsUnclear("unreadable response") from e
                        raise _TryAgain("unreadable response") from e
        except _TryAgain as e:
            if may_have_landed:
                raise TmsUnclear(f"gave up after retries ({e})") from e
            raise TmsUnavailable(f"gave up after retries ({e})") from e

    def _once(self, method, path, params, json, headers):
        settings = get_settings()
        try:
            with httpx.Client(
                base_url=settings.tms_base_url or "http://tms.invalid",
                timeout=settings.tms_timeout_s,
                transport=TRANSPORT,
            ) as http:
                response = http.request(method, path, params=params, json=json, headers=headers)
            return str(response.status_code), response
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            return "not_connected", None
        except httpx.TransportError:
            return "lost", None

    def _record(self, awb: str, name: str, number: int, result: str) -> None:
        log.info("tms %s try=%s result=%s", name, number, result)
        if awb:
            timeline.add(
                self.tenant_id,
                awb,
                "tms_call",
                call=name,
                attempt=number,
                result=result,
            )
