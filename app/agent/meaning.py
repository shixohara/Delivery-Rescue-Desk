"""What a message is about: what they refuse, somewhere else to deliver, or only a question.

"Don't want" is a refusal only when it is about the parcel. "I don't want the hassle of cash"
is not. When we can't tell what they refuse, rules.py asks instead of offering a return.
"""

import re

from app.agent.words import words

# ----------------------------------------------------------- what is it they don't want?
# English and the other languages put the thing in different places: after, or before.
_REFUSE_EN = words(
    r"(?:don'?t|do not|dont|didn'?t|no longer|never|not) (?:(?:really|even|actually|also|ever) )?(?:want|need|require|wanted|needed)",
    r"no need (?:for|of|to)",
)
_REFUSE = words(
    r"(?:nahi|nahin|nhi|nai) (?:chahiye|chaiye|chahie|chiye|chaahiye|lena|mangta)", r"(?:chahiye|chaiye|chahie|lena) (?:hi )?(?:nahi|nahin|nhi)", r"(?:zaroorat|zarurat|jarurat) (?:nahi|nhi|nahin)",
    r"नहीं (?:चाहिए|चाहिये|लेना)", r"(?:चाहिए|चाहिये|लेना) (?:ही )?नहीं", r"(?:जरूरत|आवश्यकता) नहीं", r"(?:வேண்டாம்|வேணாம்|வேண்டாங்க|தேவையில்ல|தேவை இல்ல|தேவைப்படவில்ல)", r"(?:vendam|venam|vendaam|venaam|theva?i ?(?:illa|ille|illai))",
)  # fmt: skip
_GIVES_BACK = words(
    r"return\w*",
    r"cancel\w*",
    r"(?:wapas|vapas|vapis|wapis)",
    r"laut\w*",
    r"(?:रिटर्न|वापस|कैंसिल|कैंसल|लौटा\S*)",
    r"(?:ரிட்டர்ன்|திருப்பி|கேன்சல்)",
    r"thiruppi",
)
_IT_FIRST = re.compile(
    r"\s*(?:it|this|these|them)(?!\w)(?! (?:hassle|trouble|to )|\w)"
)  # "it tomorrow or ever"
_CLAUSE = re.compile(
    r"[,.;:!?\u0964]|(?<!\S)(?:but|lekin|magar|and|aur|so|isliye|because|cause|as|since|kyunki|kyuki|plus|लेकिन|मगर|और|इसलिए|क्योंकि|ஆனா|ஆனால்|மற்றும்|aana|aanaal)(?!\S)"
)
_PARCEL = words(
    r"(?:parcel|order|packet|package|product|item|saman|samaan|maal|stuff|thing|service)s?", r"(?:trimmer|(?:ear)?buds|earphones?|t ?-?shirts?|shirts?|face ?wash|pillows?|kurt[aie]s?|lipsticks?|sarees?|saris?|shoes?|dress(?:es)?|jeans)",
    r"(?:पार्सल|ऑर्डर|पैकेट|सामान|प्रोडक्ट|माल|कुर्ता|कुर्ती|साड़ी|शर्ट|तकिया|लिपस्टिक|ट्रिमर)", r"(?:பார்சல்|ஆர்டர்|பொருள்|பேக்கேஜ்|பாக்கெட்|குர்தா|சட்டை|புடவை|தலையணை|லிப்ஸ்டிக்|ட்ரிம்மர்)", r"porul\w*",
)  # fmt: skip
_POINTS_AT_IT = words(
    r"it", r"this", r"that", r"these", r"those", r"them", r"one", r"any ?thing", r"some ?thing", r"delivery", r"mine", r"ye", r"yeh", r"wo", r"woh", r"isko", r"ise", r"is", r"iski", r"uski", r"usko", r"kuch", r"(?:inki|unki)",
    r"(?:यह|ये|इसे|इसको|इस|इसकी|उसकी|वो|वह|कुछ|डिलीवरी)", r"(?:இது|இதை|இந்த|அது|அதை|அந்த|டெலிவரி|எதுவும்)", r"(?:idhu|ithu|indha|intha|adhu|athu|andha|edhuvum)\w*",
    r"to (?:take|keep|accept|receive|buy|have|get|continue|order|collect|proceed)",
)  # fmt: skip
_SOMETHING_ELSE = words(
    r"cash", r"cod", r"nakad", r"nagad", r"paise", r"paisa", r"rupees", r"money", r"change", r"chutt?a", r"chh?utta", r"payment", r"upi", r"online", r"card", r"link", r"app", r"loan", r"emi",
    r"jhanjh?a?t\w*", r"hassles?", r"troubles?", r"tension", r"head ?aches?", r"pareshani", r"problems?", r"bother", r"mess", r"fuss", r"delays?", r"rush", r"jaldi",
    r"calls?", r"phone(?: calls?)?", r"messages?", r"otp", r"bags?", r"carry ?bags?", r"thaili", r"thaila", r"cover", r"box", r"packing", r"packaging", r"bill", r"invoice", r"receipt", r"gift ?wrap\w*",
    r"help", r"support", r"discounts?", r"refunds?", r"replacements?", r"exchange", r"appointment", r"reply", r"apology", r"sorry", r"excuses?", r"jawab", r"madad",
    r"days?", r"dates?", r"time", r"slots?", r"din", r"samay", r"morning", r"afternoon", r"evening", r"night", r"subah", r"dopahar", r"sha+m", r"raat", r"today", r"tomorrow", r"kal", r"aaj", r"parso", r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?", r"itwaar", r"ravivaar",
    r"to (?!take|keep|accept|receive|buy|have|get|continue|order|collect|proceed)\w+", r"(?:rukna|wait|intezaar)",
    r"(?:नकद|कैश|पैसे|पैसा|छुट्टे|झंझट|परेशानी|टेंशन|कॉल|फोन|मैसेज|ओटीपी|थैली|थैला|बैग|डिब्बा|बिल|रसीद|मदद|दिन|समय|टाइम|सुबह|दोपहर|शाम|रात|आज|कल|परसों|रविवार|संडे|लिंक|ऑनलाइन|छूट)",
    r"(?:கேஷ்|காசு|பணம்|சில்லறை|தொல்லை|தொந்தரவு|கால்|போன்|மெசேஜ்|பை(?![\u0b80-\u0bff])|பேக்|கவர்|பாக்ஸ்|பில்|ரசீது|உதவி|நேரம்|நாள்|காலை|மதிய|மாலை|இரவு|இன்னைக்கு|இன்று|நாளை|ஞாயிறு|லிங்க்|ஆன்லைன்)",
    r"(?:kaasu|kasu|panam|thollai|thondharavu|pai|udhavi|neram|naal|kaa?lai|madh?iyam|maa?lai|innaikku|naala?i\w*|nyayiru)",
)  # fmt: skip
_AROUND = words(  # who and how, never what
    r"i", r"we", r"me", r"us", r"my", r"our", r"the", r"a", r"an", r"any", r"of", r"mujhe", r"muje", r"mujhko", r"mereko", r"mere", r"mera", r"meri", r"hume", r"hame", r"hamein", r"humko", r"hum", r"main", r"mai", r"ab", r"abhi", r"to", r"toh", r"bhi", r"hi", r"koi", r"bilkul", r"ekdum", r"sach", r"mein", r"me", r"ki", r"ka", r"ke", r"ko", r"hai", r"h", r"bhai\w*", r"ji", r"sir", r"madam", r"yaar", r"please", r"pls", r"no", r"nahi+n?", r"yes", r"haan", r"ok", r"okay", r"sorry", r"actually", r"honestly", r"now", r"any ?more", r"at all", r"thanks?", r"thank you", r"hello", r"hi", r"namaste", r"already", r"really", r"just", r"also", r"because", r"wait",
    r"(?:मुझे|मुझको|हमें|हमको|मैं|हम|मेरे|मेरा|मेरी|अब|अभी|तो|भी|ही|कोई|बिल्कुल|की|का|के|को|है|भाई|भैया|जी|सर|नहीं|हां|सॉरी|प्लीज|ना)", r"(?:எனக்கு|எங்களுக்கு|நான்|நாங்க|இனி|இனிமே|இப்போ|இப்ப|சார்|அண்ணா|தம்பி|இல்ல|ஆமா|சரி|ப்ளீஸ்|மன்னிக்கவும்)", r"(?:enn?akk?u|engalukk?u|naan|nan|ini|inime\w*|ippo|ippa|sir|anna|thambi|illa|aama|seri|sari)",
)  # fmt: skip
_ENDS_IT = re.compile(
    r"(?<!\S)(?:now|any ?more|at all|from|if|until|till|when|i|we|he|she|please|pls|you|thanks?|send|return|cancel|take|who|what)(?!\S)"
)
_A_VERB = words(  # "le liya nahi chahiye": the word before is no thing they refuse
    r"liya", r"li", r"gaya", r"gya", r"gayi", r"hai", r"tha", r"thi", r"diya", r"raha", r"rahi", r"kiya", r"hua", r"karke", r"kar", r"chuka", r"chuki", r"bola", r"kaha", r"लिया", r"गया", r"दिया", r"किया", r"हुआ", r"कहा", r"बोला", r"\S+ட்டேன்", r"\S+னேன்", r"\w+t+en",
)  # fmt: skip


def refused(t: str) -> tuple[str, bool]:
    """The message without the "don't want" that is about something other than the parcel,
    and whether there is one we can't place ("I don't want the drama")."""
    out, unclear, done = t, False, []
    for m in _REFUSE_EN.finditer(t):
        end = _CLAUSE.search(t, m.end())
        thing = t[m.end() : end.start() if end else len(t)]
        if m[0].endswith(" to"):
            thing = " to" + thing
        cut = _ENDS_IT.search(thing)
        thing = thing[: cut.start()] if cut else thing
        start = m.start()
        done.append((start, m.end() + len(thing) - (3 if m[0].endswith(" to") else 0), thing))
    for m in _REFUSE.finditer(t):
        starts = [c.end() for c in _CLAUSE.finditer(t, 0, m.start())]
        start = max([*starts, *(e for _, e, _ in done if e <= m.start()), 0])
        thing = t[start : m.start()]
        done.append((start, m.end(), thing))
    for start, end, thing in done:
        if _PARCEL.search(thing) or _GIVES_BACK.search(thing) or _IT_FIRST.match(thing):
            continue
        if _SOMETHING_ELSE.search(thing):
            out = out.replace(t[start:end], " , ", 1)
            continue
        if _POINTS_AT_IT.search(thing):
            continue
        rest = _AROUND.sub(" ", thing).split()
        if rest and len(rest) <= 3 and not _A_VERB.search(" ".join(rest)):
            unclear = True
            out = out.replace(t[start:end], " , ", 1)
    return re.sub(r"\s+", " ", out).strip(), unclear


# ----------------------------------------------------------- somewhere else
# "Send it to the shop" may mean back to the seller, so a shop counts only as "my shop".
_PLACES = r"(?:office|work ?place|work|hostel|college|school|factory|clinic|pg|native(?: place)?|(?<=my\x20)shop|(?<=our\x20)shop|(?<=meri\x20)dukaa?n)"
_KIN = r"(?:(?:my |our |the |a )?(?:sister|brother|friend|mother|mom|father|dad|parent|parents|uncle|aunt|aunty|cousin|in-?law|in-?laws|son|daughter|wife|husband|relative)(?:'?s'?)?)"
_KIN_IN = r"(?:bhai|behen|bahan|dost|maa|mummy|papa|chacha|mama|sasur|sasural|maike|biwi|beti|bete|rishtedaar)"
_IT = r"(?:(?: (?:it|this|that|the|my|parcel|order|package|item))*)"
_ELSEWHERE = words(
    rf"(?:deliver|send|bring|ship|redirect|drop|courier|reroute|come|want|need|get|give)(?:ed)?{_IT}(?: (?:instead|please))? (?:to|at|in) (?:(?:my|our|the|a) )?(?:(?:new|other|different|another) )?{_PLACES}(?! (?:from|till|until|hours?|time))",
    rf"(?:deliver|send|bring|ship|redirect|drop|courier|reroute|come|want|need|get|give)(?:ed)?{_IT} (?:to|at|in) {_KIN} (?:new )?(?:place|house|home|address|flat|office)",
    r"(?:to|at) (?:(?:a|my|our|the|some) )?(?:different|another|other|new) (?:address|place|location|house|home|flat|area|city)", r"(?:change|update) (?:the |my )?(?:delivery )?(?:address|location|place) to (?:(?:my|our|the) )?" + _PLACES,
    r"(?:don'?t|do not|dont|no longer|not) (?:live|stay|living|staying)(?: (?:in|at))?(?: (?:here|there|that (?:place|house|address)|this (?:place|house|address)))(?: (?:any ?more|now))?", r"(?:i|we)(?:'ve| have|'m| am| are)? (?:just |recently |already )?(?:moved|shifted|relocated)(?! (?:the|it))", r"(?:vacated|left) (?:that|the|this|my old) (?:house|flat|place|address|home|room)",
    rf"(?:{_PLACES}|{_KIN_IN} ke (?:ghar|paas|yahan)|sasural|maike) (?:(?:pe|par|pr|me|mein|ko|ke address pe|wale address pe) )?(?:hi )?(?:(?:bhej|bhijwa|deliver)(?! (?:diya|di|raha))\w*|(?:la|le aa|de) ?(?:do|dena|dijiye|dijiyega|aao|aana|jao))",
    r"(?:dusr[eai]|doosr[eai]|nay[eai]|kisi aur|alag) (?:address|pat[ea]|ghar|jagah|location)(?: (?:pe|par|pr|me|mein|ko))?(?: (?:bhej|deliver|bhijwa|la|de)\w*)?", r"(?:wahan|waha|vahan|vaha|yahan|yaha|udhar|us ghar (?:me|mein)|us address (?:pe|par)) (?:(?:ab|pe|par|main|hum) )*(?:nahi|nhi|nahin) (?:reh|rah)\w*", r"(?:ghar|makaan|makan|flat|room) (?:badal|shift|change|chhod|chod) ?(?:gaya|gya|liya|diya|kiya|kar liya|kar diya|ho gaya)?(?: hai)?", r"(?:hum|main|mai) (?:log )?shift ho (?:gaye|gaya|gayi|chuke|chuka)",
    r"(?:ऑफिस|दफ्तर|मेरी दुकान|हॉस्टल|कॉलेज|फैक्ट्री|ससुराल|मायके|(?:भाई|बहन|दोस्त|मम्मी|पापा) के (?:घर|यहां|पास)) (?:(?:पर|पे|में|को) )?(?:ही )?(?:भेज|डिलीवर|भिजवा|ला|दे)(?: (?:दो|देना|दीजिए|दें|कर दो|कर दीजिए|करो|करना))?(?:ो|ना|िए)?", r"(?:दूसरे|नए|किसी और|अलग) (?:पते|एड्रेस|घर|जगह)(?: (?:पर|पे|में))?", r"(?:वहां|यहां|उस घर में|उस पते पर) (?:(?:अब|पर|मैं|हम) )*नहीं (?:रह\S*)", r"(?:घर|मकान|फ्लैट) (?:बदल|शिफ्ट|छोड़) ?(?:गया|लिया|दिया|कर लिया|कर दिया|हो गया)?(?: है)?", r"(?:हम|मैं) शिफ्ट हो (?:गए|गया|गई)",
    r"(?:ஆபீஸ|ஆபிஸ|ஆஃபீஸ|அலுவலக|என் கடை|ஹாஸ்டல|காலேஜ)[\u0b80-\u0bff]*(?![\u0b80-\u0bff]) (?:அனுப்பு|அனுப்பி|கொண்டு வா|டெலிவரி|குடு|கொடு)", r"(?:வேற|வேறு|புது|புதிய) (?:அட்ரஸ|முகவரி|வீடு|வீட்டு|இடத்து)", r"வீடு (?:மாத்தி|மாறி|மாற்றி)", r"(?:அங்க|அங்கே|அந்த வீட்\S+) (?:(?:இப்போ|இப்ப|நான்|நாங்க) )*(?:இல்ல|இருக்கல|இருக்கவில்ல)", r"(?:என் )?(?:அக்கா|அண்ணா|தம்பி|தங்கச்சி|அம்மா|நண்பர்) வீட்டுக்கு (?:அனுப்பு|கொண்டு|டெலிவரி)",
    r"(?:office|en kadai|hostel|college) ?(?:ku|kku|ukku|la|le) (?:anupp|kondu|deliver|kudu|kodu)\w*", r"(?:vera|veru|pudhu|puthu) (?:address|adress|mugavari|veedu|veettu\w*|idath?u\w*)", r"vee?du (?:maath?i|maari|maatr?i|shift)\w*", r"(?:anga|andha veetla) (?:(?:ippo|ippa|naan|naanga) )*(?:illa\w*|irukk?ala\w*)",
)  # fmt: skip
_NOT_THERE_EITHER = words(  # "don't send it to my office"
    r"(?:don'?t|do not|dont|never|not|haven'?t|didn'?t) (?:\w+ ){0,2}(?:deliver|send|bring|ship|drop|come|moved|shifted|want|need|get|give)", r"mat", r"मत", r"அனுப்பாதீ", r"வேண்டாம்", r"anuppadh\w*",
)  # fmt: skip


def new_place(t: str) -> bool:
    """ "Deliver to my office instead", "I don't live there anymore": the address is a new one."""
    t = re.sub(r"[^\S\n]+", " ", t)
    return "?" not in t.rstrip("? ") and bool(_ELSEWHERE.search(t)) and not _NOT_THERE_EITHER.search(t)  # fmt: skip


# ----------------------------------------------------------- only a question
_GIVE_BACK = r"(?:return|change|cancel|exchange|reschedule|refuse|modify|replace|send it back)"
_LATER_ON = r"(?:later|after(?:wards| that| delivery| i)?|if|once|when|in future)"
_ONLY_ASKING = words(
    rf"(?:can|could|may|will|would|am|is) (?:i|we|it)(?: \w+){{0,3}} {_GIVE_BACK}(?:ed)?(?: \w+){{0,4}} {_LATER_ON}(?: \w+)*",
    rf"(?:pasand|accha|acha|achha|theek|fit)(?: \w+){{0,4}} (?:to|toh)(?: \w+)? (?:{_GIVE_BACK}|wapas|vapas|badal)(?: \w+){{0,3}} (?:sakt[aei]|jayega|jayegi|hoga|hogi|payega)(?: \w+){{0,2}}", rf"(?:baad|bad) (?:me|mein)(?: \w+)? (?:{_GIVE_BACK}|wapas|vapas|badal)(?: \w+){{0,2}} (?:sakt[aei]|jayega|jayegi|hoga|hogi|payega)(?: \w+){{0,2}}",
    r"(?:पसंद|अच्छा|ठीक|फिट)(?: \S+){0,4} तो(?: \S+)? (?:वापस|रिटर्न|कैंसिल|बदल)(?: \S+){0,3} (?:सकत\S+|जाएगा|होगा|पाएगा)(?: \S+){0,2}", r"बाद में(?: \S+)? (?:वापस|रिटर्न|कैंसिल|कैंसल|बदल|चेंज)(?: \S+){0,2} (?:सकत\S+|जाएगा|होगा|पाएगा)(?: \S+){0,2}",
    r"(?:பிடிக்கல\S*|பிடிக்காவிட்டால்|பிடிக்கலை\S*|அப்புறம்|பிறகு|பின்னாடி)(?: \S+){0,3} (?:ரிட்டர்ன்|திருப்பி|மாத்த|மாற்ற|கேன்சல்)\S*(?: \S+)? ?\S*(?:லாமா|முடியுமா)", r"(?:pidikk?al\w*|appu?ram|apparam|piragu)(?: \w+){0,3} (?:return|thiruppi|maath?\w*|change|cancel)(?: \w+)? ?(?:\w*lama+|mudiyuma|mudiuma)",
    r"(?:which|what) (?:address|location)(?: (?:will|are|is|do|does|did|it|you|u|have|going|to|be|come|coming|deliver|delivering|delivery|sent|send|this|the|parcel|order|at|in|for))+", r"^\W*(?:which|what) address\W*$", r"(?:is )?(?:it|this|that)?(?: is)? ?(?:the |at the |to the )?(?:correct|right|same) address\s*\?+", r"address (?:is )?(?:correct|right|sahi|theek)(?: (?:hai|h))?(?: (?:na|kya))?\s*\?+",
    r"(?:kaun ?s[ea]|konse|konsa|kis) (?:address|pat[ea]|jagah)(?: (?:pe|par|pr|me|mein))?(?: \w+){0,4}", r"(?:किस|कौन ?से|कौन ?सा) (?:पते|पता|एड्रेस|जगह)(?: \S+){0,4}", r"(?:எந்த|எந்தெந்த) (?:அட்ரஸ|முகவரி|விலாச|இடத்து)\S*(?: \S+){0,3}", r"(?:endha|entha) (?:address|adress|mugavari|idath?u)\w*(?: \w+){0,3}",
    r"(?:நாளைக்கா|நாளையா|இன்னைக்கா|இன்றா|காலையிலயா|காலையா|மதியமா) (?:இல்ல|இல்லை|அல்லது|இல்லனா)?\s*\S+(?:க்கா|யா|வா|மா|லா)", r"(?:naala?ikk?a+|innaikk?a+|kaalaiya+|madhiyama+)(?: (?:illa|illai|or|alladhu))? \w+a+",
)  # fmt: skip
_CALL_LATER = re.compile(
    r"\W*(?:(?:please|pls|ok|can you|sir|bhai|ji)\s+)*(?:(?:call|ring|phone)(?: (?:me|us))?(?: back)? (?:later(?: on)?|after ?(?:some ?time|a while|sometime)|in (?:a while|some time))"
    r"|(?:baad (?:me|mein)|thodi der (?:me|mein|baad)) (?:mujhe )?(?:call|phone) (?:kar\w*|kijiye)(?: (?:do|dena|na))?|(?:बाद में|थोड़ी देर (?:में|बाद)) (?:मुझे )?(?:कॉल|फोन) (?:कर\S*|कीजिए)(?: (?:दो|देना))?"
    r"|(?:அப்புறம்|பிறகு|அப்றம்) (?:கால்|போன்) (?:பண்ணு|செய்)\S*|(?:appu?ram|apparam|piragu) (?:call|phone) pann?u\w*)(?:\s+(?:please|pls|sir|ji|bhai|thanks?))*\W*"
)


def only_asking(t: str) -> bool:
    """ "Can I return it later if I don't like it?" and "which address will it come to?"."""
    return bool(_ONLY_ASKING.search(t) or _CALL_LATER.fullmatch(t))


# ----------------------------------------------------------- "the day after that"
NEXT_ONE = words(
    r"(?:(?:on )?the )?(?:next|following) (?:day|date)", r"(?:the )?(?:day|date) (?:after|following) (?:that|it|this)", r"(?:uske|us ke|iske|usse) (?:(?:agle|agla) (?:wale |wala )?(?:din|roz)|(?:baad|bad) (?:wale |wala )?din)", r"(?:उसके|इसके) (?:अगले (?:वाले )?दिन|बाद (?:वाले )?दिन)",
    r"(?:அதுக்கு|அதற்கு|அதுக்கும்) (?:அடுத்த|மறு) ?நாள்", r"(?:adhu(?:kk?u)?|athu(?:kk?u)?) (?:adutha|aduththa|maru) ?naal",
)  # fmt: skip
EITHER = re.compile(r"(?<!\S)(?:or|ya|या|அல்லது|illana|alladhu)\s*$")
