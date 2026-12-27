"""Spots "please say that again": the customer did not hear or follow our question.

Matches only when the WHOLE message asks for that, so "repeat, but on Monday" or "dobara bhejo"
(send it again) is still read by the normal rules.
"""

import re

_WAYS = [
    # English
    r"repeat(?: (?:that|it|this|yourself|again|(?:the |your )?(?:last |previous )?(?:question|message|part)))*",
    r"(?:say|ask|tell)(?: me)?(?: (?:that|it|this))? (?:again|once more|one more time)",
    r"pardon(?: me)?",
    r"what (?:did|do) (?:you|u) (?:just )?(?:say|ask|mean)",
    r"what (?:was|is) (?:that|(?:the|your) question)",
    r"(?:did ?n[o' ]?t|did not) (?:get|catch) (?:that|it|you|what you (?:said|asked)|(?:the|your) question)",
    r"(?:did ?n[o' ]?t|did not|do ?n[o' ]?t|do not|could ?n[o' ]?t|could not|ca ?n'?t|can ?not) (?:hear|understand)(?: (?:that|it|you|what you (?:said|asked)|(?:the|your) question))?",
    # Hinglish
    r"(?:(?:phir|fir)(?: se)?|dobara|dubara|ek baar (?:aur|(?:phir|fir)(?: se)?)) (?:se )?(?:bol|bata|kah|keh|puch|pooch|repeat)\w*",
    r"repeat (?:kar|kijiye|kariye)\w*",
    r"kya (?:bola|bole|kaha|pucha|poocha|bol rahe (?:ho|hain?))",
    r"samajh (?:me |mein |mai )?(?:nahi|nahin|nai|nhi) (?:aaya|aya|aayi|aa raha|aa rahi)",
    r"(?:nahi|nahin|nai|nhi) samjh?a|samjh?a (?:nahi|nahin|nai|nhi)",
    r"sunai (?:nahi|nahin|nai|nhi) (?:diya|de raha)",
    # Hindi
    r"(?:फिर(?: से)?|दोबारा|दुबारा|एक बार (?:और|फिर(?: से)?)) (?:से )?(?:बोल|बता|कह|पूछ|रिपीट)\S*",
    r"रिपीट (?:कर|कीजिए)\S*",
    r"क्या (?:बोला|बोले|कहा|पूछा)",
    r"समझ (?:में )?नहीं (?:आया|आई|आ रहा|आ रही)",
    r"नहीं समझा|समझा नहीं",
    r"सुनाई नहीं (?:दिया|दे रहा)",
    # Tamil, in both scripts
    r"(?:மறுபடியும்|மறுபடி|திரும்பவும்|திரும்ப|மீண்டும்|இன்னொரு (?:முறை|தடவை|வாட்டி)) (?:சொல்|கேளு)\S*",
    r"என்ன (?:சொன்ன|கேட்ட)\S*",
    r"புரிய(?:ல|லை|லங்க|லீங்க|வில்லை)|கேட்கல(?:ை)?|காது கேட்கல(?:ை)?",
    r"(?:marupadiyum|marubadiyum|marupadi|thirumbavum|thirumba|innoru (?:murai|thadava|vaati)) (?:sol|kelu)\w*",
    r"enna (?:sonn|ketta|keteenga)\w*",
    r"puriyala|puriyalai|puriyavillai|puriyalainga",
]  # fmt: skip
_ASKS = "|".join(_WAYS)
_FILLER = (
    r"i|can|could|will|would|you|u|please|pls|plz|kindly|just|want|wanted|need|to|me|for|the|hey|hello"
    r"|sorry|oh|huh|hmm|um|uh|no|what|again|once|more|one|time|question|dude|bro|sir|madam"
    r"|aap|aapne|ap|apne|tum|tumne|mujhe|mujhko|maine|main|mai|zara|jara|kuch|kripya|bhai|kar|karo|kariye|kijiye|dijiye|do|sawal"
    r"|आप|आपने|मुझे|मैं|मैंने|ज़रा|जरा|कुछ|कृपया|प्लीज|प्लीज़|सॉरी|भाई|कर|करो|करिए|कीजिए|दीजिए|दो|सवाल"
    r"|நீங்க|நீங்கள்|எனக்கு|கொஞ்சம்|ப்ளீஸ்|சாரி|ஒரு|முறை|கேள்வி|enakku|konjam|neenga|oru"
)
_PIECE = re.compile(rf"(?<!\S)(?:{_ASKS})(?!\S)")
_LEFT = re.compile(rf"(?:(?:{_FILLER})(?:\s+|$))*")


def asked(t: str) -> bool:
    """`t` is one customer message, in small letters."""
    t = " ".join(re.sub(r"[.,!?;:।\"“”…-]+", " ", t.replace("’", "'")).split())
    rest, found = _PIECE.subn(" ", t)
    return bool(found) and bool(_LEFT.fullmatch(" ".join(rest.split())))
