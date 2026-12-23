"""Text clean-up and word matching that works for English, Hindi and Tamil letters."""

import re
import unicodedata

_HI, _TA = "\u0900-\u097f", "\u0b80-\u0bff"


def norm(text: str) -> str:
    """Lower case, one spelling for look-alike letters, normal digits, single spaces."""
    return _same_letters(text.lower())


def _same_letters(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'")
    text = re.sub("[\u200b-\u200d\ufeff\u093c]", "", text).replace("\u0901", "\u0902")
    text = "".join(str(int(c)) if c.isdecimal() else c for c in text)
    return re.sub(r"\s+", " ", text).strip()


def words(*patterns: str) -> re.Pattern[str]:
    """Match any of these whole words or phrases.

    Python's word boundary breaks on Hindi and Tamil vowel signs, so those scripts get
    their own. Tamil adds endings to words, so only the start of a Tamil word is fixed.
    """
    parts = []
    for p in patterns:
        # Not norm(): lower-casing a pattern would turn \\S into \\s and change its meaning.
        p = _same_letters(p).replace(" ?", r"\s*").replace(" ", r"\s+")
        if re.search(f"[{_TA}]", p):
            parts.append(f"(?<![{_TA}])(?:{p})[{_TA}]*")
        elif re.search(f"[{_HI}]", p):
            parts.append(f"(?<![{_HI}])(?:{p})(?![{_HI}])")
        else:
            parts.append(rf"(?<!\w)(?:{p})(?!\w)")
    return re.compile("|".join(parts))
