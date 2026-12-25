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


# Also English words or names: one alone never switches the language.
_SOFT_HINGLISH = words(
    "main|mai|mein|do|log|band|se|mat|han|haa|ka|ki|ke|ko|hu|ji|aa|kar|tum|tha|thi|bol|bhai|bhaiya"
)
_NAMES = words("ghar|mera|meri|diya|liya|raha|wala|aap|sahi")  # "Apna Ghar Society"
_SOFT_ENGLISH = words(  # used in an address by everyone: "near the temple"
    "near|and|the|in|at|to|no|for|address|day|delivery|order|morning|evening|it|i|me|after"
)
_MAIN_ROAD = words(
    r"main (?:road|rd|street|st|gate|door|entrance|market|bazaa?r|chowk|cross|building)"
)
_PLACE = words(
    r"road|rd|street|st|lane|gali|nagar|colony|society|apartments?|flat|floor|house|building"
    r"|towers?|heights|residency|enclave|vihar|sector|phase|block|plot|mandir|temple|hospital"
    r"|school|bank|atm|park|complex|chowk|market|marg|layout|cross|pharmacy|mall|hall|\d{6}"
)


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
    t = _MAIN_ROAD.sub(" ", t)  # not "main" = I
    hinglish = len(_HINGLISH.findall(t)) if _really_hinglish(t) else 0
    found = _ENGLISH.findall(t)
    english = len(found)
    # "do" and "to" exist in both; the side with more words wins.
    if hinglish > english or (hinglish and hinglish == english and current == "hinglish"):
        return "hinglish"
    only_address = _PLACE.search(t) and all(_SOFT_ENGLISH.fullmatch(w) for w in found)
    # One stray English word ("Yes", "please") does not switch a Hindi/Tamil customer.
    return "en" if english > hinglish and english >= 2 and not only_address else current


def _really_hinglish(t: str) -> bool:
    """One clear Hinglish word, or two doubtful ones in the same part of the message."""
    for part in re.split(r"[,.;!?\n]", t):
        found = set(_HINGLISH.findall(part))
        doubtful = {w for w in found if _SOFT_HINGLISH.fullmatch(w)}
        if _PLACE.search(part):
            doubtful |= {w for w in found if _NAMES.fullmatch(w)}
        if found - doubtful or len(doubtful) >= 2:
            return True
    return False
