"""Shared words used by every layer."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Lang = Literal["en", "hinglish", "hi", "ta"]
Slot = Literal["morning", "afternoon", "evening"]
SLOTS: tuple[Slot, ...] = ("morning", "afternoon", "evening")
LANGS: tuple[Lang, ...] = ("en", "hinglish", "hi", "ta")

# Actions that change a shipment. At most one live booking of these per NDR.
SHIPMENT_ACTIONS = ("reattempt", "address_update", "prepaid", "rto")
RESCUE_ACTIONS = ("reattempt", "address_update", "prepaid")

IntentAction = Literal[
    "reattempt",
    "address_update",
    "prepaid",
    "rto",
    "opt_out",
    "abuse",
    "discount",
    "off_topic",
    "dispute",
    "human",
    "confirm",
    "deny",
    "wants_parcel",
    "thanks",
    "request",  # only a wish for the courier, see Intent.request
    "question",  # who is this, which order, how much: a short fixed answer
    "unclear",
]


class Intent(BaseModel):
    """What a customer message means. Never contains text to show a customer."""

    model_config = ConfigDict(extra="ignore")

    action: IntentAction
    day_offset: int | None = Field(default=None, ge=-31, le=366)
    slot: Slot | None = None
    yes: bool = False  # the message also contains a clear yes
    yes_for: tuple[str, ...] = ()  # a clear yes, but only to these: "yes, return it"
    never_ordered: bool = False
    in_hours: float | None = Field(default=None, ge=0, le=400)  # "in 3 hours": from now
    not_day: bool = False  # they ruled out a day, or a time of day, and named no other
    not_slot: bool = False
    about: Literal["", "who", "order", "pay", "again"] = ""  # what a "question" is about
    # A wish for the courier that we can't book. The desk sees it; we promise nothing.
    request: Literal["", "call before coming", "give it to a guard or neighbour"] = ""
    two_times: bool = False  # two different days or times, and we can't tell which they want
    new_place: bool = False  # deliver somewhere else, or they have moved: ask for that address
    no_cash: bool = False  # they have no cash ready: offer online payment or another day
    cash: bool = False  # they will pay the courier in cash, not online
    source: Literal["rules", "ai", "rules+ai"] = "rules"
