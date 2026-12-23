"""Reads an address out of a message. Done in code: addresses never reach the AI."""

import re
import unicodedata
from dataclasses import dataclass

from app.agent.words import norm, words

_EDGE = " \t\n,.;:-\u0964|()\"'"

_PIN_WORD = (
    r"(?:pin\s*-?\s*code|pincode|pin|zip(?:\s*code)?|पिन\s*कोड|पिनकोड|पिन|பின்\s*கோடு|பின்கோடு|பின்)"
)
_PIN_LABELLED = re.compile(
    _PIN_WORD
    + r"[\s:#.=-]*(?:no\.?|number|is|hai|to|है|ஆகும்)?[\s:#.=-]*(\d(?:[\s-]?\d){2,8})(?!\d)",
    re.IGNORECASE,
)
_PIN_SIX = re.compile(r"(?<![\d/-])(\d{3}[\s-]?\d{3})(?![\d/-])")
_PIN_OTHER = re.compile(r"(?<![\d/-])(\d{4,5}|\d{7,8})(?![\d/-])")

_LANDMARK_LABEL = re.compile(
    r"(?:\bland\s*mark\b|लैंडमार्क|லேண்ட்மார்க்)(?:\s*(?:is|hai|है))?\s*[:=-]?\s*([^,.;\n\u0964]+)",
    re.IGNORECASE,
)
_LANDMARK_BEFORE = re.compile(  # near X
    r"(?:^|(?<=[\s,.;]))(?:near(?:\s*by)?|nr\.?|opposite(?:\s+to)?|opp\.?(?:\s+to)?|behind|beside|besides"
    r"|next\s+to|adjacent\s+to|in\s+front\s+of|close\s+to|across\s+from|above)\s+(?:the\s+)?([^,;\n\u0964]+)",
    re.IGNORECASE,
)
_LANDMARK_AFTER = re.compile(  # X ke paas
    r"([^,;\n\u0964]+?)\s*(?:\bk[ei]\s+(?:paas|pas|saamne|samne|peeche|piche|bagal|nazdeek|najdik|side)(?:\s+(?:me|mein))?\b"
    r"|के\s+(?:पास|सामने|पीछे|बगल|नज़दीक|नजदीक|निकट)(?:\s+में)?"
    r"|(?:க்கு\s*)?(?:அருகில்|அருகே|அருகுல|எதிரில்|எதிரே|எதிர்ல|எதிர்க்க|பக்கத்தில்|பக்கத்துல|பின்னால்|பின்னாடி|பின்புறம்|முன்னாடி))",
    re.IGNORECASE,
)
_LANDMARK_AFTER_MIXED = re.compile(  # X ke opposite, X opposite la, X pakkathula
    r"([^,;\n\u0964]+?)\s+(?:k[ei]\s+(?:opposite|opp|near|nearby|behind|beside)\b(?:\s+(?:me|mein))?"
    r"|(?:opposite|opp|near|behind|side)\s*(?:la|le|il)\s*(?=$|[,.;\n\u0964])"
    r"|(?:kku\s+|ku\s+)?(?:pakk?ath?(?:ula|ila|il|la)|edh?iri?la|eth?iri?la|pinnadi|pinnala|munnadi|aruge|arugil)\b)",
    re.IGNORECASE,
)
_HOUSE = re.compile(
    r"\b(?:h\s?no|hse|flat|house|plot|door|room|shop|h\.?\s?no|d\.?\s?no|quarter|qtr|villa|makaan|makan|block|floor|#)\b"
    r"|मकान|फ्लैट|फ़्लैट|प्लॉट|घर\s*(?:नंबर|नं)|வீட்டு?\s*எண்|பிளாட்|கதவு\s*எண்|^\W*[a-z]?-?\d+[a-z]?(?:[/-]\w+)?\s*,",
    re.IGNORECASE,
)
_STREET = re.compile(
    r"\b(?:road|rd|street|st|nagar|colony|sector|lane|gali|galli|cross|main|apartments?|apts?|society|extension|extn"
    r"|enclave|vihar|layout|salai|theru|stage|phase|marg|chowk|bagh|puram|pur|tower|residency|heights|park|mohalla)\b"
    r"|पथ|मार्केट|विहार|नगर|गली|रोड|कॉलोनी|सेक्टर|मोहल्ला|अपार्टमेंट|தெரு|ரோடு|நகர்|சாலை|காலனி|அபார்ட்மெண்ட்",
    re.IGNORECASE,
)
# Things people write before the address itself.
_LEAD_IN = re.compile(
    r"^(?:(?:my\s+|our\s+)?(?:new\s+)?(?:place|house|home)\s+(?:is|=)\s+(?:at\s+)?|.*?\b(?:is|hai|ye|yeh|this)\s*[:-]\s*|.*?(?:address|addr|adress|pata|पता|முகவரி)\s*"
    r"(?:(?:is|hai|ye|yeh|है|ये|यह|इदु|இது)\s*)*[:-]\s*"
    r"|(?:it\s+is|it's|its|this\s+is|(?:my\s+)?(?:(?:correct|new|full|right|actual|complete|sahi|naya|pura|poora|mera)\s+)*"
    r"(?:address|addr|adress|pata)\s+(?:(?:is|hai|ye|yeh|likho|likh\s+lo|note\s+kar\w*)\s+)*"
    r"|(?:मेरा\s+|सही\s+|नया\s+|पूरा\s+)*पता\s+(?:(?:है|यह|ये)\s+)*|(?:சரியான\s+|புதிய\s+|என்\s+|முழு\s+)*முகவரி\s+"
    r"|(?:yes|no|ok|okay|sorry|haan|haa|ji|hi|hello|please|pls|actually|new|correct|sahi|deliver\s+(?:it\s+)?to|send\s+(?:it\s+)?to|change\s+(?:it\s+)?to|update\s+(?:it\s+)?to)\b[\s,:-]*))",
    re.IGNORECASE,
)
_CLOCK = re.compile(
    r"\d{1,2}(?:[:.]\d{2})?\s*(?:am\b|pm\b|a\.m|p\.m|o'?clock|baje|bje|बजे|மணி\S*)", re.IGNORECASE
)
# "Aap likh lo: 78/2, ..." or "note this - 78/2, ...": everything before the mark is chatter.
_BEFORE_MARK = re.compile(r"^[^\d,]*(?::|\s[-\u2013]\s)\s*(?=.*\d)")
_TRAILER = re.compile(
    r"(?:[\s,.]+|^)(?:hai|h|he|please|pls|plz|thanks?|thank\s+you|ok|है|ஆகும்|dhanyavaad|bhej\s*do|bhej\s*dena|pe\s+bhejo"
    r"|par\s+bhejo|and|aur|ji|bhai|bhaiya|sir|madam)[\s,.]*$",
    re.IGNORECASE,
)
_COMPLAINT = words(
    "address", "adress", "addres", "addr", "pata", "pin ?code", "house (?:no|number)", "land ?mark",
    "ghar ka number", "पता", "पिनकोड", "पिन कोड", "मकान नंबर", "घर का नंबर", "முகவரி", "அட்ரஸ்", "பின்கோடு", "வீட்டு எண்",
    r"(?:i|we|have|hv) (?:have |hv )?(?:moved|shifted)", r"moved (?:house|home|out)", r"(?:new|naya|naye) (?:house|home|ghar|flat)", r"ghar (?:shift|badal)\w*",
    r"(?:मकान|घर) (?:बदल|शिफ्ट)\S*", r"नया (?:मकान|घर)", r"வீடு மாறி", r"வீடு மாத்தி", r"புது வீடு",
)  # fmt: skip
_SHORT_PIN_ONLY = re.compile(
    rf"\W*(?:{_PIN_WORD}\W*(?:(?:is|hai|है)\W*)?)?\d{{1,3}}\W*", re.IGNORECASE
)
_NUMBER = re.compile(r"(?<!\w)[a-z]?-?\d{1,4}[a-z]?(?:[/-]\d{1,4}[a-z]?)*(?!\w)", re.IGNORECASE)
_FIX_WORDS = words(
    r"no+", r"not", r"nope", r"nahi+n?", r"nhi", r"nai", r"sorry", r"its?", r"it's", r"is", r"should", r"be", r"hai", r"h", r"the", r"my", r"actually", r"wrong", r"galat", r"sahi", r"correct", r"change", r"to", r"ab", r"balki", r"but",
    r"number", r"num", r"plot", r"flat", r"house", r"door", r"room", r"shop", r"makaa?n", r"ghar", r"bhai\w*", r"please", r"pls", r"illa\w*",
    r"नहीं", r"ना", r"नंबर", r"है", r"गलत", r"सही", r"मकान", r"फ्लैट", r"प्लॉट", r"घर", r"बल्कि", r"सॉरी",
    r"இல்ல", r"தப்பு", r"தவறு", r"சரி", r"பிளாட்", r"எண்", r"கதவு", r"வீடு", r"வீட்டு", r"நம்பர்", r"சாரி",
)  # fmt: skip


@dataclass
class AddressParts:
    line1: str | None = None
    landmark: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None
    numbers: tuple[str, ...] = ()  # every short number in the message, for corrections
    number_fix: bool = False  # nothing but "16, not 61"
    landmark_guess: str | None = None  # "SBI ATM" sent when we only asked for a landmark
    talks_about_address: bool = False

    @property
    def found_any(self) -> bool:
        return bool(self.line1 or self.landmark or self.pincode or self.bad_pincode)

    @property
    def is_strong(self) -> bool:
        """Clearly an address, not a chance word like "near" in another sentence."""
        pin = self.pincode or self.bad_pincode
        return bool((self.line1 and (pin or self.landmark)) or (pin and self.landmark)) or (
            self.talks_about_address and self.found_any
        )


def correct_number(line: str, numbers: tuple[str, ...]) -> str | None:
    """ "Plot no is 16, not 61": swap the number we have for the other one they mention."""
    old = [n for n in numbers if re.search(rf"(?<![\w/]){re.escape(n)}(?![\w/-])", line)]
    new = [n for n in numbers if n not in old]
    if len(set(old)) != 1 or len(set(new)) != 1:
        return None
    return re.sub(rf"(?<![\w/]){re.escape(old[0])}(?![\w/-])", new[0], line, count=1)


def looks_like_line(line: str) -> bool:
    """Has a house or street word. "main" alone does not count: in Hinglish it means "I"."""
    line = re.sub(r"\bmain\b", " ", line, flags=re.IGNORECASE)
    return bool(_HOUSE.search(line) or _STREET.search(line))


def _is_number_fix(text: str) -> bool:
    rest = _FIX_WORDS.sub(" ", _NUMBER.sub(" ", norm(text)))
    return len(set(_NUMBER.findall(text))) == 2 and not re.search(r"[^\W\d_]", rest)


def _tidy(piece: str) -> str:
    piece = re.sub(r"\s+", " ", piece).strip(_EDGE)
    while (shorter := _TRAILER.sub("", piece).strip(_EDGE)) != piece:
        piece = shorter
    return re.sub(r"\s*,(?:\s*,)*\s*", ", ", piece).strip(_EDGE)


def _ascii_digits(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return "".join(str(int(c)) if c.isdecimal() else c for c in text)


def _cut(text: str, m: re.Match, group: int = 0) -> str:
    return text[: m.start(group)] + " , " + text[m.end(group) :]


def _take_pincode(text: str, expecting: bool) -> tuple[str, str | None, str | None]:
    matches = list(_PIN_LABELLED.finditer(text))
    if matches:
        m = matches[-1]
        digits = re.sub(r"\D", "", m[1])
    else:
        six = list(_PIN_SIX.finditer(text))
        other = list(_PIN_OTHER.finditer(text))
        # "not 40002, it is 400021": a full six digits beats a shorter number.
        m = six[-1] if six else (other[-1] if other else None)
        # "123" is a short pincode, but "flat 6, Hill Road" is a house number.
        if m is None and expecting and _SHORT_PIN_ONLY.fullmatch(text):
            m = re.search(r"\d+", text)
        if m is None:
            return text, None, None
        digits = re.sub(r"\D", "", m[0])
    if len(digits) >= 10:  # a phone number
        return text, None, None
    head, tail = text[: m.start()], text[m.end() :]
    if re.search(r"\d", head) and _is_chatter(tail, _take_landmark(head)[1] is not None):
        tail = ""
    rest = head + " , " + tail
    # Drop any earlier number of the same kind ("40002 nahi 400021").
    rest = _PIN_OTHER.sub(" , ", rest) if len(digits) == 6 else rest
    ok = len(digits) == 6 and digits[0] != "0"
    return rest, digits if ok else None, None if ok else digits


def _is_chatter(tail: str, have_landmark: bool) -> bool:
    """A new sentence after the pincode ("Ring the lower bell") is not part of the address."""
    if not re.match(r"\s*[.!\n\u0964]", tail) or re.search(r"\d", tail):
        return False
    return have_landmark or _take_landmark(tail)[1] is None


def _take_landmark(text: str) -> tuple[str, str | None]:
    if m := _LANDMARK_LABEL.search(text):
        value = re.sub(
            r"^(?:near|opp(?:osite)?\.?|behind)\s+",
            "",
            m[1].strip(),
            flags=re.IGNORECASE,
        )
        if after := _LANDMARK_AFTER.match(value + " "):
            value = after[1]
        return _cut(text, m), _tidy(value) or None
    if m := _LANDMARK_AFTER_MIXED.search(text):
        value = _LEAD_IN.sub("", re.split(r"[.:]\s", m[1])[-1].strip())
        start = m.start(1) + m[1].rfind(value) if value else m.start(1)
        return text[:start] + " , " + text[m.end() :], _tidy(value) or None
    if m := _LANDMARK_BEFORE.search(text):
        return _cut(text, m), _tidy(re.split(r"\.\s", m[1])[0]) or None
    if m := _LANDMARK_AFTER.search(text):
        value = re.split(r"[.:]\s|\b(?:hai|है)\s", m[1])[-1]
        value = _LEAD_IN.sub("", value.strip())
        # No commas at all: "302 Shanti Apartments SBI ATM ke paas". We can't split that safely.
        start = m.start(1) + m[1].rfind(value) if value else m.start(1)
        return text[:start] + " , " + text[m.end() :], _tidy(value) or None
    return text, None


def _take_line(text: str) -> str | None:
    """What is left once pincode and landmark are out, minus the chatter before it."""
    sentences = re.split(
        r"(?<=[^\W\d][^\W\d])[.\u0964!?\n]+\s*|(?<=[\u0900-\u0dff])[.\u0964!?\n]+\s*",
        text,
    )
    kept = []
    for sentence in sentences:
        sentence = _BEFORE_MARK.sub("", sentence)
        while (shorter := _LEAD_IN.sub("", sentence.strip(_EDGE), count=1)) != sentence:
            sentence = shorter
        sentence = sentence.strip(_EDGE)
        if re.search(r"\d", sentence) or (kept and _STREET.search(sentence)):
            kept.append(sentence)
    line = _tidy(", ".join(kept))
    return line if re.search(r"\d", line) and re.search(r"[^\W\d_]", line) else None


def _starts_with_number(line: str, expecting: frozenset[str]) -> bool:
    return "line1" in expecting and bool(re.match(r"\W*[a-z]?-?\d", line, re.IGNORECASE))


def parse(text: str, expecting: frozenset[str] = frozenset()) -> AddressParts:
    """`expecting` lists what we just asked for: line1, landmark, pincode."""
    text = _ascii_digits(text)
    out = AddressParts(talks_about_address=bool(_COMPLAINT.search(norm(text))))
    out.numbers = tuple(_NUMBER.findall(text))
    out.number_fix = _is_number_fix(text)
    text = _CLOCK.sub(" ", text)
    rest, out.pincode, out.bad_pincode = _take_pincode(text, "pincode" in expecting)
    rest, out.landmark = _take_landmark(rest)
    line = _take_line(rest)
    has_rest = bool((out.pincode or out.bad_pincode) and out.landmark)
    if line and (
        has_rest
        or _HOUSE.search(line)
        or _STREET.search(line)
        or _starts_with_number(line, expecting)
    ):
        out.line1 = line
    if not out.landmark and not out.line1 and "landmark" in expecting and "line1" not in expecting:
        # We asked for a landmark and got "SBI ATM" or "Hanuman mandir hai".
        value = _tidy(_LEAD_IN.sub("", rest.strip(_EDGE)))
        if value and len(value.split()) <= 6 and re.search(r"[^\W\d_]{2}", value):
            out.landmark_guess = value
    return out
