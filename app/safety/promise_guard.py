"""Stops anyone, staff included, promising money or freebies to a customer.

Deliberately strict: it blocks the words themselves, even in "we can't give a refund".
Staff can use the approved "no discounts" reply instead.
"""

import re

_BLOCKED = re.compile(
    r"""
    refund | re-fund | money\s*back | cash\s*-?back | discount | compensat | reimburs | voucher
    | coupon | promo\s*code | gift\s*card | goodwill | waive | waiver | free\s*of\s*(?:cost|charge)
    | (?:free|muft|मुफ़्त|मुफ्त|फ्री|இலவச)\W*(?:\w+\W+)?(?:deliver|shipping|डिलीवरी|டெலிவரி)
    | deliver\w*\W+(?:\w+\W+){0,3}(?:free|muft)\b | no\s+delivery\s+charge
    | \d+\s*(?:%|percent|per\s*cent|प्रतिशत|சதவீத)\s*(?:off|less|kam|chhoot|छूट|தள்ளுபடி)
    | \b(?:rs\.?|inr|₹)\s*\d+\s*(?:off|less|back|kam|wapas)
    | \bchh?oot\b | \bpais[ae]\s+(?:wapas|vapas|return|lauta) | muaavza | muavza
    | छूट | रिफ़ंड | रिफंड | डिस्काउंट | कैशबैक | मुआवज़ा | मुआवजा | पैसे\s+(?:वापस|लौटा)
    | தள்ளுபடி | ரீஃபண்ட் | ரீபண்ட் | கேஷ்பேக் | இழப்பீடு | பணத்தை?\s*திரும்ப | பணம்\s*திரும்ப
    | டிஸ்கவுண்ட்
    """,
    re.IGNORECASE | re.VERBOSE,
)


def breaks_promise_rule(text: str) -> bool:
    squeezed = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    # Also catch "d i s c o u n t" and "dis.count".
    joined = re.sub(r"(?<=\b\w)[\s._*-]+(?=\w\b)", "", squeezed)
    return bool(_BLOCKED.search(squeezed) or _BLOCKED.search(joined))
