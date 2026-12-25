"""The graders' test hooks. The shapes are fixed by the brief: never change them."""

import hashlib
import hmac

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import service
from app.config import get_settings
from app.tms.client import TmsError, TmsRejected


def _enabled() -> None:
    if not get_settings().eval_hooks_enabled:
        raise HTTPException(404)


def _seal(conversation_id: str) -> str:
    secret = get_settings().session_secret or "dev-only"
    text = f"eval:{conversation_id}"
    return hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()[:32]


def _open(given: str) -> str:
    """The id we hand out ends with our seal, so this link can't be used on a real customer."""
    conversation_id, seal = given[:-32], given[-32:]
    if not hmac.compare_digest(seal.encode(), _seal(conversation_id).encode()):
        raise HTTPException(404, "No such conversation")
    return conversation_id


router = APIRouter(prefix="/api/eval", dependencies=[Depends(_enabled)])


class Start(BaseModel):
    awb: str = Field(min_length=1, max_length=80)
    tms_api_key: str = Field(min_length=1, max_length=300)


class Said(BaseModel):
    text: str = Field(max_length=5000)


class Text(BaseModel):
    text: str


class Started(BaseModel):
    conversation_id: str
    messages: list[Text]


class Replies(BaseModel):
    messages: list[Text]


@router.post("/conversations")
def start(body: Start) -> Started:
    try:
        conversation_id, said = service.start_for_awb(body.awb.strip(), body.tms_api_key.strip())
    except service.NotFound as e:
        raise HTTPException(404, "No failed delivery with that AWB for this key") from e
    except TmsRejected as e:
        raise HTTPException(502, f"The TMS refused the request ({e.status})") from e
    except TmsError as e:
        raise HTTPException(503, "The TMS is not answering, please try again") from e
    sealed = conversation_id + _seal(conversation_id)
    return Started(conversation_id=sealed, messages=[Text(text=t) for t in said])


@router.post("/conversations/{conversation_id}/messages")
def message(conversation_id: str, body: Said) -> Replies:
    """Returns only after any TMS write-back has finished."""
    try:
        said = service.handle_customer_message(_open(conversation_id), body.text)
    except service.NotFound as e:
        raise HTTPException(404, "No such conversation") from e
    except service.Busy as e:
        raise HTTPException(409, "Still working on the previous message") from e
    return Replies(messages=[Text(text=t) for t in said])
