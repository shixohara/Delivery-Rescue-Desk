"""Ask the TMS to tell the live app about new failed deliveries straight away. Run once.

    uv run --env-file .env python deploy/register_webhook.py

Asks for WEBHOOK_SECRET (the value set in Vercel). It is never shown, saved or logged here.
"""

import getpass
import os
import sys
import time
from urllib.parse import quote

import httpx

APP = "https://delivery-rescue-desk.vercel.app/api/webhooks/tms"
TMS = os.getenv("TMS_BASE_URL") or "https://d2fx6o52qv8n2b.cloudfront.net"


def secret_works(secret: str) -> bool:
    """The live app answers 401 to a wrong secret, and 422 to a right one with an empty body."""
    return (
        httpx.post(APP, headers={"X-Webhook-Secret": secret}, json={}, timeout=60).status_code
        == 422
    )


def send(path: str, body: dict) -> httpx.Response:
    headers = {"Authorization": f"Bearer {os.environ['TMS_API_KEY']}"}
    for wait in (2, 4, 8, 0):  # the sandbox fails at random
        answer = httpx.post(TMS + path, json=body, headers=headers, timeout=30)
        if answer.status_code < 500 and answer.status_code != 429:
            break
        time.sleep(wait)
    return answer


def main() -> None:
    secret = getpass.getpass("Paste WEBHOOK_SECRET (nothing will show), then press Enter: ").strip()
    if not secret or not secret_works(secret):
        sys.exit("The live site does not accept that secret. Nothing was registered.")
    answer = send("/v1/webhooks", {"url": f"{APP}?key={quote(secret, safe='')}"})
    if not answer.is_success:
        sys.exit(f"The TMS refused ({answer.status_code}). Nothing was registered.")
    print("Registered.")
    test = send(
        "/v1/sandbox/ndr",
        {
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "language": "en",
            "customer_name": "Webhook Test",
        },
    )
    body = test.json() if test.is_success else {}
    print(
        "Test failure created:", (body.get("data") or body).get("awb", f"no ({test.status_code})")
    )


if __name__ == "__main__":
    main()
