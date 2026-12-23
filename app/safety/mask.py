"""Hide personal data before any AI call, log line or stored message."""

import re
from collections.abc import Iterable

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
UPI = re.compile(r"\b[\w.-]{2,}@[a-zA-Z]{2,}\b")
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9]\d(?:[\s-]?\d){8}(?!\d)")
PINCODE = re.compile(r"(?<!\d)[1-9]\d{2}[\s-]?\d{3}(?!\d)")
LONG_NUMBER = re.compile(r"(?<![\d-])\d{4,}(?![\d-])")
HOUSE = re.compile(
    r"\b(?:flat|house|plot|door|h\.?\s?no|room|shop|block|makaan|makan)\b\.?\s*"
    r"(?:no\.?|number)?\s*[:#-]?\s*[a-z]{0,2}[-/]?\d+[a-z]?(?:[/-]\w+)?",
    re.IGNORECASE,
)
NAME_INTRO = re.compile(
    r"((?:\bmy name is|\bname is|\bmera naam|\bnaam|मेरा नाम|என் பெயர்)\s+)"
    r"([^\s,.।!?]+(?:\s+[A-Z][^\s,.।!?]+)?)",
    re.IGNORECASE,
)


def _digits_to_ascii(text: str) -> str:
    """Turn Hindi and Tamil digits into 0-9 so number rules see them."""
    return "".join(
        str(int(c)) if c.isdecimal() and not c.isascii() else c for c in text
    )


def mask_text(text: str, secrets: Iterable[tuple[str | None, str]] = ()) -> str:
    """`secrets` are known values for this customer, e.g. ("Kavya Sharma", "[NAME]")."""
    text = _digits_to_ascii(text)
    for value, label in sorted(secrets, key=lambda p: -len(p[0] or "")):
        if not value or not value.strip():
            continue
        text = re.sub(re.escape(value.strip()), label, text, flags=re.IGNORECASE)
        if label == "[NAME]":
            for part in value.split():
                if len(part) > 2:
                    text = re.sub(
                        rf"(?<!\w){re.escape(part)}(?!\w)",
                        label,
                        text,
                        flags=re.IGNORECASE,
                    )
    text = EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    text = UPI.sub("[UPI]", text)
    text = NAME_INTRO.sub(r"\1[NAME]", text)
    text = HOUSE.sub("[HOUSE]", text)
    text = PINCODE.sub("[PINCODE]", text)
    return LONG_NUMBER.sub("[NUMBER]", text)


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return f"******{digits[-4:]}" if len(digits) >= 4 else ""
