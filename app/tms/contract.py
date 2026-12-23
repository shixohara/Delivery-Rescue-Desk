"""EVERYTHING WE ASSUME ABOUT THE TMS API LIVES IN THIS ONE FILE.

!! UNCONFIRMED: written before the TMS docs page could be read. Check every line here
against the docs at TMS_BASE_URL/ before going live. If they disagree, change this file
(and tests/fake_tms.py). Nothing else in the app knows a TMS path or field name.

Known for certain (kick-off call and pilot pack): the NDR feed is paginated 50 per page,
30 calls a minute per key, 500s happen, `Idempotency-Key` is honoured on writes, there is
a pincode endpoint and an opt-out endpoint, and the shape of one NDR event.
"""

from typing import Any
from urllib.parse import quote

CONFIRMED_AGAINST_DOCS = False
PAGE_SIZE = 50


def auth_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


# ---------- reads ----------
def feed_request(page: int) -> tuple[str, dict[str, Any]]:
    return "/v1/ndrs", {"page": page, "per_page": PAGE_SIZE}


def shipment_path(awb: str) -> str:
    return f"/v1/shipments/{quote(awb, safe='')}"


def pincode_path(pincode: str) -> str:
    return f"/v1/pincodes/{quote(pincode, safe='')}"


# ---------- writes ----------
WRITE_PATHS = {
    "reattempt": "/reattempt",
    "address_update": "/address",
    "prepaid": "/prepaid",
    "rto": "/rto",
    "opt_out": "/opt-out",
}


def write_request(
    awb: str, action: str, payload: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Path and JSON body for a write. `payload` is what the ledger stores."""
    return shipment_path(awb) + WRITE_PATHS[action], dict(payload)


# ---------- reading responses ----------
def feed_items(body: Any) -> list[dict[str, Any]]:
    if isinstance(body, list):
        return body
    for name in ("data", "items", "events", "ndrs", "results"):
        if isinstance(body.get(name), list):
            return body[name]
    raise ValueError("NDR feed response has no list of events")


def feed_has_more(body: Any, page: int) -> bool:
    if isinstance(body, dict):
        meta = body.get("pagination") or body.get("meta") or body
        if isinstance(meta.get("has_more"), bool):
            return meta["has_more"]
        if meta.get("total_pages") is not None:
            return page < int(meta["total_pages"])
    return len(feed_items(body)) >= PAGE_SIZE


def ndr_from_shipment(body: dict[str, Any]) -> dict[str, Any]:
    """The NDR event for one shipment, in the same shape as the feed."""
    body = body.get("data", body)
    ndr = body.get("ndr")
    return {**body, **ndr} if isinstance(ndr, dict) else body


def is_serviceable(body: dict[str, Any]) -> bool:
    body = body.get("data", body)
    return bool(body.get("serviceable"))


def write_is_recorded(
    body: dict[str, Any], action: str, payload: dict[str, Any]
) -> bool | None:
    """Read-back: did our write land? True, False, or None when we cannot tell."""
    body = body.get("data", body)
    if action == "opt_out":
        customer = body.get("customer") or {}
        value = body.get("opted_out", customer.get("opted_out"))
        return value if isinstance(value, bool) else None
    resolution = body.get("resolution", "absent")
    if resolution == "absent":
        return None
    if not resolution:
        return False
    recorded = resolution.get("details") or {}
    return resolution.get("action") == action and all(
        recorded.get(k) == v for k, v in payload.items()
    )
