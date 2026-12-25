"""Machine-to-machine endpoints: the timer and the TMS webhook."""

import hmac

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app import service
from app.config import get_settings
from app.tms.client import TmsClient, TmsError
from app.worker import jobs

router = APIRouter(prefix="/api")
TICK_BUDGET_S = 20  # the timer website gives up after 30 seconds


def _check(given: str | None, expected: str) -> None:
    if not expected or not hmac.compare_digest((given or "").encode(), expected.encode()):
        raise HTTPException(401)


@router.api_route("/cron/tick", methods=["GET", "POST"])
def tick(authorization: str | None = Header(default=None)) -> dict:
    """Called every few minutes with the header `Authorization: Bearer <CRON_SECRET>`."""
    secret = get_settings().cron_secret
    _check(authorization, f"Bearer {secret}" if secret else "")
    return jobs.tick(budget_s=TICK_BUDGET_S)


@router.post("/webhooks/tms")
async def webhook(
    request: Request, key: str = "", x_webhook_secret: str | None = Header(default=None)
) -> dict:
    """Only a hint that something happened: we always read the real event from the TMS.

    The TMS sends no secret of its own, so ours goes in the address we register: ?key=...
    """
    _check(x_webhook_secret or key, get_settings().webhook_secret)
    try:
        body = await request.json()
        awb = str((body.get("data") or body)["awb"])[:80]
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise HTTPException(422, "no awb") from e
    return {"new": await run_in_threadpool(_fetch, awb)}


def _fetch(awb: str) -> int:
    st = get_settings()
    if not (st.tms_base_url and st.tms_api_key):
        raise HTTPException(503, "TMS is not configured")
    tenant_id = service.tenant_for_key(st.tms_api_key, pilot=True)
    try:
        ndr = TmsClient(tenant_id, st.tms_api_key, budget_s=30).ndr(awb)
        return jobs.ingest(tenant_id, ndr) if ndr else 0
    except (TmsError, KeyError):
        return 0  # polling will pick it up
