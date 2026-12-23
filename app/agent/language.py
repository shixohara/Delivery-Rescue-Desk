"""Which language to write in."""

import re

from app.agent.words import norm, words
from app.domain import LANGS, Lang

# Only for the very first message, when the shipment has no preferred language.
CITY: dict[str, Lang] = {
    "chennai": "ta",
    "coimbatore": "ta",
    "delhi": "hinglish",
    "lucknow": "hinglish",
    "patna": "hinglish",
    "jaipur": "hinglish",
    "mumbai": "hinglish",
    "pune": "hinglish",
    "bengaluru": "en",
    "hyderabad": "en",
}

_HINGLISH = words(
    *[
        "hai",
        "hain",
        "haan",
        "han",
        "haa",
        "nahi",
        "nahin",
        "nhi",
        "mat",
        "kal",
        "kl",
        "parso",
        "parson",
        "prso",
        "aaj",
        "abhi",
        "bhej",
        "bhejo",
        "bhejna",
        "bhejdo",
        "karo",
        "kro",
        "krdo",
        "kar",
        "karna",
        "do",
        "chahiye",
        "chaiye",
        "chahie",
        "mera",
        "meri",
        "mujhe",
        "main",
        "mai",
        "mein",
        "kya",
        "kyu",
        "kyun",
        "kaun",
        "aap",
        "tum",
        "tha",
        "thi",
        "raha",
        "ghar",
        "ke",
        "ka",
        "ki",
        "ko",
        "se",
        "bhai",
        "bhaiya",
        "bhaiyya",
        "ji",
        "theek",
        "thik",
        "sahi",
        "galat",
        "subah",
        "shaam",
        "dopahar",
        "wapas",
        "paise",
        "liya",
        "diya",
        "gaya",
        "aaya",
        "aana",
        "aa",
        "jao",
        "bilkul",
        "baje",
        "baad",
        "paas",
        "pehle",
        "lunga",
        "dunga",
        "kiya",
        "hoon",
        "hu",
        "wala",
        "bol",
        "batao",
        "yaar",
        "log",
        "band",
    ]
)
_ENGLISH = words(
    *[
        "the",
        "is",
        "it",
        "i",
        "you",
        "my",
        "me",
        "please",
        "pls",
        "plz",
        "want",
        "don't",
        "dont",
        "not",
        "tomorrow",
        "tmrw",
        "today",
        "yes",
        "yeah",
        "no",
        "deliver",
        "delivery",
        "send",
        "come",
        "after",
        "morning",
        "evening",
        "afternoon",
        "address",
        "wrong",
        "can",
        "will",
        "this",
        "near",
        "and",
        "for",
        "order",
        "ordered",
        "cancel",
        "return",
        "pay",
        "have",
        "was",
        "what",
        "okay",
        "correct",
        "day",
        "in",
        "at",
        "to",
    ]
)
_ROMAN_TAMIL = words("naalai|nalaiku|naalaikku|vendam|venam|illai|venum|anuppunga|vaanga|irukku")


def first_language(preferred: str | None, city: str) -> Lang:
    if preferred in LANGS:
        return preferred
    return CITY.get((city or "").strip().lower(), "en")


def detect(text: str, current: Lang) -> Lang:
    """Follow the customer. Unclear messages ("ok", "STOP", an address) change nothing."""
    hindi = len(re.findall("[\u0900-\u097f]", text))
    tamil = len(re.findall("[\u0b80-\u0bff]", text))
    if hindi or tamil:
        return "hi" if hindi >= tamil else "ta"
    t = norm(text)
    if _ROMAN_TAMIL.search(t):
        return "ta"
    hinglish, english = len(_HINGLISH.findall(t)), len(_ENGLISH.findall(t))
    # "do", "main" and "to" exist in both; the side with more words wins.
    if hinglish > english or (hinglish and hinglish == english and current == "hinglish"):
        return "hinglish"
    if english > hinglish and (english >= 2 or current != "hinglish"):
        # One stray English word ("Yes", "please") does not switch a Hindi/Tamil customer.
        return "en" if english >= 2 or current == "en" else current
    return current
