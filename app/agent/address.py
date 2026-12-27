"""Reads an address out of a message. Done in code: addresses never reach the AI."""

import re
import unicodedata
from dataclasses import dataclass

from app.agent.words import norm, words

_EDGE = " \t\n,.;:-\u0964|()\"'"

_PIN_WORD = (
    r"(?:pin\s*-?\s*code?|pincode?|pin|zip(?:\s*code)?|पिन\s*कोड|पिनकोड|पिन|பின்\s*கோடு|பின்கோடு|பின்)"
)
# "Six double zero zero one four", "6 0 0 0 1 4": a number said one digit at a time.
_DIGIT_WORDS = {
    word: digit
    for digit, row in enumerate(
        (
            "zero oh shunya sunya jero शून्य ज़ीरो जीरो பூஜ்யம் பூஜ்ஜியம் ஜீரோ poojyam poojiyam",
            "one ek एक वन ஒன்று ஒண்ணு ஒன்னு onnu ondru",
            "two do दो टू இரண்டு ரெண்டு rendu irandu",
            "three teen tin तीन थ्री மூன்று மூணு moonu moondru munu",
            "four char chaar चार फोर நான்கு நாலு naalu nalu naangu",
            "five paanch panch पांच पाँच फाइव ஐந்து அஞ்சு anju aindhu",
            "six chhe che chhah chah छह छः छे सिक्स ஆறு aaru aru",
            "seven saat sat सात सेवन ஏழு ezhu elu yezhu",
            "eight aath ath आठ एट எட்டு ettu",
            "nine nau no nou नौ नाइन ஒன்பது ஒம்பது ombadhu onbadhu ombathu",
        )
    )
    for word in unicodedata.normalize("NFC", row).split()
}
_TIMES = {"double": 2, "triple": 3, "डबल": 2, "ट्रिपल": 3, "டபுள்": 2, "ட்ரிபிள்": 3}
_ONE_DIGIT = (
    rf"(?:{'|'.join(sorted(map(re.escape, [*_DIGIT_WORDS, *_TIMES]), key=len, reverse=True))}|\d)"
)
_SPOKEN = re.compile(
    rf"(?<![\w\u0900-\u0dff/]){_ONE_DIGIT}(?:[\s,.-]+{_ONE_DIGIT}){{3,}}(?![\w\u0900-\u0dff/])",
    re.IGNORECASE,
)


def _spoken_digits(m: re.Match) -> str:
    out, times = "", 1
    for word in re.split(r"[\s,.-]+", m[0].lower()):
        if word in _TIMES:
            times = _TIMES[word]
            continue
        out, times = out + str(_DIGIT_WORDS.get(word, word)) * times, 1
    return out if 5 <= len(out) <= 11 else m[0]


_PIN_LABELLED = re.compile(
    _PIN_WORD
    + r"[\s:#.=-]*(?:no\.?|number|is|hai|to|है|ஆகும்)?[\s:#.=-]*(\d(?:[\s-]?\d){2,8})(?!\d)",
    re.IGNORECASE,
)
_PIN_AFTER = re.compile(  # "110031 pincode hai"
    rf"^[\s,-]*(?:(?:is|mera|my|the|hi|ye|yeh)\s+)*{_PIN_WORD}(?!\w)(?:\s+(?:hai|h|is|है|ஆகும்)(?!\w))?",
    re.IGNORECASE,
)
_PIN_SIX = re.compile(r"(?<![\d/-])(\d{3}[\s-]?\d{3})(?![\d/-])")
_PIN_OTHER = re.compile(r"(?<![\d/-])(\d{4,5}|\d{7,8})(?![\d/-])")

# "right behind", "ke theek saamne": the small word belongs to the landmark, not the address.
_JUST = r"(?:(?:just|right|exactly|directly|diagonally|bang|very)\s+)*"
_THEEK = r"(?:(?:bilkul|bilkool|theek|thik|ekdum|ekdam|just|right|exact|ठीक|बिल्कुल|बिलकुल|एकदम)\s+)*"
_LABEL = r"(?:\bland?\s*ma?rk\b|\bnishani\b|लैंडमार्क|निशानी|லேண்ட்மார்க்|அடையாளம்)"
_IT_IS = (
    r"(?:(?:(?:it|that)\s+(?:is|should\s+be)|it'?s|its|should\s+be|has\s+to\s+be|needs\s+to\s+be"
    r"|is|hai|to|actually|sorry|है)(?!\w)[\s:,=-]*)*"
)
_LANDMARK_LABEL = re.compile(
    _LABEL + r"[\s:=-]*" + _IT_IS + r"([^,.;\n\u0964]+)",
    re.IGNORECASE,
)
_WRONG = r"(?:wrong|incorrect|not\s+(?:right|correct)|galat|गलत|ग़लत|thapp?u|thavaru|தப்பு|தவறு)"
_CHANGE = (
    r"(?:(?:badal|change|update|badlo|बदल|बदलो|चेंज)(?:\s+(?:do|dijiye|dena|karo|kar\s+do|kardo|kijiye|दो|दीजिए|देना|करो|कर\s+दो|कीजिए))?"
    r"|மாத்துங்க|மாத்தணும்|மாற்றுங்கள்|maath?unga|maathanum)"
)
# "Landmark is wrong, it's X" and "landmark is not Y, it's X" both leave "landmark X".
_LANDMARK_WRONG = re.compile(
    rf"(?:(?:please|pls)\s+)?(?:(?:change|update)\s+(?:the\s+)?(?=land))?({_LABEL})(?:\s+to(?=\s))?[\s:=-]*(?:(?:is|was|hai|है|ko|को)\s+)?(?:(?:{_WRONG}|{_CHANGE})(?!\w)(?:\s*(?:hai|h|है)(?!\w))?"
    r"|not\s+[^,.;\n]+(?=[,.;]))[\s,.;:\u0964-]*",
    re.IGNORECASE,
)
_PIN_WRONG = re.compile(rf"{_PIN_WORD}[\s:]*(?:(?:is|hai|है)\s+)?{_WRONG}(?!\w)", re.IGNORECASE)
_LANDMARK_THERE_IS = re.compile(  # "पास में X है", "paas me X hai", "பக்கத்துல X இருக்கு"
    r"(?:^|(?<=[\s,.;\u0964]))(?:(?:(?:पास|बगल|सामने|पीछे)(?:\s+(?:में|ही))?\s+([^,.;\n\u0964]+?)\s+(?:है|हैं))"
    r"|(?:(?:paas|bagal|saamne|samne|peeche)(?:\s+(?:me|mein|hi))?\s+([^,.;\n\u0964]+?)\s+(?:hai|h))"
    r"|(?:(?:பக்கத்துல|பக்கத்தில்|எதிர்ல|எதிரில்|பின்னாடி|கிட்ட)\s+([^,.;\n]+?)\s+(?:இருக்கு|இருக்கிறது|உள்ளது)))\s*(?=$|[,.;\n\u0964])",
    re.IGNORECASE,
)
_LANDMARK_THEN_IT = re.compile(  # "come till the Shell pump, behind it there is our lane"
    r"(?:come|reach|go|till|until|up\s+to)\s+(?:(?:till|until|to|up\s+to|the|a)\s+)*([^,.;\n]+?)\s*[,.;]?\s*(?:and\s+)?(?:just\s+|right\s+)?(?:behind|near|beside|opposite|next\s+to)\s+(?:it|that)\b[^,.;\n]*",
    re.IGNORECASE,
)
_LANDMARK_NEXT_DOOR = re.compile(  # there's an X next door
    r"(?:^|(?<=[,.;\n]))\s*(?:there(?:'?s|\s+is)\s+)(?:an?\s+|the\s+)?([^,.;\n]+?)\s+(?:is\s+)?"
    + _JUST
    + r"(?:next\s+door|near\s*by|close\s+by|opposite|in\s+front|behind|beside(?:\s+it)?|next\s+to\s+it)"
    r"\s*(?=$|[,.;\n])",
    re.IGNORECASE,
)
_LANDMARK_BEFORE = re.compile(  # near X
    r"(?:^|(?<=[\s,.;]))"
    + _JUST
    + r"(?:near(?:\s*by)?(?:\s+to)?|nr\.?|opposite(?:\s+to)?|opp\.?(?:\s+to)?|behind|beside|besides"
    r"|next\s+to|adjacent\s+to|in\s+front\s+of|close\s+to|across\s+from|above|below|outside"
    r"|next\s+door\s+to|(?:just|right)\s+(?:after|before|past)"
    r"|\d+\s*(?:min(?:ute)?s?|m|mt?rs?|met(?:er|re)s?|steps?)\s+(?:walk\s+)?(?:away\s+)?from)\s+(?:the\s+)?([^,;\n\u0964]+)",
    re.IGNORECASE,
)
_LANDMARK_AFTER = re.compile(  # X ke paas
    r"([^,;\n\u0964]+?)\s*(?:\bk[ei]\s+"
    + _THEEK
    + r"(?:paas|pas|saamne|samne|peeche|piche|bagal|baju|na[zj]d[ie]+k|k[ai]ree?b"
    r"|aa?ge|upar|oopar|neeche|niche|andar|bahar|side)(?:\s+(?:me|mein))?(?:\s+wal[aie](?:\s+(?:ghar|makaa?n|building|flat|gali|galli|road|lane))?)?\b"
    r"|के\s+"
    + _THEEK
    + r"(?:पास|सामने|पीछे|बगल|बाजू|नज़दीक|नजदीक|निकट|करीब|क़रीब|आगे|ऊपर|नीचे|अंदर|अन्दर|बाहर)(?:\s+में)?"
    r"|(?:க்கு\s*)?(?:அருகில்|அருகே|அருகுல|எதிரில்|எதிரே|எதிர்ல|எதிர்க்க|பக்கத்தில்|பக்கத்துல|பின்னால்|பின்னாடி|பின்புறம்|முன்னாடி"
    r"|பக்கம்|கிட்ட|கிட்டே|அருகாமையில்|மேலே|கீழே)(?:\s*(?:இருக்கு|உள்ளது))?)",
    re.IGNORECASE,
)
_LANDMARK_AFTER_MIXED = re.compile(  # X ke opposite, X opposite la, X pakkathula
    r"([^,;\n\u0964]+?)\s+(?:k[ei]\s+(?:opposite|opp|near|nearby|behind|beside)\b(?:\s+(?:me|mein))?"
    r"|(?:opposite|opp|near|behind|side)\s*(?:la|le|il)\s*(?=$|[,.;\n\u0964])"
    r"|(?:kku\s+|ku\s+)?(?:pakk?ath?(?:ula|ila|il|la)|edh?iri?la|eth?iri?la|pakk?am|kitt[ae]|pinnadi|pinnala|munnadi|aruge|arugil)\b)",
    re.IGNORECASE,
)
_HOUSE = re.compile(
    r"\b(?:h\s?no|hse|flat|house|plot|door|room|shop|h\.?\s?no|d\.?\s?no|quarter|qtr|villa|makaan|makan|block|floor|#)\b"
    r"|मकान|फ्लैट|फ़्लैट|प्लॉट|घर\s*(?:नंबर|नं)|(?:வீட்டு?\s*)?எண்|பிளாட்|கதவு\s*எண்|^\W*[a-z]?-?\d+[a-z]?(?:[/-]\w+)?\s*,",
    re.IGNORECASE,
)
_STREET = re.compile(
    r"\b(?:road|rd|street|st|nagar|colony|sector|lane|gali|galli|cross|main|apartments?|apts?|society|extension|extn"
    r"|enclave|vihar|layout|salai|theru|stage|phase|marg|chowk|bagh|puram|pur|tower|residency|heights|park|mohalla"
    r"|building|bldg|bazaa?r|lines|niwas|bhava?n|complex|veedhi|veethi)\b"
    r"|पथ|मार्केट|विहार|नगर|गली|रोड|कॉलोनी|सेक्टर|मोहल्ला|अपार्टमेंट|தெரு|வீதி|ரோடு|நகர்|சாலை|காலனி|அபார்ட்மெண்ட்",
    re.IGNORECASE,
)
# Things people write before the address itself.
_LEAD_IN = re.compile(
    r"^(?:(?:my\s+|our\s+)?(?:new\s+)?(?:place|house|home)\s+(?:is|=)\s+(?:at\s+)?|.*?\b(?:is|hai|ye|yeh|this)\s*[:-]\s*|.*?(?:address|addr|adress|pata|पता|முகவரி)\s*"
    r"(?:(?:is|hai|ye|yeh|है|ये|यह|इदु|இது)\s*)*[:-]\s*"
    r"|(?:it\s+is|it's|its|this\s+is|(?:my\s+)?(?:(?:correct|new|full|right|actual|complete|sahi|naya|pura|poora|mera)\s+)*"
    r"(?:address|addr|adress|pata)\s+(?:(?:is|hai|ye|yeh|likho|likh\s+lo|note\s+kar\w*)\s+)*"
    r"|(?:मेरा\s+|सही\s+|नया\s+|पूरा\s+)*पता\s+(?:(?:है|यह|ये)\s+)*|(?:சரியான\s+|புதிய\s+|என்\s+|முழு\s+)*முகவரி\s+"
    r"|(?:yes|no(?!\.?\s*\d)|ok|okay|sorry|haan|haa|ji|hi|hello|please|pls|actually|new|correct|sahi|deliver\s+(?:it\s+)?to|send\s+(?:it\s+)?to|change\s+(?:it\s+)?to|update\s+(?:it\s+)?to)\b[\s,:-]*))",
    re.IGNORECASE,
)
_CLOCK = re.compile(
    r"\d{1,2}(?:[:.]\d{2})?\s*(?:am\b|pm\b|a\.m|p\.m|o'?clock|baje|bje|बजे|மணி\S*)", re.IGNORECASE
)
_NUMBER_WORD = (
    r"(?:(?:flat|house|plot|door|room|shop|villa|quarter|block|ghar|makaa?n|h)\.?\s*(?:no\.?|number|num|nambar)?"
    r"|(?:फ्लैट|प्लॉट|मकान|घर)\s*(?:नंबर|नं)?|(?:கதவு|வீட்டு?|பிளாட்)\s*(?:எண்|நம்பர்)?)"
)
# "I live at flat 7", "mera address likho makan 12": small talk, then the house number.
_SMALL_TALK = re.compile(
    r"^(?:(?:i|we|am|are|live|lives|stay|staying|living|at|in|on|the|my|our|mera|meri|mere|hamara|address|addr|pata|house(?=\s+(?:is|at)\b)|home"
    r"|place|one|new|old|correct|right|full|proper|naya|sahi|poora|pura|is|it|its|it's|this|that|should|be|to|deliver|send|bring"
    r"|come|please|pls|kindly|note|write|likho|likh|lo|kar|karo|karlo|down|hai|ye|yeh|yahan|main|rehta|rehti|hu|hun|hoon)\b[\s,:-]*)+"
    rf"(?={_NUMBER_WORD}[\s:#.-]*(?:is\s+|hai\s+)?[a-z]?-?\d|[a-z]?-?\d|#)",
    re.IGNORECASE,
)
# "That's the old address, now we stay at House 2-B, ... me rehte hai": only the new place counts.
_NOW_AT = re.compile(
    rf"^[^\d]*\b(?:hum|ham|we|ab|now|it\s+should\s+be)\s+(?:(?:live|stay|are|at|in|on)\s+)*(?={_NUMBER_WORD}[\s:#.-]*[a-z]?-?\d)",
    re.IGNORECASE,
)
_NOW_AT_HI = re.compile(  # "अब हम रहते हैं घर नं 45"
    rf"^[^\d]*?(?<!\S)(?:अब|हम|मैं)\s+(?:(?:हम|मैं|यहां|यहाँ|रहत[ेीा]|हैं|हूं|हूँ)\s+)*(?={_NUMBER_WORD}[\s:#.-]*\d)"
)
_NOTE_IT = re.compile(
    r"^(?:(?:लिख\s+(?:लो|लीजिए|लें)|लिखिए|लिखो|नोट\s+(?:करो|कर\s+लो|कीजिए)|likh\s+(?:lo|lijiye)|likho|likhiye|note\s+kar\s*(?:o|lo))(?!\S)[\s,:-]*)+",
    re.IGNORECASE,
)
_LIVES_THERE = re.compile(
    r"\s+(?:me|mein|pe|par)\s+(?:reh?t[aei]|shift\s+ho\s+gay[aei])(?:\s+(?:hai|hain|hu|hoon|hun))?\W*$",
    re.IGNORECASE,
)
_NUMBER_IS = re.compile(rf"^({_NUMBER_WORD})\s+(?:is|hai|है)\s+(?=[a-z]?-?\d)", re.IGNORECASE)
_IS_AFTER = re.compile(r"(?<=\d)\s+(?:hai|है)(?=\s*,)", re.IGNORECASE)
_PHONE = re.compile(  # with the words around it: "my number is 98...", "call me on 98..."
    r"(?:(?<!\w)(?:and|aur|or|my|mera|meri|mobile|mob|phone|ph|contact|cell|whatsapp|number|no|num|is|hai|call|ring|me|us|on|at|par|pe"
    r"|और|मेरा|फोन|फ़ोन|मोबाइल|नंबर|है|போன்|மொபைல்|நம்பர்|எண்)(?![\w\u0900-\u0dff])[\s.:,-]*)*"
    r"(?<![\d/])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)",
    re.IGNORECASE,
)
# "Aap likh lo: 78/2, ..." or "note this - 78/2, ...": everything before the mark is chatter.
_BEFORE_MARK = re.compile(r"^(?:[^\d]*:|[^\d,]*\s[-\u2013\u2014]\s)\s*(?=.*\d)")
_TRAILER = re.compile(
    r"(?:[\s,.]+|^)(?:hai|h|he|please|pls|plz|thanks?|thank\s+you|ok|है|ஆகும்|dhanyavaad|bhej\s*do|bhej\s*dena|pe\s+bhejo"
    r"|par\s+bhejo|(?:k?ku\s+)?(?:anupp?[iu]\w*|deliver\s+pann?u\w*)|க்கு\s+அனுப்பு[\u0b80-\u0bff]*|and|aur|ji|bhai|bhaiya|sir|madam)[\s,.]*$",
    re.IGNORECASE,
)
_COMPLAINT = words(
    r"kisi se (?:bhi )?pu?o?ch+h? ?(?:lo|lena|lijiye)", "address", "adress", "addres", "addr", "pata", "pin ?code", "house (?:no|number)", "land ?mark", "nishani", "लैंडमार्क", "निशानी", "லேண்ட்மார்க்", "அடையாளம்",
    "ghar ka number", "पता", "पिनकोड", "पिन कोड", "मकान नंबर", "घर का नंबर", "முகவரி", "அட்ரஸ்", "பின்கோடு", "வீட்டு எண்",
    r"(?:i|we|have|hv) (?:have |hv )?(?:moved|shifted)", r"moved (?:house|home|out)", r"(?:new|naya|naye) (?:house|home|ghar|flat)", r"ghar (?:shift|badal)\w*",
    r"(?:मकान|घर) (?:बदल|शिफ्ट)\S*", r"नया (?:मकान|घर)", r"வீடு மாறி", r"வீடு மாத்தி", r"புது வீடு",
)  # fmt: skip
_SHORT_PIN_ONLY = re.compile(
    rf"\W*(?:{_PIN_WORD}\W*(?:(?:is|hai|है)\W*)?)?\d{{1,3}}\W*", re.IGNORECASE
)
_NUMBER = re.compile(r"(?<!\w)[a-z]?-?\d{1,4}[a-z]?(?:[/-]\d{1,4}[a-z]?)*(?!\w)", re.IGNORECASE)
_FIX_WORDS = words(
    r"yes", r"ye[ap]h?", r"ok(?:ay)?", r"haa?n?", r"ji", r"aama+", r"seri", r"sari", r"हां", r"हाँ", r"जी", r"ஆம்", r"ஆமா", r"ஆமாம்",
    r"no+", r"not", r"nope", r"nahi+n?", r"nhi", r"nai", r"sorry", r"rest", r"same", r"everything", r"else", r"only", r"just", r"baa?ki", r"it's", r"its?", r"is", r"should", r"be", r"hai", r"h", r"the", r"my", r"actually", r"wrong", r"galat", r"sahi", r"correct", r"change", r"to", r"ab", r"balki", r"but",
    r"number", r"num", r"plot", r"flat", r"house", r"door", r"room", r"shop", r"makaa?n", r"ghar", r"bhai\w*", r"please", r"pls", r"illa\w*",
    r"नहीं", r"ना", r"नंबर", r"है", r"गलत", r"सही", r"मकान", r"फ्लैट", r"प्लॉट", r"घर", r"बल्कि", r"सॉरी",
    r"இல்ல", r"தப்பு", r"தவறு", r"சரி", r"பிளாட்", r"எண்", r"கதவு", r"வீடு", r"வீட்டு", r"நம்பர்", r"சாரி",
)  # fmt: skip


# A person's name in front of the house number: with a title, or with a common surname.
# "Rose Villa", "Lakshmi Nilayam" or anything else we don't know stays: it may be the building.
_SURNAME = (
    r"(?:kumar|kumari|sharma|verma|varma|singh|gupta|menon|nair|pillai|iyer|iyengar|reddy|rao|naidu|patel|shah|mehta|joshi|desai|jain|agarwal|aggarwal|agrawal"
    r"|mishra|pandey|tiwari|yadav|chauhan|khan|ansari|sheikh|shaikh|das|bose|ghosh|banerjee|mukherjee|chatterjee|chopra|kapoor|malhotra|bhatia|sethi|arora|khanna"
    r"|kulkarni|deshmukh|patil|pawar|jadhav|shinde|hegde|shetty|bhat|gowda|murugan|subramanian|krishnan|rajan|selvam|raman|natarajan|venkatesan|begum|devi|fernandes|dsouza|thomas|joseph"
    r"|कुमार|कुमारी|शर्मा|वर्मा|सिंह|गुप्ता|मिश्रा|यादव|पटेल|जैन|खान|देवी|पांडे|तिवारी|குமார்|முருகன்|சுப்ரமணியன்|கிருஷ்ணன்|ராஜன்|செல்வம்|நாயர்|மேனன்|ஐயர்|தேவி)"
)
_NAME_FIRST = re.compile(
    rf"^\W*(?:[^,:\d]*:\s*|(?:please |pls |kindly )?(?:deliver|send)(?: it)? to\s+|(?:my name is|name|naam|mera naam|मेरा नाम|नाम|பெயர்|en peyar|peyar)\s*[:-]?\s*)?(?P<name>(?:(?:mr|mrs|ms|miss|dr|shri|smt|sri|श्री|श्रीमती|திரு|திருமதி)\.?\s+[^\W\d]+(?:\s+[^\W\d,]+){{0,2}}|(?:[^\W\d]{{2,}}\.?\s+){{1,2}}{_SURNAME}))\s*[,\n-]\s*"
    rf"(?={_NUMBER_WORD}[\s:#.-]*[a-z]?-?\d|[a-z]?-?\d|#)",
    re.IGNORECASE,
)


@dataclass
class AddressParts:
    line1: str | None = None
    landmark: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None
    numbers: tuple[str, ...] = ()  # every short number in the message, for corrections
    number_fix: bool = False  # nothing but "16, not 61"
    only_number: str | None = None  # "the flat number is 12": one number, nothing else
    street: str | None = None  # "Gandhi Street" with no house number yet
    wrong: frozenset[str] = frozenset()  # parts they say are wrong
    landmark_guess: str | None = None  # "SBI ATM" sent when we only asked for a landmark
    talks_about_address: bool = False
    name: str | None = None  # "Asha Menon, House 27": not part of the address, but still masked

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


def replace_number(line: str, number: str) -> str | None:
    """ "The flat number is 12": put it where the flat number is, else at the first number."""
    m = re.search(rf"{_NUMBER_WORD}[\s:#.-]*({_NUMBER.pattern})", line, re.IGNORECASE)
    at = m.span(1) if m else (m.span() if (m := _NUMBER.search(line)) else None)
    return line[: at[0]] + number + line[at[1] :] if at else None


def join_street(line: str, street: str) -> str:
    """House number and street sent in separate messages."""
    if _STREET.search(line) or street.lower() in line.lower():
        return line
    return f"{line}, {street}"


def hide(text: str, parts: AddressParts) -> str:
    """Mask the address even where we tidied it, so it no longer matches the message exactly."""
    text = _SPOKEN.sub("[NUMBER]", _ascii_digits(text))  # a pincode or phone, said aloud
    for pin in (parts.pincode, parts.bad_pincode):
        if pin:  # the pincode may be written "400 021" or "400-021"
            text = re.sub(rf"(?<!\d){r'[\s-]?'.join(pin)}(?!\d)", "[PINCODE]", text)
    found = (
        (parts.name, "[NAME]"),
        (parts.line1, "[ADDRESS]"),
        (parts.street, "[ADDRESS]"),
        (parts.landmark or parts.landmark_guess, "[LANDMARK]"),
        (parts.only_number, "[ADDRESS]"),
        *((n, "[ADDRESS]") for n in parts.numbers if parts.number_fix),
    )
    # What the parser did not read still goes out masked: a piece with a street or area word.
    text = re.sub(r"[^,.;:\n]+", lambda m: "[ADDRESS]" if _STREET.search(m[0]) else m[0], text)
    for value, label in found:
        if not value or (value in text and len(value) > 4):
            text = text.replace(value, label) if value else text
            continue
        for word in sorted(set(re.split(r"[\s,]+", value)), key=len, reverse=True):
            if len(word) > 2 or re.search(r"\d", word):
                text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", label, text, flags=re.IGNORECASE)
        text = re.sub(rf"{re.escape(label)}(?:[\s,]+{re.escape(label)})+", label, text)
    return text


def looks_like_line(line: str) -> bool:
    """Has a house or street word. "main" alone does not count: in Hinglish it means "I"."""
    line = re.sub(r"\bmain\b", " ", line, flags=re.IGNORECASE)
    return bool(_HOUSE.search(line) or _STREET.search(line))


def _only_numbers(text: str) -> bool:
    """Nothing but house numbers and words like "no", "not", "flat number"."""
    rest = _FIX_WORDS.sub(" ", _NUMBER.sub(" ", norm(text)))
    return not re.search(r"[^\W\d_]", rest)


# A place people steer by, sent as the last part of the address without "near".
_PLACE = re.compile(
    r"(?:\b(?:temple|mandir|kovil|koil|masjid|mosque|church|gurudwara|atm|bank|school|college|hospital|clinic|pharmacy"
    r"|mall|supermarket|petrol\s+(?:pump|bunk)|(?:metro|police|bus|railway)\s+(?:station|stop|stand)|post\s+office|water\s+tank)"
    r"|मंदिर|मस्जिद|गुरुद्वारा|बैंक|एटीएम|स्कूल|अस्पताल|स्टेशन|डाकघर|கோவில்|கோயில்|பள்ளி|வங்கி|மருத்துவமனை)\W*$",
    re.IGNORECASE,
)
_ONES = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_SPELLED = re.compile(
    rf"\b((?:flat|house|plot|door|room|shop|villa)\s+(?:(?:no\.?|number)\s+)?)({'|'.join(_ONES)})\b",
    re.IGNORECASE,
)
_NO_DOT = re.compile(r"\b(no|h|d|nr|opp|apt|st|rd)\.(?=\s)", re.IGNORECASE)


def _split_unlabelled(line: str) -> tuple[str, str | None]:
    """ "Flat 5, Hill Road, Ganesh Temple": the last part is the landmark. It is read back."""
    head, comma, last = line.rpartition(",")
    if not comma or not re.search(r"\d", head) or re.search(r"\d", last):
        return line, None
    if not _PLACE.search(last) or len(last.split()) > 5:
        return line, None
    return _tidy(head), _tidy(last)


def _split_run_on(value: str) -> tuple[str, str]:
    """ "Flat 5 Gandhi Nagar SBI ATM (ke paas)": the landmark starts after the street word."""
    streets = list(_STREET.finditer(value))
    if not re.search(r"\d", value) or not streets:
        return "", value
    end = streets[-1].end()
    return (value[:end], value[end:]) if value[end:].strip(_EDGE) else ("", value)


def _tidy(piece: str) -> str:
    piece = re.sub(r"\s+", " ", piece).strip(_EDGE)
    piece = _IS_AFTER.sub("", piece)
    while (shorter := _TRAILER.sub("", piece).strip(_EDGE)) != piece:
        piece = shorter
    return re.sub(r"\s*,(?:\s*,)*\s*", ", ", piece).strip(_EDGE)


def _ascii_digits(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return "".join(str(int(c)) if c.isdecimal() else c for c in text)


def _cut(text: str, m: re.Match, group: int = 0) -> str:
    return text[: m.start(group)] + " , " + text[m.end(group) :]


def _is_flat_number(text: str, m: re.Match) -> bool:
    """ "1104, Prestige Heights" and "Flat 1104" are flats. A pincode comes last."""
    if len(m[0]) != 4:
        return False
    if re.search(rf"{_NUMBER_WORD}[\s:#.-]*$", text[: m.start()], re.IGNORECASE):
        return True
    after = re.match(r"\s*,?\s*([^\W\d_]\S*)", text[m.end() :])
    return bool(after) and not _FIX_WORDS.fullmatch(norm(after[1]).strip(_EDGE))


def _take_pincode(text: str, expecting: bool) -> tuple[str, str | None, str | None]:
    matches = list(_PIN_LABELLED.finditer(text))
    if matches:
        m = matches[-1]
        digits = re.sub(r"\D", "", m[1])
    else:
        six = list(_PIN_SIX.finditer(text))
        other = [m for m in _PIN_OTHER.finditer(text) if not _is_flat_number(text, m)]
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
    tail = _PIN_AFTER.sub("", tail)
    if re.search(r"\d", head) and _is_chatter(tail, _take_landmark(head)[1] is not None):
        tail = ""
    rest = head + " , " + tail
    # Drop any earlier number of the same kind ("40002 nahi 400021").
    if len(digits) == 6:
        rest = _PIN_OTHER.sub(lambda m: m[0] if _is_flat_number(rest, m) else " , ", rest)
    ok = len(digits) == 6 and digits[0] != "0"
    return rest, digits if ok else None, None if ok else digits


def _is_chatter(tail: str, have_landmark: bool) -> bool:
    """A new sentence after the pincode ("Ring the lower bell") is not part of the address."""
    if not re.match(r"\s*[.!\n\u0964]", tail) or re.search(r"\d", tail):
        return False
    return have_landmark or _take_landmark(tail)[1] is None


def _take_landmark(text: str) -> tuple[str, str | None]:
    text = _LANDMARK_WRONG.sub(r"\1: ", text)
    if m := _LANDMARK_LABEL.search(text):
        value = _NOTE_IT.sub("", m[1].strip())
        value = re.sub(
            r"^(?:near|opp(?:osite)?\.?|behind)\s+",
            "",
            value,
            flags=re.IGNORECASE,
        )
        if after := _LANDMARK_AFTER.match(value + " "):
            value = after[1]
        value = re.split(r"[\s(]+(?:and\s+)?not\s", value)[0]  # "Axis Bank not HDFC Bank"
        return _cut(text, m), _tidy(value) or None
    if m := _LANDMARK_THERE_IS.search(text):
        return _cut(text, m), _tidy(next(g for g in m.groups() if g)) or None
    if m := _LANDMARK_THEN_IT.search(text):
        return _cut(text, m), _tidy(m[1]) or None
    if m := _LANDMARK_AFTER_MIXED.search(text):
        value = _LEAD_IN.sub("", re.split(r"[.:]\s", m[1])[-1].strip())
        start = m.start(1) + m[1].rfind(value) if value else m.start(1)
        return text[:start] + " , " + text[m.end() :], _tidy(value) or None
    if m := _LANDMARK_NEXT_DOOR.search(text):
        return _cut(text, m), _tidy(m[1]) or None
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
        sentence = _NOTE_IT.sub("", _NOW_AT_HI.sub("", _NOW_AT.sub("", sentence)))
        sentence = _LIVES_THERE.sub("", sentence)
        sentence = _NUMBER_IS.sub(r"\1 ", _SMALL_TALK.sub("", sentence))
        sentence = sentence.strip(_EDGE)
        if re.search(r"\d", sentence) or (kept and _STREET.search(sentence)):
            kept.append(sentence)
    if any(looks_like_line(k) for k in kept):  # "he called me 3 times asking the same": a story
        kept = [k for k in kept if looks_like_line(k) or len(k.split()) <= 6]
    line = _tidy(", ".join(kept))
    return line if re.search(r"\d", line) and re.search(r"[^\W\d_]", line) else None


def _starts_with_number(line: str, expecting: frozenset[str]) -> bool:
    return "line1" in expecting and bool(re.match(r"\W*[a-z]?-?\d", line, re.IGNORECASE))


def _is_street(piece: str) -> bool:
    """ "Gandhi Street", but not "the street is flooded" or "main kal ghar par hu"."""
    return 2 <= len(piece.split()) <= 4 and bool(
        re.search(rf"(?:{_STREET.pattern})\W*$", piece, re.IGNORECASE)
    )


def parse(text: str, expecting: frozenset[str] = frozenset()) -> AddressParts:
    """`expecting` lists what we just asked for: line1, landmark, pincode."""
    text = _SPOKEN.sub(_spoken_digits, _ascii_digits(text))
    out = AddressParts(talks_about_address=bool(_COMPLAINT.search(norm(text))))
    text = _NO_DOT.sub(r"\1", _PHONE.sub(" ", text))
    out.numbers = tuple(_NUMBER.findall(text))  # after the phone is removed, so "+91" is ignored
    text = _SPELLED.sub(lambda m: f"{m[1]}{_ONES.index(m[2].lower()) + 1}", text)
    if _only_numbers(text):
        out.number_fix = len(set(out.numbers)) == 2
        if len(set(out.numbers)) == 1 and re.search(
            rf"{_NUMBER_WORD}|\bno\.? (?=\d)", text, re.IGNORECASE
        ):
            out.only_number = out.numbers[0]
    text = _CLOCK.sub(" ", text)
    if (m := _NAME_FIRST.match(text)) and not looks_like_line(m["name"]):
        out.name, text = m["name"].strip(), text[m.end() :]
    checks = (("landmark", _LANDMARK_WRONG), ("pincode", _PIN_WRONG))
    out.wrong = frozenset(name for name, pattern in checks if pattern.search(text))
    rest, out.pincode, out.bad_pincode = _take_pincode(text, "pincode" in expecting)
    rest, out.landmark = _take_landmark(rest)
    if out.landmark:
        run_on, out.landmark = _split_run_on(out.landmark)
        rest, out.landmark = f"{run_on} , {rest}" if run_on else rest, _tidy(out.landmark)
    line = _take_line(rest)
    if line and not out.landmark:
        line, out.landmark = _split_unlabelled(line)
    has_rest = bool((out.pincode or out.bad_pincode) and out.landmark)
    if line and (
        has_rest
        or _HOUSE.search(line)
        or _STREET.search(line)
        or _starts_with_number(line, expecting)
    ):
        out.line1 = line
    elif not line:
        out.street = next((p for p in map(_tidy, rest.split(",")) if _is_street(p)), None)
    if not out.landmark and not out.line1 and "landmark" in expecting and "line1" not in expecting:
        # We asked for a landmark and got "SBI ATM" or "Hanuman mandir hai".
        value = _tidy(_LEAD_IN.sub("", rest.strip(_EDGE)))
        if value and len(value.split()) <= 6 and re.search(r"[^\W\d_]{2}", value):
            out.landmark_guess = value
    return out
