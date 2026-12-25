"""Answers copied from the real sandbox on 25 Dec 2026 (test parcels, made-up people)."""

import pytest

from app.tms import contract

SHIPMENT = {
    "awb": "DLVSD63B34E5",
    "brand": "Wakefit",
    "status": "NDR",
    "payment_mode": "COD",
    "cod_amount": 399,
    "address": {"line1": "108, Civil Lines", "city": "Mumbai", "pincode": "400013"},
    "next_attempt": None,
    "opted_out": False,
}
SLOT = {"date": "2026-12-26", "slot": "evening"}
ADDRESS = {"line1": "B-17, Green Park", "landmark": "Near SBI ATM", "pincode": "400013"}


@pytest.mark.parametrize(
    ("action", "payload", "after"),
    [
        ("reattempt", SLOT, {"status": "REATTEMPT_SCHEDULED", "next_attempt": SLOT}),
        ("address_update", ADDRESS, {"address": {**ADDRESS, "city": "Mumbai"}}),
        ("prepaid", {}, {"payment_mode": "PREPAID_PENDING"}),
        ("rto", {}, {"status": "RTO_CONFIRMED"}),
        ("opt_out", {}, {"opted_out": True}),
    ],
)
def test_read_back_knows_before_from_after(action, payload, after):
    assert contract.write_is_recorded(SHIPMENT, action, payload) is False
    assert contract.write_is_recorded(SHIPMENT | after, action, payload) is True
    assert contract.write_is_recorded({}, action, payload) is None


def test_a_different_slot_is_not_our_booking():
    other = SHIPMENT | {"next_attempt": {**SLOT, "slot": "morning"}}
    assert contract.write_is_recorded(other, "reattempt", SLOT) is False


def test_paths_and_bodies_match_the_docs():
    assert contract.feed_request(2) == ("/v1/ndr", {"status": "open", "page": 2, "per_page": 50})
    assert contract.ndr_request("A1") == ("/v1/ndr", {"awb": "A1"})
    assert contract.write_request("A1", "prepaid", {}) == (
        "/v1/shipments/A1/payment-mode",
        {"mode": "prepaid"},
    )
    path, body = contract.write_request("A1", "rto", {})
    assert path == "/v1/shipments/A1/rto" and body["reason"]
    assert contract.write_request("A1", "reattempt", SLOT) == ("/v1/shipments/A1/reattempt", SLOT)


def test_last_page():
    assert contract.feed_has_more({"data": [], "next_page": 3}) is True
    assert contract.feed_has_more({"data": [], "next_page": None}) is False
