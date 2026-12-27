"""General brakes on what the word lists read: when it is a STOP, and when a return is meant.

The lists in rules.py can't hold every wording, so these look at the whole message. A return
needs a clear yes or a clear "return it", and one "don't", "keep" or "why" is enough to block it.
A STOP is final, so it must be about every message, not one channel, number or time of day.
"""

import re

from app.agent.words import words

# ----------------------------------------------------------- is it really a return?
_IT = r"(?:it|this|that|one|(?:the|this|my|your|that) (?:parcel|order|product|item|package|thing)|parcel|order)"
_REFUSES_PARCEL = words(  # "I don't want it" agrees with a return
    rf"(?:do not|don'?t|dont|didn'?t|did not|no longer|not) (?:really )?(?:want|need|require|order|ordered)(?: {_IT})?(?! (?:to|you|a|any (?!more)|back|return\w*))(?: (?:any ?more|now|at all))?",
    r"(?:no|not) (?:needed|required|interested|mine|ours|our (?:order|parcel))", r"no need", r"(?:no ?body|no ?one|none)(?: \w+){0,6}", r"not interested", r"i did not", r"it is not ours",
    rf"(?:mujhe |hume |ab |ye |yeh |{_IT} )*(?:koi )?(?:nahi|nahin|nhi) (?:chahiye|chaiye|chahie|lena|mangaya|mangwaya|kiya|hai)(?: (?:hai|h|ab|mujhe))*", r"chahiye (?:hi )?(?:nahi|nhi)", r"(?:koi )?(?:zaroorat|zarurat|jarurat) (?:nahi|nhi|nahin)(?: hai)?", r"kisi (?:ne|ko)(?: \w+){0,6}", r"mat bhejo",
    r"नहीं (?:चाहिए|चाहिये|लेना|है|मंगाया|मंगवाया|किया)(?: (?:है|मुझे))?", r"(?:चाहिए|चाहिये) (?:ही )?नहीं", r"(?:कोई )?(?:जरूरत|आवश्यकता) नहीं(?: है)?", r"किसी (?:ने|को)(?: \S+){0,6}", r"मत भेजो",
    r"யாரும்?(?: \S+){0,5}", r"yaarum(?: \w+){0,5}", r"(?:எங்களோடது|என்னோடது) இல்ல", r"(?:engaludhu|ennodadhu) illa", r"தேவை ?இல்ல", r"தேவையில்ல", r"theva?i ?illa\w*",
)  # fmt: skip
_BARE_VENDAM = re.compile(  # "enakku vendam", but not "return vendam" or "cancel vendam"
    r"^\W*(?:(?:yes|ok|okay|aama|ama|amam|seri|sari|enakk?u|engalukk?u|idhu|ithu|indha|parcel|order|ini|sir|anna|ஆமா|ஆம்|சரி|எனக்கு|எங்களுக்கு|இது|இந்த|பார்சல்|ஆர்டர்|இனி|சார்|அண்ணா|அனுப்ப)[\s,.]+)*"
    r"(?:vendam|venam|vendaam|venaam|வேண்டாம்|வேணாம்|வேண்டாங்க)(?=[\s,.!]|$)"
)
_NOT = words(  # any "don't", "won't", "no": the forms, not the phrases
    r"no", r"not", r"never", r"dont", r"wont", r"cant", r"cannot", r"didnt", r"\w+n't", r"(?:would|should|could|do|does|is|was|have|has)nt", r"without", r"instead", r"why", r"how", r"what", r"when", r"who", r"if", r"unless", r"maybe", r"think", r"should",
    r"na", r"nahi+n?", r"nhi", r"nai", r"mat", r"kyu+n?", r"kyo+n?", r"kya", r"agar", r"shayad", r"नहीं", r"मत", r"न", r"ना", r"क्यों", r"क्या", r"अगर", r"शायद",
    r"[\u0b80-\u0bff]*(?:ாதீ|ாதே|ாதி|மாட்ட|வேண்டாம்|வேணாம்|கூடாது|முடியாது|முடியல)", r"இல்ல", r"ஏன்", r"எதுக்கு",
    r"\w*a(?:dh?|th?)(?:ee|i|ei|e)(?:nga|ngo|ngal)?", r"maa?tt?\w*", r"vend?aa?m", r"venaa?m", r"koodadh?u", r"mudiya\w*", r"illa\w*", r"yen", r"edhuk\w*",
)  # fmt: skip
_KEEP = words(  # they take it, or want it brought again
    r"keep\w*", r"take (?:it|this|the)?(?! ?back)", r"(?:i|we)(?:'ll| will) (?:take|accept|receive|collect)", r"accept", r"(?:bring|come|deliver|try)\w*", r"again", r"(?:send|give) (?:it )?(?:to )?(?:me|us)",
    r"rakh\w*", r"le (?:lunga|lungi|lenge|lunga|leta|leti)", r"lunga", r"dobara", r"dubara", r"phir se", r"रख\S*", r"ले (?:लूंगा|लूंगी|लेंगे)", r"दोबारा", r"फिर से",
    r"[\u0b80-\u0bff]*க்(?:கிற|கற|குற|கிறே|கறே|குவ|கொள்கிற|கொள்வ)[\u0b80-\u0bff]*(?:ேன்|ோம்)", r"கொண்டு ?வ", r"கொண்டு ?வா", r"மறுபடி", r"எனக்கு (?:வேணும்|வேண்டும்)", r"வேணும்", r"வேண்டும்", r"வச்சு",
    r"\w+k+(?:i|u|a)?r(?:e|ae|a)n", r"\w+k+uv(?:e|ae)n", r"kondu ?v\w*", r"marubadi\w*", r"marupadi\w*", r"venu?m", r"vendum", r"thirumba(?! (?:anupp|edu))",
)  # fmt: skip
_AGAIN_TO_ME = re.compile(r"திரும்ப\s+(?:அனுப்பு|கொண்டு)\S*(?:\s+\S+)*?\s*எனக்கு|எனக்கு\s+திரும்ப")


def sure_return(t: str) -> bool:
    """A clear "return it" while we ask about the return: no "don't", "keep" or "why" left."""
    if "?" in t or _AGAIN_TO_ME.search(t):
        return False
    # "No, send it back": that no is to an earlier offer.
    rest = re.sub(r"^\W*(?:no|nahi|नहीं|illa|இல்ல)\s*,", " ", t)
    rest = re.sub(r"changed? (?:my|our) mind|மனசு மாறி\S*|(?<!\w)no worries(?!\w)", " ", rest)
    rest = re.sub(
        r"(?<!\w)(?:bol|keh|kah) (?:diya|di) na(?!\w)", " ", rest
    )  # "I told you, didn't I"
    rest = _REFUSES_PARCEL.sub(" ", _BARE_VENDAM.sub(" ", rest))
    return not (_NOT.search(rest) or _KEEP.search(rest))


# ----------------------------------------------------------- is it a STOP to everything?
_WAY = r"(?:messag\w*|msg\w*|texts?|text(?:ing)?|sms|whats ?app\w*|wa|calls?|calling|phone|ring|e?mail)"
_USE = r"(?:me|us|only|instead|please|pls|my|on|karo|karna|kar ?(?:do|lo|lena|dena)|kro|kijiye|kar|bhejo|bhej ?(?:do|dena)|bhejna|pann?u\w*|panni\w*|anupp?u\w*|is (?:ok|fine|better)|chalega|theek)"
_OTHER_WAY = words(  # what is left asks for another way; "don't call or message me" does not
    rf"(?<!or\x20)(?<!nor\x20)(?<!and\x20)(?<!aur\x20)(?<!ya\x20){_WAY} {_USE}", rf"(?:use|on|by|via|through|sirf|only|bas) (?:my )?{_WAY}", r"(?:use|try) (?:mine|my \w+|this (?:number|one)|the other)",
    r"(?:मैसेज|मेसेज|संदेश|कॉल|फोन|व्हाट्सएप) (?:करो|करना|करें|कीजिए|कर (?:दो|लो|लेना|देना)|भेजो|भेजें|भेज दो)", r"(?:மெசேஜ்|மெசெஜ்|வாட்ஸ்அப்|வாட்ஸப்|கால்|போன்)\S* (?:பண்ணு|பண்ணி|அனுப்பு|செய்)",
)  # fmt: skip
_WHOSE = words(  # one number or one person, not us writing to them
    r"(?:my |the |her |his )?(?:wife|husband|mother|father|mom|mum|dad|son|daughter|brother|sister|neighbou?rs?|guard|watchman|boss|office|work|home|landline|other|old|second)(?:'?s)?(?: (?:number|phone|mobile|no|line))?(?= |\W|$)",
    r"(?:him|her|them)", r"(?:wife|husband|mummy|papa|biwi|pati|padosi|guard|office|ghar)(?: \w+)? (?:ko|ke|ka|wale|par|pe)", r"(?:पत्नी|पति|मम्मी|पापा|पड़ोसी|गार्ड|ऑफिस|घर)(?: \S+)? (?:को|के|का|वाले|पर)", r"(?:மனைவி|அம்மா|அப்பா|கணவர்|பக்கத்து|ஆபீஸ|ஆபிஸ)", r"(?:wife|amma|appa|office|pakkath?u)(?: \w+)? ?(?:ku|kku|kitta)",
)  # fmt: skip
_WHEN = words(  # a time of day, or what they are doing right now
    r"(?:before|after|between|until|till|from|around) \d", r"(?:before|after|until|till|during|in|at) (?:the )?(?:morning|noon|afternoon|evening|night|lunch|dinner|office|work|school|midnight|this time|that time|odd hours)(?: hours)?", r"at (?:this|that) time", r"right now", r"(?:when|while|because|as|cause) (?:i|we|he|she|the|my|baby)(?:'m|'re| am| are| is)?", r"i(?:'m| am) (?:in|at|on|busy|driving|working|sleeping|travell?ing)", r"(?:today|tonight|for now)",
    r"(?:meeting|driving|sleep\w*|asleep|nap\w*|busy)", r"so (?:raha|rahi|rahe|jata|jati|gaya|gayi)", r"sot[aei]", r"neend", r"(?:raat|subah|dopahar|sha+m|din)(?: (?:ko|me|mein|ke time))", r"abhi", r"\d+ baje", r"(?:रात|सुबह|दोपहर|शाम|दिन) (?:को|में)", r"अभी", r"सो (?:रहा|रही|रहे)", r"मीटिंग", r"बजे",
    r"(?:மீட்டிங்|தூங்க|தூங்கு|பிஸி|இப்போ|இப்ப|ராத்திரி|நைட்|மணிக்கு)", r"(?:thoong\w*|toong\w*|ippo|ippa|raathiri|manikk?u|night ?la)",
)  # fmt: skip
_BRING = words(  # they still want the parcel
    r"(?:deliver|bring|come|resend|re-?deliver)(?: \w+){0,3}", r"(?:send|leave|drop) (?:it|the parcel|my parcel|my order|parcel|tomorrow|today)", r"i(?:'ll| will) (?:take|collect|be (?:home|there))", r"(?:parcel|order|saman|samaan) (?:\w+ )?(?:bhej|la|de|chahiye)\w*", r"(?:aana|aao|aa ?jao|aa ?jana|le aana|le aao)", r"(?:पार्सल|ऑर्डर|सामान) (?:\S+ )?(?:भेज|ला|दे|चाहिए)\S*", r"(?:आना|आओ|आ जाओ|आ जाना|ले आना)",
    r"(?:வாங்க|வந்துடு|வரலாம்|கொண்டு வா|டெலிவரி பண்ணு)", r"(?:vaanga|vandhudu\w*|varalam|kondu ?v\w*|deliver pannunga)", r"(?:பார்சல்|ஆர்டர்)\S* (?:அனுப்புங்க|கொடுங்க)", r"(?:parcel|order) (?:anupp?unga|kudunga)",
)  # fmt: skip
_FOR_GOOD = words(  # these always mean everything
    r"un ?subscribe\w*", r"opt(?:ing)?[ -]?(?:me )?out", r"(?:remove|delete|lose|block) (?:me|my \w+)", r"take (?:me|my (?:number|no|name)) off", r"mera (?:number|no) (?:\w+ ){0,3}?(?:hata|delete|remove|nikal|block)\w*", r"मेरा नंबर (?:\S+ ){0,3}?(?:हटा|डिलीट|निकाल|ब्लॉक)\S*",
)  # fmt: skip
_CANCELS = words(
    r"cancel\w*", r"(?:don'?t|do not|dont) (?:deliver|send|bring|come)", r"रद्द", r"कैंसिल", r"கேன்சல்"
)
_CLAUSES = re.compile(r"[,.;!?\u0964\n]+|(?<!\S)(?:and|but|aur|lekin|और|लेकिन|ஆனா)(?!\S)")


def not_all_messages(t: str, stop: re.Pattern[str]) -> str | None:
    """`stop` matched `t`. When it is only about one channel, person or time, or they ask for the
    delivery too, returns what is left of the message without that part. Otherwise None."""
    if _FOR_GOOD.search(t):
        return None
    rest = stop.sub(" ", t)
    about = " , ".join(c for c in _CLAUSES.split(t) if stop.search(c)) or t
    others = [c for c in _CLAUSES.split(t) if c.strip() and not stop.search(c)]
    limited = _WHOSE.search(about) or _WHEN.search(t)
    if not (
        limited or _OTHER_WAY.search(rest) or (_BRING.search(rest) and not _CANCELS.search(rest))
    ):
        return None
    return " , ".join(others).strip()


# ----------------------------------------------------------- "yes, but ..."
_AANA = re.compile(  # Roman Tamil "aana" is "but"; in Hindi it is "come"
    r"(?<!\w)((?:aa*ma*a*m?|amaa|seri|sari|sarida|yes|ok|okay|s|super)(?:nga|ng)?)[\s,.]+a+na+(?:l|lum)?(?!\w)[\s,.]*(?=(\w+)?)"
)
_HINDI_NEXT = re.compile(
    r"(?:kal|parso|aaj|subah|sha+m|dopahar|zaroor|jaroor|jaldi|time|samay|please|pls|ji|bhai\w*|hai|hoga|padega|chahiye|lekin|par|pe|to|toh|ghar|main|mai|hum)$"
)


def tamil_but(t: str) -> str:
    """ "aama aana mudiyathu" is "yes, but I can't", never "yes, come"."""

    def change(m: re.Match) -> str:
        hindi_ok = m[1][0] in "yos" and not m[1].startswith("sar") and not m[1].startswith("ser")
        if hindi_ok and (not m[2] or _HINDI_NEXT.match(m[2])):
            return m[0]
        return f"{m[1]} but "

    return _AANA.sub(change, t)
