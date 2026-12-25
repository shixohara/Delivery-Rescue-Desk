"""EVERYTHING WE KNOW ABOUT THE TMS API LIVES IN THIS ONE FILE.

Checked against the docs page and against real sandbox answers on 25 Dec 2026.
If the TMS changes, change this file and tests/fake_tms.py together. Nothing else in the
app knows a TMS path or field name.
"""

from typing import Any
from urllib.parse import quote

PAGE_SIZE = 50
RTO_REASON = "Customer confirmed the return"


def auth_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


# ---------- reads ----------
def feed_request(page: int) -> tuple[str, dict[str, Any]]:
    return "/v1/ndr", {"status": "open", "page": page, "per_page": PAGE_SIZE}


def ndr_request(awb: str) -> tuple[str, dict[str, Any]]:
    """One failed delivery. An unknown AWB gives an empty list, not a 404."""
    return "/v1/ndr", {"awb": awb}


def shipment_path(awb: str) -> str:
    return f"/v1/shipments/{quote(awb, safe='')}"


def pincode_path(pincode: str) -> str:
    return f"/v1/pincodes/{quote(pincode, safe='')}"


# ---------- writes ----------
WRITE_PATHS = {
    "reattempt": "/reattempt",
    "address_update": "/address",
    "prepaid": "/payment-mode",
    "rto": "/rto",
    "opt_out": "/opt-out",
}
# Fields the TMS wants that are always the same, so the ledger does not store them.
FIXED_FIELDS = {"prepaid": {"mode": "prepaid"}, "rto": {"reason": RTO_REASON}}


def write_request(awb: str, action: str, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Path and JSON body for a write. `payload` is what the ledger stores.

    An address goes without a city: the TMS then keeps the one it has (tested). We only ask
    customers for house, landmark and pincode, so sending a city would be a guess.
    """
    body = {**FIXED_FIELDS.get(action, {}), **payload}
    return shipment_path(awb) + WRITE_PATHS[action], body


# ---------- reading responses ----------
def feed_items(body: Any) -> list[dict[str, Any]]:
    rows = body.get("data") if isinstance(body, dict) else None
    if not isinstance(rows, list):
        raise ValueError("NDR feed response has no list of events")  # noqa: TRY004
    return rows


def feed_has_more(body: dict[str, Any]) -> bool:
    return body.get("next_page") is not None


def is_open(ndr: dict[str, Any]) -> bool:
    return ndr.get("status", "open") == "open"


def is_serviceable(body: dict[str, Any]) -> bool:
    return bool(body.get("serviceable"))


def write_is_recorded(body: dict[str, Any], action: str, payload: dict[str, Any]) -> bool | None:
    """Read-back: does the shipment show our write? None when the answer cannot tell us."""

    def matches(field: str) -> bool | None:
        if field not in body:
            return None
        found = body[field] or {}
        return all(found.get(k) == v for k, v in payload.items())

    if action == "reattempt":
        return matches("next_attempt")
    if action == "address_update":
        return matches("address")
    if action == "opt_out":
        value = body.get("opted_out")
        return value if isinstance(value, bool) else None
    if action == "prepaid":
        mode = body.get("payment_mode")
        return mode.upper().startswith("PREPAID") if isinstance(mode, str) else None
    if action == "rto":
        status = body.get("status")
        return status.upper().startswith("RTO") if isinstance(status, str) else None
    return None
