"""Understands clear messages without any AI. Returns "unclear" when not sure.

Order matters: STOP first, then money requests and disputes, then things we can book,
and only then abuse and small talk. An angry customer who names a day still gets the day.
"""

import re
from datetime import date

from app.agent import address, again, agrees, meaning, safety
from app.agent.words import norm, words
from app.domain import Intent, Slot

# ---------------------------------------------------------------- STOP
_MSG_ANY = r"(?:m[ae]s+[ae]g\w*|msgs?|texts?|sms|communications?|correspondence|contact)"
_OPT_OUT = words(
    rf"(?:do not|don'?t|dont|never) (?:want|wish|need|like)(?: to (?:receive|get|have))? (?:(?:any|any ?more|more|further|your|the|such|all|this) )*{_MSG_ANY}", rf"no (?:further|more|other) {_MSG_ANY}", rf"(?:cease|end)(?: all| any| these| your| the)* {_MSG_ANY}", r"(?:take|remove|delete) my (?:number|no|num|name)(?: (?:off|from))?", r"lose my (?:number|no)", r"^\W*dnd\W*$",
    rf"(?:do not|don'?t|dont|never) s(?:en|ne)d (?:me |us )?(?:any ?more |any |more |these |further )?{_MSG_ANY}", r"st+o?p+ (?:msg|messag|mesag|text)\w*",
    r"(?:message|msg|sms|notification)\w*(?:\W+\w+){0,6}?\W+(?:band|bandh|bund) (?:karo|kar do|kr do|krdo|kardo|kijiye|kariye|karein)", r"(?:मैसेज|मेसेज|संदेश)(?:[\s,]+\S+){0,6}?[\s,]+(?:बंद|बन्द) (?:करो|करें|कीजिए|करिए|कर दो|कर दीजिए)",
    r"(?:contact|message|msg|sms) pann?a?(?:(?:dh|th|d|t)(?:i|e)\w*| (?:vendam|venam|vendaam|venaam))", r"(?:message|msg|sms) (?:pann?radh?a|anuppr?adh?a) (?:niruth\w*|stop\w*)", r"(?:message|msg|sms) anuppa(?:dh|th|d|t)\w*", r"en (?:number|no|num)\w* (?:\w+ ){0,3}?(?:edu\w*|neek\w*|remove|delete)", r"(?:call|message|msg)\w*(?: um)?(?: \w+){0,2} (?:edhuvum\w*|ethuvum\w*|onnum(?:e)?) (?:vendam|venam|vendaam|venaam)", r"call ?um (?:vendam|venam|vendaam|venaam) (?:message|msg) ?um (?:vendam|venam|vendaam|venaam)", r"(?:மெசேஜ்|மெசெஜ்|செய்தி)\S* (?:\S+ )?(?:அனுப்பி|பண்ணி)\S* (?:இருக்காதீ|இருக்காதே)", r"இந்த நம்பரு?க்கு (?:\S+ )?(?:அனுப்பாதீ|அனுப்பாதே)",
    r"^\W*(?:(?:ok|okay|no|please|pls|hey) )?stop\W*(?:please|pls|now|it|this|all|stop|\W)*$",
    r"(?:do not|don'?t|dont|never) (?:want|wish) to hear from (?:you|u)", r"enough (?:of|with) (?:these|your|the|this) (?:\w+ )?(?:messag\w*|msgs?|texts?|calls?|spam\w*)",
    r"not interested in (?:your|these|any|the|getting|receiving)(?: \w+)? ?(?:messages?|msgs?|texts?|sms|calls?|updates|notifications?)",
    r"bas kar(?:o|do|iye)?(?: \w+){0,3} (?:messages?|msgs?|sms|calls?)",
    r"(?:message|messages|msg|msgs|sms|call) pann?a(?:dh|th|d|t)(?:i+|ee|e|a)?(?:nga)?",
    r"stop (?:all )?(?:these |this |the |your |any )?(?:messag\w*|msg\w*|texts?|texting|sms|whatsapp\w*|calls?|calling"
    r"|contacting|sending|spam\w*|notifications?|chat\w*|bothering|disturbing|pinging|bhejna)",
    r"stop (?:karo|kar do|krdo|kr do|kijiye)",
    r"(?:un ?subscribe|opt(?:ing)?[ -]?(?:me )?out|remove (?:me|my (?:number|no|num|contact|name))|delete my (?:number|no|num|contact|data)"
    r"|take me off|block (?:me|my number))",
    r"(?:do not|don'?t|dont|never|no need to) (?:ever )?(?:message|msg|text|contact|call|whatsapp|ping|sms|disturb|write to"
    r"|send (?:me )?(?:any ?more |any |more |these )?(?:messages?|msgs?|texts?|sms))(?: (?:me|us|again|any ?more|ever|here))*",
    r"(?:do not|don'?t|dont|never) (?:want|need|wish|like)(?: to)? (?:(?:get|getting|receive|receiving|see|have|be getting) )?(?:(?:any ?more|any|these|such|your|more|all|so many|the) )*"
    r"(?:messages|msgs|texts|sms|calls|notifications|spam|updates|alerts|reminders)",
    r"(?:no more|stop) (?:all |these |the |your |sending |any |with )*(?:updates|alerts|reminders)", r"(?<!address\x20)(?<!pata\x20)(?:koi )?(?:updates?|alerts?) (?:nahi|nahin|nhi) (?:chahiye|chaiye|chahie|bhej\w*)", r"(?:updates?|alerts?) (?:mat|na) (?:bhej|do|karo)\w*(?: (?:do|dijiye))?", r"(?:updates|alerts) (?:vendam|venam|vendaam|venaam)",
    r"(?:अपडेट|अपडेट्स) (?:नहीं (?:चाहिए|चाहिये|भेजो|भेजना)|मत (?:भेजो|भेजिए|भेजना|दो))", r"அப்டேட்\S* (?:\S+ )?(?:வேண்டாம்|வேணாம்|அனுப்பாதீ)",
    r"(?:do not|don'?t|dont) (?:want|wish|like) to be (?:contacted|messaged|texted|called|disturbed)",
    r"(?:band|bandh|bund) (?:karo|kar do|kr do|krdo|kardo|kijiye|kariye|karein)(?: \w+){0,3}? (?:messages?|msgs?|sms|texts?|calls?)",
    r"(?:mat|na) (?:bhejo|bhejiye|bhejna|karo|kijiye)(?: \w+){1,3}? (?:messages?|msgs?|sms|texts?)",
    r"(?:बंद|बन्द) (?:करो|करें|कीजिए|करिए|कर दो|कर दीजिए)(?: \S+){0,3}? (?:मैसेज|मेसेज|संदेश|एसएमएस|कॉल)",
    r"no more (?:messages?|msgs?|texts?|calls?|sms)", r"leave me alone", r"quit (?:messag|text|call)ing",
    r"(?:message|messages|msg|msgs|sms|call|calls|phone|contact|text|whatsapp|notification)s?(?: \w+){0,2}? (?:mat|na|band|bandh|nahi|nhi)"
    r" (?:karo|karna|kro|krna|kar|kr|kijiye|kariye|karein|bhejo|bhejna|bhejiye|bhej|chahiye|chaiye)(?: (?:do|dena|dijiye|na))?",
    r"(?:mat|nahi|nhi|na) (?:bhejo|bhejna|karo|karna|bhejiye) (?:message|messages|msg|msgs|sms|call|calls)",
    r"(?:bhejna|bhejana|karna) (?:band|bandh|bund) (?:karo|kar do|kr do|krdo|kardo|kijiye|kariye|karein)",
    r"(?:mera|mere) (?:number|no|num) (?:\w+ ){0,3}?(?:hata|hatao|hatado|delete|remove|nikal|nikaal|block)\w*",
    r"(?:message|messages|msg|msgs|sms) (?:se )?pareshan mat karo",
    r"(?:मैसेज|मेसेज|संदेश|मेसेज|एसएमएस|कॉल|फोन|व्हाट्सएप)(?:\s\S+){0,3}? (?:मत|बंद|बन्द|ना|न) (?:करवा|करा|भेजा|करो|करें|कीजिए|करिए|कीजिये|कर दो|कर दीजिए|भेजो|भेजना|भेजिए|भेजें|करना|चाहिए)",
    r"(?:मैसेज|मेसेज|संदेश)(?:\s\S+){0,2}? नहीं (?:चाहिए|भेजना|भेजो|भेजें)", r"(?:मत|नहीं) (?:भेजो|भेजना|भेजिए|करो|करना) (?:मैसेज|मेसेज|संदेश|कॉल)",
    r"(?:भेजना|संदेश|मैसेज) (?:बंद|बन्द) (?:करो|करें|कीजिए|करिए|कर दो|कर दीजिए)", r"मेरा नंबर (?:\S+ ){0,3}?(?:हटा|डिलीट|निकाल|ब्लॉक)\S*",
    r"^\W*(?:स्टॉप|बंद करो|बंद कीजिए|बंद करें)\W*$", r"संपर्क (?:मत|ना|न) कर\S*",
    r"(?:மெசேஜ்|மெசெஜ்|செய்தி|குறுஞ்செய்தி|எஸ்எம்எஸ்|கால்|போன்|தொடர்பு)\S*(?:\s\S+){0,3}? (?:அனுப்பாதீ|அனுப்பாதே|அனுப்ப வேண்டாம்|வேண்டாம்|பண்ணாதீ|பண்ணாதே|செய்யாதீ|செய்யாதே|பண்ண வேண்டாம்|செய்ய வேண்டாம்|நிறுத்து|கொள்ளாதீ|கொள்ள வேண்டாம்)",
    r"(?:இனி|இனிமேல்|மேலும்) (?:\S+ ){0,2}?(?:மெசேஜ்|செய்தி|தொடர்பு)\S* (?:\S+ )?(?:வேண்டாம்|அனுப்பாதீ)",
    r"^\W*(?:ஸ்டாப்|நிறுத்து\S*)\W*$", r"என் (?:நம்பர|எண்)\S* (?:\S+ ){0,4}?(?:நீக்க|எடுத்து|அழி)",
    r"(?:message|messages|msg|msgs|sms) pann?a (?:vendam|venam|vendaam|venaam|koodadhu)",
    r"(?:message|msg|sms) (?:anuppa ?(?:dh?i?nga|the|adheenga|atheenga|dheenga|venam|vendam)|pannadh?a?e?e?nga|venam|vendam)",
    r"(?:மெசேஜ்|மெசெஜ்|கால்|போன்)\S*(?:[\s,]+\S+){0,4}?[\s,]+வர(?:க் ?கூடாது|வே கூடாது)",
    r"(?:discontinue|cease|halt) (?:all |any |the |your |these |sending |further )*(?:whats ?app|sms|messag\w*|msgs?|texts?|communications?|notifications?)(?: (?:communications?|messages?|msgs?))?",
    r"(?:whats ?app|msgs?|messages?|sms)(?: (?:karna|krna|bhejna|karne|pe|par))* (?:chh?od|chh?or) (?:do|dijiye|dena|de)",
)  # fmt: skip
_ANYTHING = r"(?:any ?thing|any|messages?|(?:any(?: (?:more|other))? )?of (?:these|those|this)|(?:any )?(?:more )?(?:these|those|stuff|things))"
_NOTHING_MORE = words(  # "don't send me anything again"; not "don't send it again"
    rf"(?:do not|don'?t|dont|never|stop) (?:ever )?send(?:ing)?(?: (?:me|us))? {_ANYTHING}(?: (?:to )?(?:me|us|like this))?(?: (?:again|any ?more|more|else|ever(?: again)?|further|from now(?: on)?))+(?: of (?:these|those|this))?",
    r"(?:do not|don'?t|dont|never|stop) (?:ever )?send(?:ing)?(?: (?:me|us))? any(?: ?more)? of (?:these|those)", r"never (?:ever )?send (?:me|us) any ?thing",
    r"(?:do not|don'?t|dont) (?:want|need)(?: to (?:get|receive|see|hear))? (?:any ?thing (?:more|else|again|further) from (?:you|u)|any(?: ?more)? of (?:these|those))", r"(?:do not|don'?t|dont) (?:want|need) to (?:get|receive|see|hear) any ?thing (?:more|else|again|further)", r"no more of (?:these|those)",
    r"(?:(?:dobara|dubara|phir(?: (?:se|kabhi))?|fir(?: se)?|aage se|aur|ab se|kabhi) )(?:mujhe |hume )?kuch (?:bhi )?(?:mat|na) bhej\w*", r"(?:mujhe |hume )?kuch (?:bhi )?(?:(?:dobara|dubara|phir(?: se)?|fir(?: se)?|aage se|aur) )?(?:mat|na) bhej\w*(?: (?:dobara|dubara|phir se|fir se|aage se|kabhi))",
    r"(?:दोबारा|दुबारा|फिर से|फिर कभी|फिर|आगे से|और|अब से|कभी) (?:मुझे |हमें )?कुछ (?:भी )?(?:मत|न|ना) भेज\S*", r"(?:मुझे |हमें )?कुछ (?:भी )?(?:मत|न|ना) भेज\S* (?:दोबारा|दुबारा|फिर से|आगे से|कभी)",
    r"(?:இனிமே|இனிமேல்|இனி|மறுபடி\S*|திரும்ப|மேலும்|வேற) (?:எனக்கு )?(?:எதுவும்|எதுவுமே|ஒன்னும்|எதையும்) (?:அனுப்பா|அனுப்ப வேண்டாம்|அனுப்ப வேணாம்)", r"(?:inime\w*|ini|marubadi\w*|thirumba|vera) (?:enakk?u )?(?:edhuvum\w*|ethuvum\w*|onnum) anuppa?(?:dh|th|d| vendam| venam)\w*",
)  # fmt: skip
# "Don't send anything more until Friday", "... just the parcel": still wants something.
_NOTHING_BUT = words(
    r"until", r"till", r"before", r"today", r"tomorrow", r"just", r"only", r"but", r"except", r"with (?:it|the|my|this)", r"kal", r"aaj", r"sirf", r"bas", r"आज", r"कल", r"सिर्फ", r"நாளை", r"இன்னை",
    r"parcels?", r"orders?", r"products?", r"items?", r"पार्सल", r"ऑर्डर", r"பார்சல்", r"ஆர்டர்",
)  # fmt: skip
_DONT_BOTHER = words(
    r"(?:do not|don'?t|dont|never|stop|quit) (?:bother|disturb|trouble|harass|annoy|irritat\w*|pester)(?:ing)?(?: (?:me|us|with \w+|again|any ?more))+", r"(?:pareshan|pareshaan|paresan|tang|disturb) (?:mat|na|nahi) (?:karo|kro|kariye|kijiye|karna|kar|karein)(?: (?:mujhe|hume))?", r"(?:परेशान|तंग|डिस्टर्ब) (?:मत|ना|न) (?:करो|करें|कीजिए|करिए|करना|कीजिये)",
    r"(?:தொல்லை|தொந்தரவு|டிஸ்டர்ப்) (?:பண்ணா|செய்யா|கொடுக்கா|குடுக்கா|தரா|பண்ண வேண்டாம்|செய்ய வேண்டாம்)", r"(?:thollai|tholla|thondharavu|thontharavu|disturb) (?:pann?a|kudukka|kodukka|seyya|thara)(?:dh|th|d|t)\w*",
)  # fmt: skip
_NOT_OPT_OUT = words(
    # "Don't call, message me", "don't message, just deliver": how to reach them, not STOP.
    r"(?:don'?t|dont|do not) (?:call|phone|ring)(?: me)?(?: (?:now|right now))?\s*[,.]?\s*(?:(?:please|pls|just|only) )?(?:message|msg|text|whatsapp|sms) (?:me|only|instead|please|pls)",
    r"(?:don'?t|dont|do not) (?:call|phone|ring|message|msg|text)(?: me)?(?: (?:now|right now))?\s*[,.]?\s*(?:(?:because|as|cause) )?(?:i'?m|i am) (?:in|at|busy|driving|working|sleeping|on|travell?ing)",
    r"(?:don'?t|dont|do not) (?:call|phone|message|msg|text)(?: me)?\s*[,.]?\s*(?:(?:and|but) )?(?:just|simply|only|straight) (?:deliver|send|bring|come)",
    r"stop sending (?:me )?(?:(?:the|a|your|that|this|same|wrong|rude|late|new) ){0,3}(?:delivery|courier|boy|guy|man|driver|person|agent)",
    r"(?:call|phone) (?:mat|na) (?:karo|karna|kro|kijiye|kariye)\s*[,.]?\s*(?:(?:sirf|bas|please) )?(?:message|msg|whatsapp|text) (?:karo|karna|kro|kar|kijiye|bhejo|bhej)\w*",
    r"(?:call|phone) (?:mat|na) (?:karo|karna|kro|kijiye|kariye)\s*[,.]?\s*(?:(?:main|mai|abhi) ){0,2}(?:meeting|busy|office|driving|kaam)",
    r"(?:कॉल|फोन) (?:मत|ना|न) (?:करो|करना|करें|कीजिए|करिए)\s*[,.]?\s*(?:मैसेज|मेसेज|संदेश) (?:करो|करना|करें|कीजिए|भेजो|भेजें|कर दो)",
    r"(?:கால்|போன்) (?:பண்ணாதீ|செய்யாதீ|பண்ண வேண்டாம்)[\u0b80-\u0bff]*\s*[,.]?\s*(?:மெசேஜ்|மெசெஜ்) (?:பண்ணு|அனுப்பு|செய்)",
    r"(?:call|phone) pann?a(?:dh|th|d|t)\w*\s*[,.]?\s*(?:message|msg) (?:pann?u|anupp?u)\w*",
    r"time (?:\w+ )?(?:waste|kharab|barbad) (?:karna|krna) (?:band|bandh) (?:\w+)(?: do)?",
    r"no need to (?:call|phone)\b.*\b(?:deliver|send|leave|drop|bring|come)\w*",
    r"bus stop", r"non ?stop", r"(?:don'?t|do not|dont|never) stop", r"stop wasting \w+ time",
    r"(?:don'?t|dont|do not) (?:call|contact|message) (?:before|after|until|till|in the|at)",
    r"call (?:mat karna|nahi lagi|nahi laga|nahi aaya|nahi aayi|nahi utha\w*)", r"(?:call|phone|message|msg) nahi (?:kiya|aaya|mila|dekha|dekh)\w*",
)  # fmt: skip

# ---------------------------------------------------------------- money, disputes, people
_DISCOUNT = words(
    r"discounts?", r"cash ?back", r"refunds?", r"compensat\w+", r"coupons?", r"vouchers?", r"promo ?codes?",
    r"\d+ ?(?:%|percent) ?(?:off|less|kam|discount)?", r"(?:\d+ )?(?:rs|rupees|rupaye|rupay|₹) ?(?:\d+ )?(?:off|less|kam)",
    r"free (?:delivery|shipping|mein|me|main|de do|gift)", r"delivery (?:free|charges? (?:hata|maaf|waive|remove|kam))\w*", r"muft\w*",
    r"ch+oot", r"chhut", r"(?:price|rate|amount|paise|daam|kuch|thoda) (?:kam|less|reduce|km) (?:karo|kar|kro|krdo|karke|do|kardo)\w*",
    r"reduce (?:the )?(?:price|amount|rate|cost)", r"(?:lower|less|cheaper) (?:price|rate)", r"money back", r"paise? (?:wapas|vapas|return)\w*",
    "छूट", "डिस्काउंट", "रिफंड", "रिफ़ंड", "कैशबैक", r"मुफ्त\S*", r"फ्री(?! (?:हूं|हूंगा|हूंगी|रहूं|रहूंगा|रहूंगी|है|हैं))", r"(?:चार्ज|शुल्क|पैसे) (?:माफ|हटा|कम)\S*", r"(?:पैसे|दाम|कीमत|रेट) (?:कम|वापस) ?\S*", "मुआवजा",
    "தள்ளுபடி", "டிஸ்கவுண்ட்", "ரீஃபண்ட்", "ரீபண்ட்", "ரிஃபண்ட்", "கேஷ்பேக்", "இலவச", r"ஃப்ரீ(?!\S* (?:இருக்|இருப்))", r"சார்ஜ் இல்லாம", r"(?:விலை|பணம்)\S* (?:\S+ )?(?:குறை|திரும்ப|திருப்பி)", "சலுகை",
    r"(?:रुपये|रुपए|रुपया|रु|पैसे|दाम) (?:\S+ )?(?:कम|माफ)\S*", r"कम कर (?:दो|दीजिए|दीजिये|दें|दे|दीजिएगा)", r"knock (?:off|down)", r"(?:கம்மி|குறை)\S* (?:\S+ )?பண்\S*", r"ரூபாய்\S* (?:\S+ )?(?:கம்மி|குறை)\S*",
)  # fmt: skip
_MSG = r"(?:message|msg|sms|link|otp|call|mail|reply|notification)"
_DISPUTE = words(
    r"not (?:a |even )?(?:single|one) (?:\w+ ){0,3}(?:showed|came|turned|arrived|visited|rang|called)(?: up)?",
    r"no ?(?:body|one) (?:\w+ )?(?:came|come|visited|showed|arrived|reached|called|rang)", r"(?:never|didn'?t|did not|didnt|not) (?:came|come|visit|visited|show up|arrive|attempt|attempted)(?: (?:at all|here|home))?",
    r"(?:delivery )?(?:boy|guy|man|person|agent|courier|driver) (?:never|didn'?t|did not|didnt|nahi|hasn'?t) (?:even )?(?:came|come|visit\w*|show\w*|aaya|aya|arriv\w*|ring|rang|call\w*)",
    r"fake (?:attempt|delivery|entry|status|remark|update|ndr|msg|message|report)\w*", r"(?:false|wrong) (?:attempt|status|remark|entry|update)", r"(?:lying|liars?|jhooth|jhuth|jhoot|jhut)\w*",
    r"(?:koi|koyi)(?: \w+){0,3} (?:nahi|nahin|nhi|nai) (?:aaya|aya|aye|aaye|aa)(?: \w+)?", r"(?:koi|koyi) (?:aaya|aya) (?:hi )?(?:nahi|nhi|nahin)", r"(?:delivery (?:boy|wala)|courier wala|banda) (?:\w+ )?(?:aaya|aya) (?:hi )?(?:nahi|nhi|nahin)",
    r"(?:already|have) (?:\w+ )?(?:got|received|recieved|delivered|have)(?! no(?!\w))(?! (?:\w+ ){0,2}(?:message|msg|call|link|otp|cash|money|amount|change|address|number|details?|location|pin ?code|landmark|upi|gpay|paytm|time|plans?|question|doubt|work|meeting|discount|coupon|leave)s?)", r"(?:i|we) (?:have )?(?:got|received|recieved) (?:it|the parcel|my parcel|the order|my order|the package|parcel|order|package)",
    r"(?:it (?:was|is|got) |parcel |order |package )(?:already )?(?:delivered|received)", r"(?:parcel|order|saman|samaan|packet|delivery|package)(?: \w+){0,3} mil (?:gaya|gya|chuka|chuki|gayi)", r"(?:mujhe|hume|already|pehle hi|kal hi) (?:\w+ )?mil (?:gaya|gya|chuka)",
    r"कोई(?: \S+){0,3} नहीं आया", r"कोई आया (?:ही )?नहीं", r"(?:डिलीवरी (?:बॉय|वाला)|कूरियर वाला)(?: \S+){0,2} (?:नहीं आया|आया ही नहीं|आया नहीं)", r"झूठ\S*", r"(?:पार्सल|ऑर्डर|सामान|पैकेट)(?: \S+){0,3} मिल (?:गया|चुका|चुकी|गई)", r"(?:मुझे|पहले ही)(?: \S+)? मिल (?:गया|चुका)", r"फर्जी\S*",
    r"யாரும்? (?:\S+ ){0,2}?(?:வரவில்லை|வரல|வரலை|வரவே)", r"(?:டெலிவரி|கூரியர்)\S*(?: \S+){0,2} (?:வரவில்லை|வரவே இல்லை|வரல)", "பொய்",
    r"(?:பார்சல்|ஆர்டர்|பொருள்|பேக்கேஜ்)\S*(?: \S+){0,3} (?:கிடைத்து ?விட்டது|கிடைத்தது|கிடைச்சிடுச்சு|கிடைச்சிருச்சு|வந்துவிட்டது|வந்துடுச்சு|வாங்கிவிட்டேன்|வாங்கிட்டேன்)", r"ஏற்கனவே (?:\S+ ){0,2}?(?:கிடைத்|கிடைச்|வந்து|வாங்கி|பெற்ற)",
    r"(?:parcel|order|package)(?: \w+){0,3} (?:vandh?udh?u?chu|vandh?i(?:du|ru)chu|vandhachu|vanthuduchu|kidaichi\w+|kedachi\w+|vaa?ngiten|vaa?ngitten)",
    r"yaarum (?:\w+ )?(?:varala|varale|varavillai|varavey?)\w*",
)  # fmt: skip
_MSG_RECEIVED = words(rf"(?:got|received|mila|mil gaya) (?:the |your |a |this )?{_MSG}", rf"{_MSG} (?:mila|mil gaya|mil gya|received)", r"(?:मैसेज|लिंक|कॉल) मिल\S*")  # fmt: skip
_HUMAN = words(
    r"(?:some ?one|some ?body|any ?one|any ?body|person|human)(?: \w+)? (?:i|we) (?:can|could|may) (?:speak|talk|chat)", r"kisi (?:aadmi|admi|insaan|insan|bande|vyakti|staff)(?: \w+)? (?:se|ke saath)(?: \w+){0,2} baat(?: \w+){0,3}",
    r"(?:talk|speak|connect|chat|transfer)(?: \w+){0,3} (?:to|with|me to|2) (?:a |an |the |some ?|your |real |any)*(?:human|agent|person|someone|somebody|manager|executive|supervisor|representative|senior|officer|people|team|customer care)\w*",
    r"(?:real|actual|live) (?:human|person|agent)", r"(?:human|agent|manager|supervisor|executive|customer (?:care|service|support))(?: \w+){0,2} (?:please|pls|chahiye|chaiye|se|number|no|ko|ka)", r"^\W*(?:human|agent|manager|customer care|supervisor|executive)\W*$",
    r"(?:want|need|give|get) (?:me )?(?:a |an |the |your )*(?:human|agent|manager|supervisor|executive|real person|customer care)\w*", r"(?:please |pls |someone |can you |can someone |ask (?:someone|them) to )(?:please )?(?:call|phone|ring) me(?: back)?", r"^\W*call me(?: back)?(?: please| pls| now)?\W*$", r"call ?back",
    r"(?:kisi|koi|insaan|insan|aadmi|manager|agent|senior|executive|customer care)(?: \w+){0,3} (?:se )?baat (?:kar|karo|karao|karwao|karwa|karvao|karni|karna|kara)\w*", r"(?:mujhe|mereko|muje) (?:call|phone) (?:karo|kar|kro|kijiye|karwao|lagao)\w*", r"(?:insaan|insan) (?:hai|chahiye|se)", r"are you (?:a )?(?:bot|robot|machine|human)", r"i (?:have )?already paid", r"already paid", r"(?:pay|payment) (?:kar diya|ho gaya|ho gya|done|already)\w*",
    r"(?:किसी|इंसान|व्यक्ति|मैनेजर|एजेंट|अधिकारी|कस्टमर केयर)(?: \S+){0,3} (?:से )?बात \S+", r"मुझे (?:कॉल|फोन) (?:करो|करें|कीजिए|करिए|कर)\S*", r"(?:कस्टमर केयर|मैनेजर|इंसान)\S*",
    r"(?:மனித|மனுஷ|மேனேஜ|மேலாள|ஏஜென்|ஏஜெண்|அதிகாரி|யாராவது|யாரிடமாவது|யார்கிட்ட|கஸ்டமர் கேர|ஆள்|ஆளிட|ஆளோட|நபர)\S*(?: \S+){0,3} (?:பேச|பேசணும்|பேசனும்|இணை|கூப்பிட|கொடு)", r"எனக்கு (?:கால்|போன்) (?:பண்ணுங்க|செய்யுங்கள்|பண்ணு)\S*", r"(?:மேனேஜர்|மேலாளர்|கஸ்டமர் கேர்)",
    r"(?:manager|human|customer care|agent|manush\w+|manidh\w+|aal|yaar\w*|person|staff) ?(?:kitta\w*|kitte|ta|oda|kooda|idam) (?:\w+ )?pes\w*",
    r"human (?:agent|person|being|staff|executive|representative)s?", r"(?:arrange|set up|organi[sz]e|schedule) (?:me )?(?:a |an )?(?:phone )?call(?: ?back)?",
    r"bot se (?:nahi|nhi|nahin|nai) (?:ho\w*|baat)", r"(?:staff|banda|bande|aadmi|insaan|manager) (?:\w+ ){0,3}?(?:phone|call) (?:kare\w*|karo|karwa\w*|kijiye)",
    r"(?:போன்|கால்) பண்ண (?:சொல்|சொல்லுங்க)\S*", r"நேர்ல பேச(?:ணும்|னும்)",
)  # fmt: skip

_TALK_TO = words(  # plain enough to win over a "don't want" in the same message
    r"(?:talk|speak) (?:to|with) (?:a |an |some )?(?:real |actual )?(?:human|person|someone|agent)",
    r"kisi (?:aadmi|admi|insaan|insan|bande) se baat \w+",
    r"किसी (?:आदमी|इंसान|व्यक्ति|बंदे) से बात \S+",
)
_ALREADY_PAID = words(  # a person has to check the payment
    r"already (?:paid|prepaid|(?:done |made )(?:the )?payment)", r"(?:i |we )(?:have |had |'ve )?paid(?: (?:for )?(?:it|this|already|online|by \w+))*", r"i'?ve paid", r"it'?s (?:already )?(?:pre ?)?paid",
    r"(?:paise|paisa|payment|pay)(?: (?:to|already|pehle hi|online))* (?:kar|kr|de) (?:diya|diye|di|chuka|chuki)(?: \w+)?", r"(?:payment|paise) ho (?:gaya|gya|gayi)(?: \w+)?",
    r"(?:पैसे|पेमेंट|भुगतान|पेमेन्ट)(?: \S+){0,2} (?:(?:दे|कर) (?:दिए|दिया|दी|चुका|चुकी)|हो (?:गया|गई|गयी))(?: \S+)?",
    r"(?:பணம்|காசு|பேமெண்ட்|பேமென்ட்)\S*(?: \S+){0,2} (?:குடுத்துட்ட|கொடுத்துட்ட|கொடுத்துவிட்ட|கட்டிட்ட|கட்டிவிட்ட|பண்ணிட்ட|செலுத்திவிட்ட|செலுத்திட்ட)", r"(?:kaasu|kasu|panam|payment|pay)(?: \w+){0,2} (?:kudu(?:th)+u?t+en|pann?it+en|kat+it+en)\w*",
)  # fmt: skip

# ---------------------------------------------------------------- wishes for the courier
_AND = r"(?:(?:but|and|also|par|lekin|magar|aur) )?(?:(?:please|pls|just|can you|could you) )?"
_AND_HI, _AND_TA = r"(?:(?:और|लेकिन|मगर|पर) )?", r"(?:(?:ஆனா|ஆனால்) )?"  # words() goes by script
_CALL_FIRST = words(
    _AND + r"(?:call|phone|ring|give (?:me )?a (?:call|ring))(?: (?:me|us|my number|on my number|once|please))* (?:before|when|once|after) (?:(?:you|u|the|he|they|delivery|boy|guy|your|are|is) )*(?:com\w*|reach\w*|arriv\w*|deliver\w*|leav\w*|get here|here|near\w*)(?: (?:home|here|my home|me|it|the parcel))?",
    _AND + r"before (?:(?:you|u|they|he) )?(?:com\w*|deliver\w*|reach\w*|arriv\w*)\s*,? (?:please )?(?:call|phone|ring)(?: me| us)?",
    _AND + r"(?:aane|ane|aaney|delivery|pahu\w*|poh?uch\w*|nikalne)(?: (?:ke|se|karne|dene))* (?:pehle|pahle|phle|pehele)(?: (?:mujhe|ek|baar|bar|please))* (?:call|phone|fone)(?: (?:kar|karna|karo|kr|kro|karke|kijiye|kijiyega|do|dena|lena|please|me))*",
    _AND + r"(?:call|phone) (?:karke|krke|kar ke) (?:hi )?(?:aana|aao|aaiye|aaye)",
    _AND_HI + r"(?:आने|डिलीवरी|पहुंचने)(?: (?:के|से|करने))* पहले(?: (?:मुझे|एक|बार))* (?:फोन|कॉल)(?: (?:कर|करना|करो|करें|कीजिए|कीजिएगा|दो|देना|दीजिए|लेना))*", _AND_HI + r"(?:फोन|कॉल) करके (?:ही )?आ\S*",
    _AND_TA + r"(?:வர்றதுக்கு|வரதுக்கு|வருவதற்கு|வரும்|வர) ?முன்\S*(?: (?:எனக்கு|ஒரு))* (?:கால்|போன்)(?: (?:பண்ணு|செய்|பண்ணி))?", _AND_TA + r"(?:கால்|போன்) பண்ணிட்டு (?:வா|வர)",
    _AND + r"(?:vara\w*|varr?a?dh?uku|varu\w*)(?: ku)? (?:mun\w*|mundhi)(?: (?:enakku|oru))* (?:call|phone)(?: pann?\w*)?", _AND + r"(?:call|phone) pann?i(?:ttu|tu) (?:vaa?nga|varavum)",
)  # fmt: skip
_GUARD = r"(?:(?:security )?guard|security|watch ?man|neighbou?rs?|reception|gate ?keeper)"
_GIVE_TO = words(
    _AND + rf"(?:give|hand|leave|drop|deliver|hand ?over)(?: (?:it|this|that|the|my|parcel|order|package|over|off))* (?:to|with|at) (?:(?:the|my|our|a|building|next door|society) )*{_GUARD}(?: guard)?",
    _AND + r"(?:guard|security(?: guard)?|watchman|padosi|pados|chowkidar|chaukidar|neighbou?r)(?: (?:ko|ke|paas|pe|mein|me|yahan|ghar|wale|hi))* (?:de|chhod|chod|chor|rakh) ?(?:do|dena|dijiye|dijiyega|den|jana|jao)",
    _AND_HI + r"(?:गार्ड|वॉचमैन|सिक्योरिटी|पड़ोसी|पड़ोस|चौकीदार)(?: (?:को|के|पास|में|यहां|घर|ही))* (?:दे|छोड़|रख) ?(?:दो|देना|दीजिए|दीजिएगा|जाना|दें)",
    _AND_TA + r"(?:பக்கத்து|எதிர்) வீட்\S*(?: \S+)? (?:குடு|கொடு)", _AND_TA + r"(?:செக்யூரிட்டி|செக்யூரிடி|வாட்ச்மேன்)\S*(?: \S+)? (?:குடு|கொடு)", _AND + r"(?:security|watchman|guard|pakkath?u vee\w*)(?: (?:kitta|kitte|la|ku|ta))* (?:kudu\w*|kodu\w*)",
)  # fmt: skip
_DONT_END = re.compile(r"(?:don'?t|do not|never|not|didn'?t|why did you|you)\s*$")
_REQUESTS = (("call before coming", _CALL_FIRST), ("give it to a guard or neighbour", _GIVE_TO))

# ---------------------------------------------------------------- questions we may answer
_SCAM = r"(?:scam\w*|fraud\w*|fake|spam|genuine|legit\w*|cheating)"
_ASKS_WHO = words(
    r"who (?:is|are|r) (?:this|you|u|it|calling|messaging|texting|speaking)", r"who(?:'s|s) (?:this|calling)", r"^\W*(?:(?:ok|and|but|haan|ha|hi) )?who\W*$", r"(?:which|what) company",
    rf"(?:is|are|r) (?:this|it|you|u)(?: \w+){{0,4}} {_SCAM}", r"(?:is|are) (?:this|it|you) (?:for )?real(?! (?:human|person))", rf"^\W*{_SCAM}\s*\?+\W*$", rf"how (?:do|can) i (?:know|trust)(?: \w+){{0,4}} (?:real|{_SCAM}|you|this|it)",
    r"(?:aap|tum|ye|yeh|tu) (?:log )?(?:kaun|kon)", r"(?:kaun|kon) (?:ho|hai|hain|h)(?: (?:aap|tum|ye|yeh|bhai|ji))?\W*$", r"(?:kaun|kon) (?:bol|baat kar)\w*(?: \w+){0,2}", r"^\W*(?:(?:haan|ha|ji|ok|accha|acha|achha) )?(?:kaun|kon)\W*$",
    rf"{_SCAM}(?: \w+){{0,2}} (?:nahi|nahin|nhi)(?: (?:hai|na|h|hain))*", rf"(?:kya|ye|yeh)(?: \w+){{0,2}} {_SCAM}(?: \w+)? (?:hai kya|kya)", rf"kya (?:ye|yeh)(?: \w+)? (?:asli|{_SCAM})(?: \w+)?",
    r"(?:आप|तुम|यह|ये) (?:लोग )?कौन", r"कौन (?:हैं|है|हो)(?: (?:आप|तुम|भाई|जी))?\W*$", r"कौन (?:बोल|बात कर)\S*(?: \S+){0,2}", r"^\W*(?:(?:हां|जी|ओके|अच्छा) )?कौन\W*$", r"(?:फ्रॉड|स्कैम|धोखा|नकली)(?: \S+){0,2} नहीं(?: (?:है|ना|न))*", r"क्या (?:यह|ये)(?: \S+)? (?:फ्रॉड|स्कैम|असली|नकली|धोखा)(?: \S+)?",
    r"யார் (?:நீங்க|நீங்கள்|பேச|இது|நீ)", r"(?:நீங்க|நீங்கள்|இது) யார்", r"(?:ஸ்கேமா|மோசடியா|பிராடா|ஃபிராடா|ஃப்ராடா)", r"yaa?ru? (?:neenga|nee|pesur\w*|pesr\w*|idhu|ithu)", r"(?:neenga|idhu|ithu|nee) yaa?ru?", rf"(?:idhu|ithu)(?: \w+)? {_SCAM} ?a+h?",
)  # fmt: skip
_ASKS_ORDER = words(
    r"which (?:order|parcel|package|item|product|delivery)", r"what (?:order|parcel|package|item|product)", r"what(?:'s| is|s) (?:in|inside) (?:the|my|this|it)(?: \w+)?", r"what (?:did|have) i (?:order|buy|bought)\w*", r"what (?:is|'s) (?:this|it) (?:about|for|regarding)",
    r"(?:kaun ?sa|konsa|kaun ?si|konsi|kis) (?:order|parcel|saman|samaan|product|item)(?: \w+)?", r"(?:parcel|order|packet|package) (?:me|mein|main) kya(?: \w+)?", r"(?:कौन ?सा|कौन ?सी|किस) (?:ऑर्डर|पार्सल|सामान|प्रोडक्ट)(?: \S+)?", r"(?:पार्सल|ऑर्डर|पैकेट) में क्या(?: \S+)?",
    r"(?:எந்த|என்ன) (?:ஆர்டர்|பார்சல்|பொருள்)", r"(?:பார்சல்|ஆர்டர்)\S* என்ன", r"(?:endha|entha|enna) (?:order|parcel|porul)", r"parcel ?(?:la|le) enna(?: \w+)?",
)  # fmt: skip
_TIME_UNIT = r"(?:more )?(?:time|long\w*|late\w*|days?|hours?|din|der|ghante|baje|neram|naal|mani)"
_ASKS_PAY = words(
    rf"how much(?! {_TIME_UNIT})(?: (?:do|should|must|will|is|to|i|we|have|it|the|cash|money|amount|pay|need|cost|total|for|give|be))*", r"what(?:'s| is|s)(?: (?:the|my|total|cod|final|exact|bill))* (?:amount|price|total|bill|cost)", r"^\W*(?:(?:total|cod) )?(?:amount|price)\s*\?+\W*$",
    r"kitn[aei] (?:paisa|paise|rupa?y\w*|amount|cash|dena|dene|deni|payment|rupees)(?: \w+){0,3}", r"(?:paisa|paise|amount|price) kitn[aei](?: \w+){0,2}", r"kitn[ae] (?:ka )?(?:hai|h|hoga|hua|lagega)\W*$",
    r"कितन(?:ा|े|ी) (?:पैसा|पैसे|रुपये|रुपए|रुपया|अमाउंट|कैश|देना|देने|देनी|पेमेंट)(?: \S+){0,3}", r"(?:पैसे|पैसा|अमाउंट|कीमत) कितन(?:ा|े|ी)(?: \S+){0,2}", r"कितन(?:ा|े) (?:का )?(?:है|होगा|हुआ|लगेगा)\W*$",
    r"எவ்வளவு (?:பணம்|காசு|ரூபாய்|கொடுக்க|குடுக்க|தர|அமவுண்ட்|கட்ட)", r"(?:பணம்|காசு|விலை|அமவுண்ட்) எவ்வளவு", r"^\W*எவ்வளவு\W*$", rf"evv?a?l[ao]v?u?(?! {_TIME_UNIT})(?: (?:kaasu|kasu|panam|amount|rupees?|kudu\w*|kodu\w*|tharan\w*|tharav\w*|katt\w*|venum))*", r"(?:panam|kaasu|kasu|amount) evv?a?l[ao]v?u?",
)  # fmt: skip
_QUESTIONS = (("pay", _ASKS_PAY), ("order", _ASKS_ORDER), ("who", _ASKS_WHO))

# ---------------------------------------------------------------- what we can fix
_WHO = r"(?:bhai|bhaiya|behen|wife|husband|son|daughter|mom|mother|mummy|mum|dad|father|papa|brother|sister|beta|beti|biwi|pati|ghar (?:me|mein|pe)? ?(?:se )?(?:kisi|kisine)|family|someone at home|somebody at home|roommate|flatmate|uncle|aunty|dadi|nani|cousin|sis|bro)"
_SOMEONE_ORDERED = words(
    rf"{_WHO}(?: \w+){{0,4}} (?:ordered|order kiya|order kia|had ordered|mangaya|mangwaya|manga|order kiya tha|placed)", r"(?:ordered|placed)(?: it| this)? by (?:my )?" + _WHO, rf"{_WHO} did", r"it was my (?:brother|wife|husband|son|daughter|mother|father|sister)(?:'s)?",
    r"(?:भाई|बहन|पत्नी|पति|बेटे|बेटी|मम्मी|पापा|माँ|पिताजी|घर में किसी|घर पर किसी|घरवालों)(?: \S+){0,4} (?:ऑर्डर|मंगाया|मंगवाया|मँगाया)",
    r"(?:அண்ணன்|தம்பி|அக்கா|தங்கை|மனைவி|கணவர்|மகன்|மகள்|அம்மா|அப்பா|வீட்டில் (?:யாரோ|ஒருவர்))(?: \S+){0,4} (?:ஆர்டர்|வாங்கி)",
)  # fmt: skip
# The answer to "could someone at home have ordered it?": "haan mere bhai ne kiya tha".
_KIN = r"(?:(?:my|mere|meri|mera|en|ennoda|our|hamare) )?(?:wife|husband|son|daughter|mom|mother|mummy|mumm?a|mum|dad|father|papa|brother|sister|cousin|uncle|aunty|roommate|flatmate|friend|bhai|bhaiya|behen|bahen|didi|biwi|patni|pati|beta|bete|beti|amma|appa|anna|akka|thambi|thangachi|manaivi|kanavar|maa|dadi|nani|bhabhi)"
_KIN_HI = r"(?:भाई|बहन|पत्नी|पति|बेटे|बेटा|बेटी|मम्मी|पापा|मां|पिताजी|दीदी|भाभी|दादी|चाचा|दोस्त|घरवालों|घर (?:में|पे|पर) किसी|बीवी)"
_KIN_TA = r"(?:அண்ணன்|அண்ணா|தம்பி|அக்கா|தங்கை|தங்கச்சி|மனைவி|கணவர்|மகன்|மகள்|பையன்|பொண்ணு|அம்மா|அப்பா|யாரோ|வீட்டுக்காரர்)"
_KIN_DID = words(
    rf"{_KIN} (?:ne |has |had |might have |must have |may have |would have |could have |did |might |probably )+(?:hi )?(?:kiya|kia|ki|karaya|karwaya|kara|done|did|ordered|it|this|so)?(?: (?:tha|thi|hai|h|hoga|it|this|that))*", rf"(?:it was|its|it's|maybe|probably|must be|may be|might be|shayad) {_KIN}(?:'s)?", rf"^\W*(?:(?:yes|haan|ha|ji|yeah|ya|aama|oh)\W+)*{_KIN}\W*$", r"(?:yes|haan) (?:some ?(?:one|body)|kisi ne) (?:did|kiya)(?: \w+)?",
    r"ghar (?:me|mein|pe|par) (?:se )?kisi ne (?:hi )?(?:kiya|mangaya|mangwaya)(?: \w+)?", rf"{_KIN} (?:dhan |than )?(?:pann?i\w*|pann?a\w*|pott\w*|order\w*)", rf"{_KIN_HI} ने (?:ही |शायद )?(?:किया|की|मंगाया|मंगवाया|करवाया)(?: (?:है|था|थी|होगा))?", rf"{_KIN_TA}[\u0b80-\u0bff]*(?: (?:தான்|தா))? (?:பண்ணி|பண்ணா|போட்டா|செய்தா|செஞ்சா|ஆர்டர்)",
)  # fmt: skip
_NEVER_ORDERED = words(
    r"(?:never|didn'?t|did not|didnt|haven'?t|have not|not|no one|nobody|no ?body)(?: \w+){0,3} order(?:ed)?(?: (?:this|it|anything|any))?", r"(?:not|isn'?t|is not) (?:my|mine|our) ?(?:order|parcel|package)?", r"(?:wrong|not the right) (?:person|number|customer)",
    r"(?:order|orders)(?: \w+){0,2} (?:nahi|nahin|nhi|nai) (?:kiya|kia|kri|ki|kara|diya|hai|mera|tha)(?: \w+)?", r"(?:maine|mene|hamne|humne|kisi ne|kisine)(?: \w+){0,4} (?:nahi|nahin|nhi) (?:kiya|kia|mangaya|mangwaya|manga|kara)(?: \w+)?", r"(?:mera|meri|hamara) (?:order|parcel) (?:nahi|nhi|hai hi nahi)\w*", r"ye (?:mera|hamara) (?:nahi|nhi)(?: hai)?",
    r"ऑर्डर(?: \S+){0,3} नहीं (?:किया|दिया|की|है)", r"(?:मैंने|हमने|किसी ने)(?: \S+){0,4} नहीं (?:किया|मंगाया|मंगवाया|मँगाया)", r"(?:मेरा|हमारा) (?:ऑर्डर|पार्सल)? ?(?:नहीं|है ही नहीं)",
    r"ஆர்டர்\S*(?: \S+){0,3} (?:செய்யவில்லை|செய்யல|பண்ணல|பண்ணவில்லை|பண்ணலை|செய்யவே இல்லை|பண்ணவே இல்ல|கொடுக்கவில்லை|போடல|போடவில்லை)", r"(?:என்|என்னுடைய) (?:ஆர்டர்|பார்சல்) (?:இல்லை|அல்ல)", r"order (?:\w+ ){0,2}?(?:pannala|pannale|pannavillai|panala|podala)\w*",
)  # fmt: skip
_DONT_CANCEL = words(
    r"(?:don'?t|do not|dont|never) (?:take|send) (?:it|this|that|the parcel|my parcel) back",
    r"(?:cancel|stop) (?:the|my|this|that) (?:return|rto|cancellation)", r"^\W*(?:please )?cancel return(?: please| pls)?\W*$", r"return (?:cancel|band|rok)(?: ?(?:karo|kar do|kr do|kardo|do|dijiye|kijiye))?", r"return (?:vendam|venam|vendaam|venaam)",
    r"(?:रिटर्न|वापसी) (?:कैंसल|कैंसिल|रद्द|रोक|बंद)(?: \S+){0,2}", r"ரிட்டர்ன்\S* (?:\S+ )?(?:கேன்சல்|ரத்து|வேண்டாம்|வேணாம்)",
    r"(?:don'?t|do not|dont|not|never) (?:\w+ )?(?:cancel|return|send (?:it )?back|rto)\w*", r"(?:cancel|return|wapas|vapas)(?: \w+)? (?:mat|na|nahi) (?:karo|karna|kro|kar|kijiye|bhejo|bhejna|le)\w*", r"(?:रद्द|कैंसल|कैंसिल|वापस) (?:मत|ना|न|नहीं) \S+",
    r"(?:ரத்து|கேன்சல்|திருப்பி)\S* (?:\S+ )?(?:செய்யாதீ|பண்ணாதீ|அனுப்பாதீ|வேண்டாம்)", r"i(?:'ll| will| would)?(?: \w+)? return (?:home|on|by|from|tomorrow|back|after)", r"return(?:ing)? (?:home|from|to)",
)  # fmt: skip
# "Come tomorrow, else cancel", "if not delivered tomorrow, cancel it": they ask for tomorrow.
_CANCEL = r"(?:cancel\w*|return(?! home)|(?:send|take) (?:it )?back|wapas|vapas|रद्द|कैंसल|कैंसिल|वापस|रिटर्न|கேன்சல்|ரத்து|திருப்பி|thiruppi)"
_OR_CANCEL = re.compile(
    r"[\s,.]*(?<!\w)(?:or else|or|else|otherwise|if not|warna|varna|nahi+n? to+h?|nhi to+h?|वरना|नहीं तो|illana|illena|illati|இல்லன்னா|இல்லைன்னா|இல்லைனா|இல்லனா|இல்லாட்டி|இல்லாவிட்டால்)"
    rf"(?:[\s,]+(?!not |don)\S+){{0,3}}?[\s,]+{_CANCEL}.*$"
)
_IF_NOT = re.compile(
    r"(?<!\w)(?:if|agar|अगर)(?!\w)(?P<when>(?:(?!(?<!\w)(?:i|i'?m|we|main|mai|mein|nobody|मैं)(?!\w)).)*?(?:(?<!\w)(?:not|cannot|cant|dont|nahi+n?|nhi)(?!\w)|n't(?!\w)|नहीं).*?)"
    r"(?=$|,|(?<!\w)(?:then|to|toh|cancel\w*|return)(?!\w)|(?<!\S)(?:तो|कैंसल|कैंसिल|रद्द)(?!\S))"
)
_NOT_WORD = re.compile(
    r"(?<!\w)(?:not|cannot|can't|cant|don't|dont|won't|doesn't|isn't|didn't|nahi+n?|nhi)(?!\w)|नहीं"
)


def _unless_cancel(t: str, today: date) -> str | None:
    """The day they ask for, when cancelling is only for if we don't make it."""
    if not re.search(_CANCEL, t) or _DONT_CANCEL.search(t):
        return None
    either, unless = _OR_CANCEL.search(t), _IF_NOT.search(t)
    for kept in (
        either and t[: either.start()],
        unless and _NOT_WORD.sub(" ", unless["when"]),
    ):
        if kept and any(x is not None for x in find_when(kept, today)):
            return kept
    return None


# "I didn't refuse it", "refused by mistake": they want the parcel.
_NOT_REFUSED = words(
    r"(?:didn'?t|did not|didnt|never|haven'?t|have not) (?:\w+ )?(?:refused?|reject(?:ed)?|den(?:y|ied)|cancel(?:led|ed)?)(?: (?:it|this|the|my|parcel|order|delivery))*", r"never said no",
    r"(?:refused?|rejected|cancel(?:led|ed)|denied|said no)(?: \w+){0,3} (?:by|in) mistake", r"(?:by mistake|mistakenly|accidentally|wrongly)(?: \w+){0,2} (?:refused|rejected|cancel(?:led|ed)|denied)",
    r"(?:mana|manaa|refuse|cancel|reject) (?:hi |to |bhi )?(?:nahi|nahin|nhi) (?:kiya|kia|kara|kari|ki)(?: \w+)?", r"gal?ti se (?:\w+ )?(?:mana|manaa|refuse|cancel|reject)(?: (?:kar|kr|ho|kiya|diya|di|gaya|gya|tha|hua|hai))*",
    r"(?:मना|रिजेक्ट|कैंसल|कैंसिल|इनकार) (?:ही |तो |भी )?नहीं (?:किया|की|करा)(?: \S+)?", r"गलती से (?:\S+ )?(?:मना|रिजेक्ट|कैंसल|कैंसिल)(?: (?:कर|हो|किया|दिया|गया|था|है))*",
    r"(?:வேண்டாம்|வேணாம்)(?:னு|ன்னு|னுட்டு| என்று| எண்டு)? (?:\S+ )?(?:சொல்லல|சொல்லவில்லை|சொல்லவே|சொல்லலை)", r"(?:vendam|venam|vendaam|venaam) ?(?:nu|nnu|endu)? (?:\w+ )?soll?a(?:la|le|villai|vey?)\w*", r"(?:refuse|cancel|reject) pann?(?:ala|ale|avillai)\w*",
)  # fmt: skip
_RTO = words(
    r"(?:no|any) use (?:for|of) (?:it|this|that|the parcel|the order)", r"(?:of )?no use to (?:me|us)", r"let the (?:shop|seller|company|store|brand) (?:have|keep|take) (?:it|this|the parcel)", r"kaam (?:ka|ki|ke) (?:nahi|nhi|nahin)(?: \w+)?", r"काम (?:का|की|के) नहीं", r"(?:பயன்படாது|பயன்படாத|உபயோகம் ?(?:இல்ல|இல்லை)|உபயோகப்படாது)", r"payanpad\w*dhu", r"(?:திருப்பி|திரும்ப) (?:\S+ )?(?:கொடு|குடு)",
    r"cancel(?:led|l?ation)?(?: \w+)?", r"(?:don'?t|do not|dont|didn'?t|no longer|not|never) (?:\w+ )?(?:want|need|require|interested|wanted|needed)(?: \w+){0,3}", r"no longer (?:want|need|required|interested)", r"not interested", r"not (?:needed|required)", r"no need(?: \w+)?",
    r"(?:return|take|send)(?: (?:it|this|the|my|that))?(?: (?:parcel|order|package|product|item))? ?(?:back|to (?:the )?(?:seller|sender|company|brand|origin))", r"return (?:it|this|the|karo|kar|kr|krdo|kardo|please|pls|parcel|order|my)(?: \w+)?", r"^\W*return\W*$", r"(?:please|pls|want to|just) return", r"(?:bought|purchased|got) (?:it |one |this )?(?:from |some)?(?:else ?where|somewhere else|another)", r"rto",
    r"(?:nahi|nahin|nhi|nai) (?:chahiye|chaiye|chahie|chiye|chaahiye|lena|loonga|lunga|lungi|mangta|leni)(?: \w+)?", r"(?:chahiye|chaiye|chahie|lena) (?:hi )?(?:nahi|nahin|nhi)", r"(?:wapas|vapas|wapis|vapis|waapas|return)(?: \w+)? (?:le jao|le lo|lejao|le jaao|karo|kar do|kr do|krdo|bhej do|bhejdo|bhejo|kardo|le jaiye|kar dijiye|bhej dijiye)", r"(?:zaroorat|zarurat|jarurat) (?:nahi|nhi)\w*", r"return (?:maar|mar|de) do", r"lauta (?:do|dena|dijiye)", r"लौटा \S+", r"मन नहीं", r"mana kar\w*", r"rehne do",
    r"(?:रद्द|कैंसल|कैंसिल|कैन्सल)(?: \S+)?", r"नहीं (?:चाहिए|चाहिये|लेना|लूंगा|लूंगी|लेंगे)", r"(?:चाहिए|लेना) (?:ही )?नहीं", r"(?:वापस|रिटर्न) (?:ले|कर|भेज)\S*(?: \S+)?", r"(?:जरूरत|आवश्यकता) नहीं", r"रहने दो",
    r"(?:ரத்து|கேன்சல்|கேன்ஸல்)", r"(?:திருப்பி|திரும்ப) (?:\S+ )?(?:அனுப்ப|அனுப்பு|எடுத்து|அனுப்பிடு|அனுப்பி|கொண்டு)", r"ரிட்டர்ன்", r"(?:வேண்டாம்|வேணாம்|வேண்டாங்க|தேவையில்ல|தேவை இல்லை|தேவைப்படவில்லை)", r"(?:enakku|ini|ithu|idhu)? ?(?:vendam|venam|vendaam|venaam)", r"thiruppi (?:anupp|eduthu)\w*",
)  # fmt: skip
# A bare "don't want": beside another day or time it is about the time. Unless they name the
# parcel, or say send it back.
_NOT_WANTED = words(
    r"(?:nahi|nahin|nhi|nai) (?:chahiye|chaiye|chahie|chiye|chaahiye)", r"(?:chahiye|chaiye|chahie) (?:nahi|nahin|nhi)", r"नहीं (?:चाहिए|चाहिये)", r"(?:चाहिए|चाहिये) नहीं", r"(?:வேண்டாம்|வேணாம்|வேண்டாங்க)", r"(?:vendam|venam|vendaam|venaam)", r"(?:don'?t|do not|dont) want(?: (?:it|that))?(?! \w)", r"not (?:needed|required)", r"no need",
)  # fmt: skip
_RETURNED = r"(?:returned|cancell?ed|refunded|gone|removed|back|sent|taken|out)"
_THE_PARCEL = (
    r"(?:it|this|that|(?:(?:the|my|this|that|our) )?(?:parcel|order|product|item|package))"
)
_WANT_RETURN = words(rf"(?:want|need) {_THE_PARCEL} (?:to be )?{_RETURNED}")
# "I want it", "I'll keep it", "rakh lunga": after "shall we return it?" these take it back.
_KEEPS = words(
    rf"(?:(?:i|we)(?:'ll|'d| will| would| can| do| did| still| really| actually| now| also| definitely| like to)*|let (?:me|us)|will|but|now|actually|still|really|do|^\W*) (?:(?:want|need) (?:to )?)?(?:want|need|keep|take|accept|receive|collect) {_THE_PARCEL}(?:(?<=this)|(?<=that)|(?<=\w))(?! (?:to be )?{_RETURNED})(?! (?:parcel|order|product|item|package) (?:to be )?{_RETURNED})",
    rf"^(?:want|need) {_THE_PARCEL}(?! (?:to be )?{_RETURNED})", r"wants (?:it|this|the parcel)", r"(?:want|need) to (?:keep|receive|accept|have) (?:it|this|the parcel|my parcel)",
    r"(?:chahiye|chaiye|chahie|chiye)", r"(?:rakh|le) ?(?:lunga|lungi|loonga|loongi|lenge|leta|leti|lete)", r"(?:rakhna|lena) (?:hai|h|chahta|chahti|chahte)", r"rakh(?:u|oo)ng[ai]|rakhenge",
    r"(?:give|bring|send|deliver) (?:it|this|the parcel|my parcel) to (?:me|us)",
    r"(?:चाहिए|चाहिये)", r"(?:रख|ले) (?:लूंगा|लूंगी|लेंगे|लेता|लेती|लेते)", r"(?:रखना|लेना) (?:है|चाहता|चाहती|चाहते)", r"(?:रखूंगा|रखूंगी|रखेंगे)",
    r"(?:வேணும்|வேண்டும்|வேணுங்க|வேண்டுங்க)", r"(?:வச்சு|வெச்சு|வைத்து|வாங்கி|எடுத்து)க்(?:கிற|கற|குற|குவ|கொள்கிற|கொள்வ|கிட)", r"(?:venu?m|vendum|venunga)", r"(?:v[ae]ch+[iu]|vaangi|eduth+u)k+(?:i?r[ae]n|ur[ae]n|uv[ae]n|ar[ae]n|ir[ae]n|olv[ae]n)",
)  # fmt: skip
_NEGATED = words(
    r"no", r"not", r"never", r"\w+n't", r"dont", r"cant", r"wont", r"cannot", r"nahi+n?", r"nhi", r"nai", r"mat", r"why", r"नहीं", r"मत", r"इल्ला", r"இல்ல", r"வேண்டாம்", r"வேணாம்", r"மாட்ட", r"முடியாது", r"vendam", r"venam", r"illa\w*", r"maatt?\w+",
)  # fmt: skip
_SAME_MIND = words(
    r"(?:haven'?t|have not|won'?t|will not|not|never|didn'?t|don'?t)(?: \w+)? chang\w* (?:my|our) mind"
)
_FIRST_NO = re.compile(  # "No, I want it": the no is to our question
    r"^\W*(?:(?:no+|nope|nah|wait|sorry|nahi+n?|nhi|ruko|illai?|नहीं|नही|रुको|இல்லை|இல்ல|இல்லங்க)(?=[\s,.!-]|$)[\s,.!-]*)+"
)


def _keeps_it(t: str) -> bool:
    """They want the parcel after all, with no "not" near it."""
    t = _FIRST_NO.sub("", t)
    return "?" not in t and bool(_KEEPS.search(t)) and not _NEGATED.search(t)


_NO_CHANGE = words(  # "I don't want to change my address" refuses nothing
    r"(?:don'?t|do not|dont|no) (?:want|need|wish|have)(?: \w+)? (?:to )?(?:change|update|modify|edit)(?: \w+){0,3}", r"(?:address|pata|time|slot) (?:update|change|badalna)(?: \w+)? (?:nahi|nahin|nhi) (?:chahiye|karna|hai)",
)  # fmt: skip
_HAVE_ADDRESS = words(
    r"(?:you|u|they)(?: guys| people)?(?: already| should| must)? (?:have|got|know|has)(?: (?:got|already|the|my|our|full|correct|same))* address", r"(?:address|pata) (?:to |toh )?(?:already |pehle (?:hi|se) )?(?:hai|diya|de diya)(?: \w+){0,2} (?:aapke paas|apke paas|pehle hi|pehle se)", r"(?:aapke|apke) paas(?: \w+){0,2} (?:address|pata)(?: \w+)? hai",
)  # fmt: skip
_SURE_RTO = words(
    r"cancel\w*", r"return\w*", r"(?:wapas|vapas|wapis|vapis)", r"back", r"refuse\w*", r"reject\w*", r"(?:the |this |my |your |that )?(?:parcel|order|product|item|package|saman|samaan)", r"any ?more", r"at all", r"no longer", r"ab", r"interested", r"bought", r"mana", r"kabhi",
    r"रद्द", r"कैंस[िल]\S*", r"वापस", r"रिटर्न", r"(?:पार्सल|ऑर्डर|सामान)", r"अब", r"मना", r"ரத்து", r"கேன்ச", r"திருப்பி", r"திரும்ப", r"ரிட்டர்ன்", r"(?:பார்சல்|ஆர்டர்|பொருள்)", r"இனி", r"thiruppi", r"thirumba", r"ini",
)  # fmt: skip
# "Not now, later" (Tamil uses the same word for "don't want").
_NOT_NOW = words(
    r"(?:இப்போது|இப்போ|இப்ப) (?:வேண்டாம்|வேணாம்)",
    r"ippo(?:dhu)? (?:vend[ha]*a?m?|vena?a?m?)",
    r"abhi (?:nahi|nhi|nahin) chahiye",
    r"अभी नहीं चाहिए",
)
_NO_CALL = words(r"(?:call|phone) (?:pann?a )?(?:vendam|venam|vendaam|venaam)")  # not a refusal
_NO_COD = words(
    r"(?:cod|cash)(?: on delivery)? (?:vendam|venam|vendaam|venaam|nahi chahiye|nhi chahiye|nahi karna)", r"(?:don'?t|dont|do not) want (?:cod|cash on delivery)",
    r"(?:सीओडी|कैश|cod) नहीं (?:चाहिए|चाहिये|करना)", r"(?:cod|கேஷ்|சிஓடி) (?:வேண்டாம்|வேணாம்)",
)  # fmt: skip
_NO_CASH = words(
    r"(?:no|don'?t|dont|not|without|didn'?t)(?: (?:have|got|get|any|the|enough))* (?:cash|money)", r"(?:cash|kaa?su|paise)(?: \w+){0,2} (?:nahi|nahin|nhi|illa\w*|not)", r"(?:कैश|नकद|पैसे|पैसा)(?: \S+)? नहीं(?! (?:दूंगा|दूंगी|देंगे|देना))", r"(?:கேஷ்|காசு|பணம்)\S*(?: \S+)? இல்ல",
)  # fmt: skip
_CASH = words(
    r"^\W*(?:(?:in|by|with|only|ok|yes) )?(?:cash|cod|नकद|कैश|கேஷ்|cash on delivery)(?: (?:only|please|pls|on delivery|payment|hi|se|dhan|than|मात्र|ही))?\W*$", r"only cash", r"cash only",
    r"(?:i|we)(?:'ve| have| got| have got| will have| arranged| will arrange)(?: \w+)? cash(?: \w+)?", r"(?:pay|give|paying)(?: (?:you|him|it))? (?:(?:by|in|with) )?cash", r"cash (?:is )?(?:ready|arranged|available)",
    r"cash (?:hi |se |mein |me )*(?:dunga|dungi|doonga|doongi|denge|dena|de dunga|de dungi|hai|taiyar|ready)(?: \w+)?", r"(?:कैश|नकद) (?:ही |से |में )*(?:दूंगा|दूंगी|देंगे|दे दूंगा|दे दूंगी|है|तैयार)", r"cash ?(?:la|dhan|than|ah|aa)? (?:dhan |than )?(?:thar\w+|kudu\w+|tharuven|iruk\w*|ready)", r"(?:கேஷ்|கேஷா|காசு)\S* (?:தான் )?(?:தர|தரே|குடு|கொடு|இருக்)",
)  # fmt: skip
_CANT_PAY_ONLINE = words(
    r"(?:can'?t|cannot|cant|don'?t|dont|do not|won'?t|no|not|never)(?: \w+){0,3} (?:online|upi|gpay|prepaid|phonepe|paytm|card)", r"(?:online|upi|gpay|prepaid|phonepe|paytm|card)(?: \w+){0,3} (?:nahi|nahin|nhi|nai|mat)(?: \w+)?", r"(?:ऑनलाइन|यूपीआई)(?: \S+){0,3} नहीं", r"(?:ஆன்லை|யுபிஐ)[^\s,.]*(?: [^\s,.]+){0,3} (?:முடியாது|தெரியாது|வராது|இல்லை|வேண்டாம்)", r"only cash", r"cash (?:only|hi|se hi)(?: \w+)?",
)  # fmt: skip
_PREPAID = words(
    r"^\W*(?:(?:the|payment|yes|ok) )?(?:link|online|लिंक|லிங்க்)(?: (?:please|pls|plz|only|de do|bhejo))?\W*$",
    r"(?:tap|scan) and pay", r"pay(?:ing)?(?: \w+){0,2} (?:by|from|through|via|with|using|on) (?:an |the |my |your |some )?app", r"app (?:se|pe|par|me|mein) (?:\w+ )?(?:bhej|kar|de) ?(?:deta|deti|dunga|dungi|denge|raha|rahi|du)(?: \w+){0,2}", r"(?:paise|paisa|payment|amount|rupaye) (?:\w+ )?app (?:se|pe|par|me|mein)(?: \w+){0,3}", r"app (?:se|pe|par|me|mein) (?:paise|paisa|payment|pay|transfer)(?: \w+){0,3}",
    r"(?:my |the )?(?:bank|banking) app\w*", r"(?:பேங்க்|வங்கி) ?ஆப்", r"बैंक (?:के )?ऐप",
    r"upi", r"g ?pay", r"google ?pay", r"phone ?pe", r"paytm", r"bhim", r"pre ?paid", r"net ?banking", r"qr(?: code)?", r"(?:debit|credit) card", r"(?:by|with|via|through|use my|use) card", r"card (?:se|payment|pe)", r"(?:pay|paid|payment|paying|paise)(?: \w+){0,3} online", r"online(?: \w+){0,3} (?:pay\w*|transfer|payment|paise|de|kar|bhej)\w*", r"(?:pay(?:ment|ing)?|paymnt) ?(?:link|url)", r"(?:send|share|give)(?: me)?(?: the| a)? link", r"link (?:bhej|bhejo|bhejdo|do|de|send|dena|share)\w*(?: do| dena| dijiye)?", r"(?:pay|payment) (?:now|abhi|right now|in advance)", r"abhi (?:hi )?(?:pay|payment)(?: \w+)?", r"i(?:'ll| will| can)? pay (?:it )?(?:now|online|digitally)",
    r"ऐप (?:से|पर|में) (?:पैसे|पैसा|पेमेंट|भुगतान|ट्रांसफर)(?: \S+){0,3}", r"(?:पैसे|पेमेंट|भुगतान) (?:\S+ )?ऐप (?:से|पर|में)(?: \S+){0,3}", r"(?:ஆப்|ஆப்ப்|ஆப்பு)(?:ல|பில்|ல்|புல)?(?![\u0b80-\u0bff]) (?:பணம் |காசு )?(?:அனுப்பிடுறே|அனுப்புறே|அனுப்பிட்றே|அனுப்புவே|கட்டுறே|கட்டிடுறே|பண்ணிடுறே|பண்றே)", r"app ?(?:la|le) (?:panam |kaasu )?(?:anuppr?i?\w*r[ae]n|anuppuv[ae]n|kattr?\w*r[ae]n|pann?i?\w*r[ae]n)",
    r"ऑनलाइन(?: \S+)?", "यूपीआई", "यू पी आई", "गूगल पे", "फोन पे", "फोनपे", "पेटीएम", "प्रीपेड", r"(?:लिंक|पेमेंट लिंक) (?:भेज|दे|दो)\S*(?: \S+)?", r"(?:पेमेंट|भुगतान) लिंक", "क्यूआर",
    "ஆன்லை", "யுபிஐ", "யூபிஐ", "ஜிபே", "கூகுள் பே", "ஜிபிஐ", "போன்பே", "பேடிஎம்", "ப்ரீபெய்ட்", r"லிங்க்\S* (?:\S+ )?(?:அனுப்ப|அனுப்பு|கொடு|தா)", r"(?:பேமெண்ட்|பேமென்ட்|பணம் செலுத்தும்) லிங்க்", "கார்டு", r"link (?:anupp|kudu|thaa)\w*",
)  # fmt: skip
_WANTS = words(
    r"(?:i |we )?(?:do |still |really |also )*(?:want|need)(?: (?:it|this|the|my|to))(?: \w+)?", r"(?:please |pls |plz |just |kindly )?(?:deliver|send|bring|resend|re-?deliver|reattempt|re-attempt|redelivery|re-?schedule|try)(?: (?:it|again|the|my|now|once|soon|asap|quickly|jaldi|fast|one|parcel))*", r"come again", r"when (?:will|is|can|are|would)(?: \w+){0,5}", r"where is(?: \w+){0,3}",
    r"(?:chahiye|chaiye|chahie|chiye)(?: \w+)?", r"(?:bhej|bhijwa|la|le aa|laa)(?: ?(?:do|dena|dijiye|dijiyega|o|na|ao|aao|aana|deejiye|den))", r"bhejo", r"bhejna", r"bhejiye", r"aa ?(?:jao|jana|jaiye|jaao|jaana)", r"aana", r"aao", r"aaiye", r"kab (?:aayega|ayega|milega|aaoge|aayegi|tak|aa)(?: \w+)?", r"kahan hai(?: \w+)?", r"deliver(?:y)? (?:karo|kar do|kr do|krdo|kardo|kara do|karwa do|kijiye|karna|chahiye)", r"le (?:lunga|loonga|lungi|lenge|lunga)",
    r"(?:चाहिए|चाहिये)", r"(?:भेज|पहुंचा|दे|ला) (?:दो|दीजिए|दीजिये|देना|दें|जाइए)", r"भेजो", r"भेजिए", r"भेजें", r"आ (?:जाइए|जाओ|जाना|जाएं|जाइये)", r"आना", r"कब (?:आएगा|मिलेगा|तक|आयेगा|आएगी)", r"डिलीवर(?:ी)? (?:कर|करो|करें|कीजिए)\S*(?: \S+)?", r"ले (?:लूंगा|लूंगी|लेंगे)",
    r"(?:வேண்டும்|வேணும்|வேண்டுங்க|வேணுங்க)", r"அனுப்பு", r"அனுப்பி", r"அனுப்பவும்", r"வாருங்கள்", r"வாங்க", r"வரலாம்", r"வரவும்", r"கொண்டு வா", r"கொடுங்க", r"டெலிவரி (?:செய்|பண்ணு|கொடு)", r"எப்போ", r"எப்பொழுது", r"எப்போது", r"venum", r"anupp?unga", r"vaanga", r"kondu vaanga",
)  # fmt: skip

# ---------------------------------------------------------------- abuse and small talk
_ABUSE = words(
    r"idiots?", r"useless", r"stupid\w*", r"fools?", r"morons?", r"dumb\w*", r"rascals?", r"scoundrels?", r"nonsense", r"pathetic", r"shame(?:less| on you)", r"worst(?: \w+)?", r"go to hell", r"get lost", r"hell with", r"shut up", r"bull ?shit", r"fuck\w*", r"f\*+k?\w*", r"shit\w*", r"bastards?", r"bloody", r"cheaters?", r"frauds?", r"scam\w*", r"thie(?:f|ves)", r"rubbish", r"garbage", r"trash", r"crap\w*", r"damn\w*", r"wast(?:e|ing) (?:of )?(?:my |our )?time",
    r"pagal\w*", r"paagal\w*", r"bekaa?r\w*", r"bakwaa?s\w*", r"dimaa?gh? (?:mat|kharab|khana|kha)\w*(?: \w+)?", r"chor(?:o|on)?", r"kutt[aeoi]\w*", r"kamin[aeoi]\w*", r"gadh[aeo]\w*", r"ullu\w*", r"haraa?m\w*", r"saal[aeo]", r"nikamm[aeo]\w*", r"ghatiya", r"chutiy\w*", r"bh?en ?ch\w*", r"madar\w*", r"mc", r"bc", r"bhosd\w*", r"bewaku?oo?f\w*", r"bevkoof\w*", r"time (?:waste|kharab|barbad)(?: \w+)?", r"bhaa?d me(?:in)? jao", r"faltu", r"dhokebaaz\w*", r"besharam\w*", r"nala?a?yak\w*",
    r"परेशान (?:मत|ना|न) (?:करो|करें|कीजिए|करिए|करना)", r"बेकार\S*", r"पागल\S*", r"बकवास", r"गधे?\S*", r"कुत्ते?\S*", r"कमीने?\S*", r"निकम्मे?\S*", r"बेवकूफ\S*", r"चोर\S*", r"घटिया", r"हरामी?\S*", r"साले", r"उल्लू\S*", r"(?:दिमाग|समय|टाइम|वक्त) (?:मत|खराब|बर्बाद|ना)(?: \S+)?", r"भाड़ में जाओ", r"मूर्ख\S*", r"बेशर्म\S*", r"फालतू", r"धोखेबाज\S*",
    r"பயனற்ற", r"முட்டாள்", r"கேவல", r"மோசமான", r"படுமோச", r"வேஸ்ட்", r"திருட", r"நாய்", r"பைத்திய", r"லூசு", r"அறிவில்லாத", r"அறிவு (?:இல்ல|இருக்கா)", r"தொல்லை", r"வெட்கம்", r"நேரத்தை (?:வீணாக்|வீண்)", r"டைம் வேஸ்ட்", r"சனியன்", r"ஏமாற்று", r"மடையன்", r"தண்டம்", r"pareshan (?:mat|na) (?:karo|kro|kariye|kijiye|karna|kar)", r"thollai (?:pann?a|kudukka|kodukka)(?:dh|th|d|t)\w*", r"loosu", r"muttal\w*",
    r"அறிவு ?கெட்ட\S*", r"ஒழுங்கா (?:\S+ )?(?:செய்ய|பண்ண) தெரியா\S*",
)  # fmt: skip
_ASKS_FACT = words(r"^\W*(?:do|did) (?:you|u) know (?:if|when|where|what|how|who|which)")
_ABOUT_US = words(
    r"parcel",
    r"order\w*",
    r"package",
    r"deliver\w*",
    r"courier",
    r"product",
    r"item",
    r"my",
    r"mine",
    r"it",
    r"boy",
    r"guy",
    r"address",
    r"pay\w*",
    r"cash",
    r"money",
    r"return\w*",
)
_OFF_TOPIC = words(
    r"cricket", r"(?:match|matches|score|ipl|football|world cup)(?: \w+)?", r"weather", r"mausam", r"jokes?", r"chutkul\w*", r"movies?", r"film\w*", r"songs?", r"gaana", r"news", r"recipes?", r"horoscope", r"rashifal", r"stock market", r"share price", r"bitcoin", r"prime minister", r"election\w*", r"capital of", r"who (?:won|is the|will win)", r"homework", r"essay", r"poem", r"girlfriend", r"(?:recommend|suggest)(?: \w+){0,5}", r"(?:best|good|accha|acha|achha|sasta)(?: \w+){0,2} (?:phone|mobile|laptop|restaurant|hotel|movie|film|tv|bike|car|biryani)(?: \w+)?", r"train ticket\w*", r"petrol",
    r"gold (?:rate|price)", r"sone ka (?:bhav|rate)", r"सोने का \S+", r"मैच", r"क्रिकेट", r"स्कोर", r"मौसम", r"चुटकुल\S*", r"फिल्म\S*", r"गाना", r"समाचार", r"(?:अच्छा|बढ़िया|सस्ता)(?: \S+)? (?:फोन|मोबाइल|लैपटॉप|होटल|रेस्टोरेंट)", r"राशिफल", r"चुनाव",
    r"மேட்ச்", r"கிரிக்கெட்", r"ஸ்கோர்", r"வானிலை", r"மழை (?:வருமா|பெய்யுமா)", r"ஜோக்", r"படம்", r"சினிமா", r"பாட்டு", r"செய்திகள்", r"நல்ல (?:\S+ )?(?:போன்|மொபைல்|ஹோட்டல்|லேப்டாப்)", r"ஐபிஎல்", r"ராசிபலன்", r"தேர்தல்",
)  # fmt: skip
_YES = words(
    r"hn ?ji", r"hm+", r"seri(?:nga)?", r"yea+p?", r"sahi (?:likha|hai|h)", r"thik", r"सही (?:लिखा|लिखे)", r"एकदम", r"அதே",
    r"y+e+s+", r"yess*", r"yep", r"yup", r"yeah?", r"ya+", r"y", r"sure", r"ok(?:ay|ie|ey)?", r"k", r"kk", r"correct", r"right", r"confirm(?:ed)?", r"done", r"perfect", r"fine", r"go ahead", r"book it", r"proceed", r"absolutely", r"exactly", r"great", r"good", r"works(?: for me)?", r"agreed",
    r"ha+n*", r"haa+n*", r"hanji", r"haanji", r"ji", r"ji haa?n?", r"sahi(?: hai)?", r"theek(?: hai)?", r"thee?k(?: h| hai)?", r"tik(?: hai)?", r"bilkul", r"kar ?do", r"krdo", r"kr do", r"ho jayega", r"chalega", r"pakka", r"zaroor", r"accha", r"acha", r"badhiya",
    r"मंजूर(?: है)?", r"डन", r"jee", r"हां", r"हा", r"जी", r"सही(?: है)?", r"ठीक(?: है)?", r"बिल्कुल", r"बिलकुल", r"कर (?:दो|दीजिए|दें)", r"ओके", r"पक्का", r"जरूर", r"चलेगा", r"अच्छा",
    r"ஆம்", r"ஆமா", r"சரி", r"ஓகே", r"ஓக்கே", r"நிச்சயமா", r"கண்டிப்பா", r"பண்ணுங்க", r"செய்யுங்கள்", r"உறுதி", r"a+ma+m?", r"a+ma+nga", r"sari(?:nga)?", r"alright", r"all right", r"ok+a*y+", r"ok+", r"கரெக்ட்",
)  # fmt: skip
_YES_EMOJI = re.compile("[\U0001f44d\u2705\U0001f44c\u2714\U0001f197]")
# A yes books something, so it has to be clear: a yes word and nothing we don't expect beside it.
# "hmm" is not one. These words may stand next to a yes without making it less of a yes.
_HMM = words(r"hm+", r"mm+", r"oh", r"ah")
_BESIDE_YES = words(
    r"(?:kar|kr) ?do", r"that'?s (?:it|all|the one|my \w+)", r"this is my \w+", r"i'?m (?:sure|ok(?:ay)?|fine|good)",
    r"(?:thanks|thank ?(?:you|u)|thn?x|ty)(?: (?:so|very) much| a lot)?", r"dhanyava?a?d", r"shukriya", r"धन्यवाद", r"शुक्रिया", r"நன்றி", r"nandri", r"welcome", r"of course", r"definitely", r"sounds", r"looks", r"confirmed?", r"(?:i|we)(?:'ll| will| am|'m)(?: be)? (?:home|there|available|at home|free)", r"i (?:said|confirm|agree)", r"that'?s", r"it'?s", r"its", r"for (?:me|us)", r"with (?:me|us)", r"works?", r"and", r"then", r"my", r"same(?: (?:day|time|slot))?", r"at", r"on", r"in the", r"of", r"will do", r"you can", r"ma'?am", r"bro\w*", r"dear", r"team",
    r"(?:please |pls |plz )?(?:send|deliver|bring|book|schedule|do|come)(?: (?:it|this|that|the|my|parcel|order|package))*", r"booking", r"delivery", r"order", r"parcel", 
    r"(?:book|deliver|delivery|confirm) (?:kar|kr) ?(?:do|dijiye|den|dein|lo)", r"kar ?(?:dijiye|den|dein|lo)", r"(?:bhej|la|le aa|aa) ?(?:do|dijiye|dena|o|jao|jaiye|jana)", r"bhejo", r"bhejiye", r"aa ?jao", r"yahi", r"wahi", r"ko", r"ke", r"liye", r"pe", r"hi", r"ye", r"yeh", r"woh?", r"mujhe", r"sab", r"h(?:ai|ain|e)", r"ghar pe (?:rahunga|rahungi|hu|hoon|hun)",
    r"(?:बुक|डिलीवर|डिलीवरी|कन्फर्म) (?:कर|करो|करें)(?: (?:दो|दीजिए|दें))?", r"(?:भेज|ला|ले आ|आ) ?(?:दो|दीजिए|दीजिये|दें|देना|ओ|जाओ|जाइए)", r"भेजो", r"भेजिए", r"आइए", r"जी", r"को", r"में", r"के", r"लिए", r"यह", r"वही", r"ये", r"सब", r"मुझे", r"मैडम", r"घर पर (?:रहूंगा|रहूंगी|हूं)",
    r"அனுப்பு\S*", r"அனுப்பலாம்", r"கொண்டு வா\S*", r"வாங்க", r"வரலாம்", r"பதிவு", r"பண்ண\S*", r"செய்ய\S*", r"செய்து", r"அது", r"இது", r"அந்த", r"சார்", r"அண்ணா", r"மேடம்", r"anupp?unga\w*", r"pannunga\w*", r"panni\w*", r"vaanga", r"dhan", r"than", r"sir", r"anna", r"adhu", r"ok",
    r"(?:the )?(?:right|correct) one", r"changes?d? it", r"delivered?", r"you(?:'re|r| are)", r"i'?m sure", r"for sure", r"thing", r"alright", r"all right", r"ok+a*y*", r"okey", r"dokey", r"100", r"%", r"can take it", r"will collect it", r"(?:someone|somebody|my \w+) will be (?:home|there)", r"was", r"were", r"has been", r"now correct", r"both", r"there", r"here", r"put", r"use(?: (?:it|this|that))?", r"note(?: it| this)?(?: down)?", r"matches", r"written correctly", r"i think so", r"by me", r"from my side", r"understood", r"got it",
    r"bhejwa do", r"bhijwa do", r"le aana", r"kar ?dena", r"rahega", r"rahunga", r"rahungi", r"time", r"likh(?:a|o|e|i)", r"likh (?:lo|do|lijiye)", r"note kar(?:o| lo| lijiye)", r"daal do", r"yahan", r"yaha", r"bhej\w*", r"hoga", r"hogi", r"hain", r"tha", r"mere?", r"hamara", r"apka", r"aapne", r"diya", r"poori", r"bol(?:a|i) (?:hai|tha)", r"bilkul", r"ek ?dam", r"samajh gaya", r"jaisa", r"waisa", r"waise", r"hi hai", r"isi", r"isko", r"ise", r"is", r"us", r"par", r"pr",
    r"ले आ(?:इए|ना)", r"रहेगा", r"रहूंगा", r"रहूंगी", r"हो जाएगा", r"मेरा", r"मेरे", r"मेरी", r"हमारा", r"इसी", r"इस", r"नोट", r"लिख(?:ा|ो| लो| लीजिए| दीजिए)", r"डाल दो", r"पूरा", r"घर", r"यहीं", r"यहां", r"थैंक यू", r"थैंक्स", r"आपने", r"भी", r"दीजिए", r"दो", r"राइट", r"करेक्ट", r"यस",
    r"அதான்", r"புக்", r"போதும்", r"வசதி", r"இருக்கும்", r"அனுப்பவும்", r"என்", r"என்னோட", r"எங்க", r"எழுதி", r"நோட்", r"இங்க", r"தேங்க்ஸ்", r"யெஸ்", r"ரைட்", r"குறித்து", r"வெச்சு", r"முழு", r"பரவாயில்ல", r"ஆகட்டும்", r"மட்டும்",
    r"athu", r"adhan", r"athan", r"anupidunga", r"anuppidunga", r"kondu", r"en", r"ennoda", r"podhum", r"vechukonga", 
    r"kindly", r"final(?:ised|ized|ise|ize)?", r"proceed", r"super", r"nice", r"cool", r"deal", r"true", r"exact(?:ly)?", r"totally", r"noted", r"everything", r"every ?thing", r"details?", r"info(?:rmation)?", r"let'?s", r"lets", r"lock", r"would be", r"will be", r"be", r"am sure", r"am ok(?:ay)?", r"so", r"very", r"just", r"also", r"only", r"are", r"as", r"you (?:may|can|could)", r"100 ?%?", r"the needful", r"one", r"for it", r"am", r"i (?:do|want|need)(?: (?:it|that|this|the parcel|my parcel|the order|my order))?", r"i'?ll take it", r"will take it", r"take it", r"i will pay(?: online)?", r"we", r"a",
    r"karo", r"kare?n", r"karna", r"kijiye(?:ga)?", r"kariye", r"karwa do", r"kara do", r"karwa dijiye", r"laga do", r"bana do", r"rakho", r"rakh do", r"ekdum", r"bas", r"wahi", r"vahi", r"yehi", r"ab", r"aap", r"aapka", r"apna", r"ka", r"ki", r"se", r"hum", r"main", r"ha", r"didi", r"uncle", r"aunty", r"beta", r"dada", r"final hai", r"poora", r"pura", r"likha hai", r"lena hai", r"le (?:lunga|lungi|lenge)", r"chahiye", r"mil jaunga", r"mil jaungi",
    r"करो", r"करें", r"कीजिए", r"करिए", r"करना", r"करवा (?:दो|दीजिए)", r"एकदम", r"बस", r"फाइनल", r"कन्फर्म", r"बुक", r"है", r"हैं", r"हो", r"आप", r"मैं", r"अब", r"और", r"तो", r"का", r"की", r"से", r"सब कुछ", r"चाहिए", r"दीदी", r"अंकल", r"ले (?:लूंगा|लूंगी|लेंगे)", r"भेज दीजिएगा", r"आ जाइएगा",
    r"எல்லா", r"அப்படியே", r"தான்", r"கரெக்ட்", r"இதே", r"அதுவே", r"ரொம்ப", r"நல்ல", r"நன்று", r"குடுங்க", r"கொடுங்க", r"போடு", r"போட", r"விடுங்க", r"ஃபைனல்", r"கன்ஃபார்ம்", r"வேணும்", r"வேண்டும்", r"வந்து", r"நான்", r"எனக்கு", r"அண்ணே", r"தம்பி", r"அக்கா", r"நீங்க", r"இருக்க", r"உள்ள", 
    r"nga", r"da", r"ma", r"pa", r"thambi", r"akka", r"ellam", r"adhe", r"athe", r"ithu", r"idhu", r"super", r"romba", r"nalla", r"podunga", r"kudunga", r"venum", r"vandhudunga", r"varalam", r"irukku", r"iruku", r"correct(?:u|ah|aa)?",
    r"jaldi(?: se)?", r"soon", r"quick(?:ly)?", r"fast", r"asap", r"जल्दी(?: से)?", r"சீக்கிர", r"seekk?iram\w*", r"cor+e?ct", r"crct\w*", r"cor+ect\w*", r"r[iy]te?", r"tq", r"tks", r"th[na]?x", r"tnx", r"mam", r"dude", r"mate", r"man", r"spot on", r"you got it", r"fixed", r"finally", r"right", r"too", r"actually", r"well", r"um+", r"please?", r"plea?se?", r"plzz*", r"hua", r"gaya", r"ho gaya", r"हो गया", r"thats?",
)  # fmt: skip
# "Now" is a wish for today ("right now please"), unless it says the details are now right.
_WANTS_NOW = words(
    r"right now(?! (?:it|that|all))", r"(?<!correct\x20)(?<!fine\x20)(?<!good\x20)(?<!perfect\x20)now(?! (?:it|that|thats|this|all|correct|right|ok|okay|fine|good|perfect|done))",
    r"abhi(?! (?:sahi|theek|thik|ok|correct))", r"अभी(?! (?:सही|ठीक))", r"(?!(?:இப்போ|இப்ப)\S* (?:சரி|ஓகே|கரெக்ட்|correct|ok))(?:இப்போ|இப்ப)", r"ippo(?! (?:correct|sari|seri|ok))",
)  # fmt: skip
# Words that go with a yes to one question only: "yes, return" must never book a delivery.
_YES_TO: dict[tuple[str, ...], re.Pattern[str]] = {
    ("rto",): words(
        r"(?:return|send|take|cancel)(?:ed|ing)?(?: (?:it|this|that|the|my|order|parcel|package))*(?: back)?", r"back", r"return (?:kar|kr|karo|karna)\w*", r"(?:wapas|vapas|vapis|wapis)", r"(?:le|lo) ?(?:jao|jaiye|jaao|lo)", r"cancel", r"refuse", r"pick ?up", r"collect", r"reverse", r"no need",
        r"रिटर्न", r"वापस", r"वापिस", r"कैंसिल", r"ले ?(?:जाओ|जाइए|लो)", r"ரிட்டர்ன்", r"திரும்ப", r"திருப்பி", r"எடுத்து", r"கேன்சல்", r"thiruppi", r"thirumba", r"eduthu\w*", r"edukk?onga",
    ),
    ("address_update",): words(
        r"new (?:address|one|details?)", r"update(?:d)?", r"save(?:d)?", r"saving", r"pin ?code", r"pin", r"landmark", r"house", r"number", r"no", r"nay[ae] (?:address|pata|wala)", r"pata", r"naya", r"update", r"नया(?: पता)?", r"नए", r"सेव", r"अपडेट", r"पते", r"पता", r"पिनकोड", r"लैंडमार्क", r"एड्रेस", r"புது", r"புதிய", r"அட்ரஸ்", r"முகவரி", r"பின்கோடு", r"சேவ்", r"சேமி", r"அப்டேட்", r"வீடு", r"வீட்டு", r"pudhu", r"puthu", r"veedu", r"save", r"written", r"வைங்க", r"address", r"(?:my |the |full |correct |right )+address", r"note(?: it)?(?: down)?", r"घर का", r"वाला", r"wala", r"wali",
    ),
    ("prepaid",): words(r"the link", r"link", r"लिंक", r"லிங்க்", r"online", r"pay(?:ment)?", r"upi"),
    ("prepaid", "address_update"): words(
        r"மாத்த", r"மாத்தி", r"மாத்து", r"maath?[iu]\w*", r"switch(?: it)?", r"convert(?: it)?", r"to online",
    ),
}  # fmt: skip
# Words nobody uses for "ok" or "good": they always mean yes.
_PLAIN_YES = words(
    r"y+e+s+", r"yep", r"yup", r"yeah?", r"ha+n*", r"ha+n ?ji", r"ji ha+n?", r"bilkul", r"हां", r"हा", r"जी हां", r"बिल्कुल", r"ஆம்", r"ஆமா", r"a+ma+m?", r"a+ma+nga",
)  # fmt: skip
_CORRECT = words(
    r"correct", r"right", r"perfect", r"confirm(?:ed)?", r"sahi", r"theek", r"thik", r"pakka", r"सही", r"ठीक", r"पक्का", r"சரி", r"கரெக்ட்", r"உறுதி", r"sari", r"seri",
)  # fmt: skip
# A doubt, a question, a condition or a new wish: never a clear yes, whatever is beside it.
_DOUBT = words(
    r"if", r"unless", r"until", r"till", r"when", r"who", r"what", r"why", r"how", r"which", r"where", r"later", r"think\w*", r"see", r"check\w*", r"ask\w*", r"tell", r"call\w*", r"phone", r"ring", r"before", r"after", r"not", r"\w+n't", r"cant", r"wont", r"dont", r"never", r"other", r"another", r"different", r"else", r"office", r"work", r"neighbou?r\w*", r"guard", r"security", r"gate", r"shop", r"cancel\w*", r"return\w*", r"moved", r"shifted", r"changed?", r"out", r"away", r"busy", r"maybe", r"first", r"address", r"discount", r"free", r"refund",
    r"agar", r"kaun\w*", r"kya", r"kab", r"kaise", r"kahan?", r"kitn\w*", r"kyu\w*", r"bol\w*", r"bata\w*", r"baad", r"bad", r"pehle", r"soch\w*", r"dekh\w*", r"puch\w*", r"padosi", r"dukaan", r"bahar", r"shayad", r"wapas", r"dusr\w*",
    r"अगर", r"कौन\S*", r"क्या", r"कब", r"कैसे", r"कहां", r"कितन\S*", r"क्यों", r"बोल\S*", r"बता\S*", r"बाद", r"पहले", r"सोच\S*", r"देख\S*", r"पूछ\S*", r"कॉल", r"फोन", r"ऑफिस", r"पड़ोसी", r"गार्ड", r"बाहर", r"शायद", r"वापस", r"दूसर\S*",
    r"யார்", r"என்ன", r"எப்ப", r"எப்படி", r"எங்கே", r"எவ்வளவு", r"ஏன்", r"சொல்", r"அப்புறம்", r"பிறகு", r"முன்னா", r"யோசி", r"பாக்க", r"பார்க்க", r"கேட்", r"கால்", r"போன்", r"ஆபீஸ்", r"பக்கத்து", r"வெளிய", r"திருப்பி", r"திரும்ப", r"வேற",
    r"yaar\w*", r"enna", r"epp?o\w*", r"epp?adi", r"enga", r"evlo", r"yen", r"sol\w*", r"appu?ram", r"apparam", r"munnadi", r"yosi\w*", r"paak\w*", r"paar\w*", r"kekk?\w*", r"veliya", r"vera", r"pakkath\w*",
)  # fmt: skip
_SPLIT = re.compile(r"[\s,.;:!\u0964_-]+")
_NO_EMOJI = re.compile("[\U0001f44e\u274c\U0001f914\u2753\U0001f621\U0001f620]")
_NO = words(
    r"no+", r"nope", r"nah+", r"not? (?:correct|right|ok|okay|this|that)", r"wrong", r"incorrect", r"nahi+n?", r"nhi", r"nai", r"na", r"galat", r"change", r"badal\w*", r"wait", r"^\W*n\W*$", r"ruko", r"mat(?: \w+)?",
    r"नहीं", r"ना", r"गलत", r"बदल\S*", r"मत", r"रुको", r"இல்ல", r"தப்பு", r"தவறு", r"மாற்ற", r"illai?",
)  # fmt: skip
_THANKS = words(r"thank(?:s|you| you| u)?(?: \w+){0,3}", r"thn?x", r"ty", r"dhanyava?a?d", r"shukriya", r"धन्यवाद", r"शुक्रिया", r"நன்றி", r"nandri")  # fmt: skip
_GREETING = words(r"good (?:morning|afternoon|evening|night|day)", r"शुभ (?:प्रभात|संध्या|रात्रि)", r"காலை வணக்கம்", r"மாலை வணக்கம்", r"happy \w+")  # fmt: skip
_FILLER = words(
    r"भाई", r"भैया", r"बेटा", r"अब", r"यही", r"लिखा", r"पता", r"सर", r"मैडम", r"உள்ளது", r"இருக்கு", r"தான்", r"இப்போ", r"இப்ப", r"ippo", r"ab", r"abhi", r"likha", r"address", r"its", r"book",
    r"hi+", r"hello+", r"hey+", r"namaste", r"please", r"pls", r"plz", r"sir", r"madam", r"mam", r"bhai\w*", r"bro", r"ji", r"it", r"is", r"that", r"this", r"the", r"hai", r"h", r"he", r"है", r"एकदम", r"done", r"now", r"mera", r"all", r"நீங்க\S*", r"ங்க", r"vanakkam", r"வணக்கம்", r"नमस्ते", r"go", r"with", r"yaar", r"boss", r"to", r"do", r"i",
)  # fmt: skip

# ---------------------------------------------------------------- days and times
_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "ten": 10, "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "das": 10, "couple of": 2,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "सात": 7, "दस": 10, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "மூணு": 3, "நான்கு": 4, "நாலு": 4, "ஐந்து": 5, "அஞ்சு": 5, "ஏழு": 7, "பத்து": 10,
}  # fmt: skip
_N = r"(\d{1,3}|" + "|".join(norm(k) for k in _NUM) + ")"
_IN_DAYS = re.compile(
    rf"(?<!\w)(?:in|after|within)\s+(?:a\s+)?{_N}\s*days?|(?<!\w){_N}\s*days?\s*(?:later|from (?:now|today)|baad|after|time)"
    rf"|(?<!\w){_N}\s*din\s*(?:baad|bad|ke baad|mein|me|k baad)|{_N}\s*दिन\s*(?:बाद|में|के बाद)|{_N}\s*(?:நாள்|நாட்கள்|நாளில்|நாளைக்கு)\s*(?:கழித்து|கழிச்சு|பிறகு|அப்புறம்)"
)
# "In 3 hours", "3 ghante baad", "half an hour": counted from now, never read as 3 o'clock.
_HOUR_WORDS = {
    0.5: "half an|half|aadhe|adhe|aadha|आधे|आधा|அரை|arai", 1: "an|a|one|ek|एक|ஒரு|oru", 2: "a couple of|couple of|two|do|दो|இரண்டு|ரெண்டு|rendu",
    3: "a few|few|some|three|teen|तीन|மூன்று|மூணு|moonu", 4: "four|chaa?r|चार|நான்கு|நாலு|naalu", 5: "five|paa?nch|पांच|ஐந்து|அஞ்சு|anju", 6: "six|chhe|che|छह|ஆறு|aaru",
}  # fmt: skip
_COUNT = r"(?P<n{0}>\d{{1,3}}(?:\.\d)?|" + "|".join(w for w in _HOUR_WORDS.values()) + ")"
_SPAN = r"(?P<u{0}>hours?|hrs?|ghan?t[ae]|घंटे|घंटा|घण्टे|மணி\s*நேர[\u0b80-\u0bff]*|mani\s*nera\w*|minutes?|mins?|मिनट|நிமிட[\u0b80-\u0bff]*)"
_IN_HOURS = re.compile(
    r"(?<!\w)(?:in|after|within)\s+(?:about\s+|around\s+|another\s+|the next\s+|next\s+|like\s+)?" + _COUNT.format(1) + r"\s*" + _SPAN.format(1) + r"(?!\w)"
    r"|(?<![\w:])" + _COUNT.format(2) + r"\s*" + _SPAN.format(2) + r"\s*(?:later|from now|(?:ke\s+)?baad|mein|me|में|(?:के\s+)?बाद|கழித்து|கழிச்சு|பிறகு|அப்புறம்|la|kazhichu|kalichu|appuram)(?![\w\u0900-\u0dff])"
    r"|(?<!\w)" + _COUNT.format(3) + r"\s*(?P<u3>மணி\s*நேரத்(?:தில்|துல)[\u0b80-\u0bff]*)"
)  # fmt: skip
_LATER = words(  # no day or time at all: ask them for one
    r"later(?: on)?", r"(?:some|an) ?other time", r"after (?:some ?time|a while)", r"in a (?:while|bit)", r"baad (?:mein|me|mai)", r"thodi der (?:baad|mein|me|ke baad)", r"बाद में", r"थोड़ी देर(?: में| बाद)?",
    r"(?:be|come|deliver(?:ed)?|it|little|bit|any|get it|send(?: it)?) (?:earlier|sooner)", r"அப்புறம", r"பிறகு", r"பின்னர", r"கொஞ்ச நேரம்", r"app?ur[au]m\w*", r"pirag[ua]",
)  # fmt: skip
_AWAY = words(  # not there on the day we offered, and no other day named
    r"(?:i'?m|i am|i'?ll be|i will be|we are|we'?re|we will be|am|will be) (?:out|away|travell?ing|not (?:home|at home|in town|available|there))(?! for)(?: of (?:town|station|city|the city|country))?", r"out of (?:town|station)",
    r"bahar (?:gaya|gayi|gaye|hu|hoon|hun|rahunga|rahungi|ja raha|ja rahi|jaa raha)(?: (?:hu|hoon|hun|hai))?", r"(?:gaon|native) (?:gaya|gayi|gaye|aaya|aayi|me|mein)(?: (?:hu|hoon|hun|hai))?",
    r"(?:शहर से )?बाहर (?:गया|गई|हूं|रहूंगा|रहूंगी|जा रहा|जा रही)(?: हूं)?", r"ஊர(?:ுக்கு போ|ில் இல்ல|ுல இல்ல)", r"oo?r(?:la|ukku|uku) (?:illa|poi\w*|poren)",
)  # fmt: skip
_DONT_KNOW = words(r"(?:mujhe )?pata (?:nahi|nahin|nhi)(?: hai| h)?\W*$")  # not about the address
_SOON = words(  # the first day we can: today
    r"asap", r"(?:as )?soon as (?:possible|you can)", r"at the earliest", r"earliest", r"^\W*(?:please |pls |just |right )?now(?: please| pls| itself)?\W*$", r"jaldi se jaldi", r"jitn[ia] jaldi(?: \w+){0,3}",
    r"^\W*(?:please |pls )?jaldi (?:se )?(?:bhej\w*|deliver\w*|aao|aa jao|le aao|la do|karo|kar do|kardo)(?: (?:do|dijiye|na|karo|please))?\W*$", r"जितनी जल्दी(?: हो सके)?", r"जल्दी से जल्दी", r"जल्दी (?:भेज|आ|ला|डिलीवर)\S*",
    r"சீக்கிர\S* (?:அனுப்பு|வா|குடு|கொடு|கொண்டு|டெலிவரி)", r"se+k+ira?m\w* (?:anupp?u\w*|vaa?nga|kudunga|kondu\w*)",
)  # fmt: skip
_BYE = words(r"(?:see|talk|catch|speak)(?: to)?(?: (?:you|u|ya))? later")
_DAY_WORDS: list[tuple[re.Pattern[str], int]] = [
    (words(r"next month", r"agle mahine", r"अगले महीने", r"அடுத்த மாதம்"), 30),
    (
        words(
            r"next week(?!\s*end)",
            r"agle h[au]f+te",
            r"after (?:a|one|1) week",
            r"ek h[au]f+te (?:baad|ke baad)",
            r"अगले हफ्ते",
            r"अगले सप्ताह",
            r"எக்ஸ்ட் வீக்",
            r"அடுத்த வாரம்",
        ),
        7,
    ),
    (
        words(
            r"nala+n+[ai]*i?k+u\w*",
            r"(?<!any\x20)(?<!every\x20)day aft\w*(?! ?\d)(?! (?:the|my|our|his|her|your|that|a) ) ?(?:tomorrow|tommorow|tomorow|tmrw|tmr|tom|tmrow|2morrow)?",
            r"dayafter\w*",
            r"overmorrow",
            r"par+so+n?",
            r"prso+n?",
            r"परसों?",
            r"நாளை ?மறுநாள்",
            r"நாளைக்கு மறுநாள்",
            r"நாளை மறு நாள்",
            r"நாளன்னைக்கு",
            r"நாளன்னிக்கு",
            r"naalai ?marunaa?l\w*",
            r"nalanaiku",
            r"naa?la+n+(?:ai|a|i)?k+[iu]\w*",
            r"நாளான்னைக்கு",
            r"நாளைக்கழிச்சு",
            r"(?:naa?laikk?u|naa?lai|nalaikk?u) (?:adutha|maru) ?naal\w*",
            r"நாளைக்கு (?:அடுத்த|மறு) ?நாள்",
            r"(?:naa?la|naa?lai) ?maru ?naal\w*",
            r"(?:rendu|2) naal (?:kal[iy]\w*|kazh?i\w*|apparam)",
        ),
        2,
    ),
    (
        words(
            r"to?m+or+ow",
            r"2mor+ow?",
            r"tom+or+ow?",
            r"tommorow",
            r"tomorow",
            r"tmrw?",
            r"tmrow",
            r"tmmrw",
            r"tomo",
            r"2mor+ow",
            r"2mrw",
            r"kal",
            r"kl",
            r"next day",
            r"to?m+a?r+a?ow",
            r"2moro",
            r"tomm?or?row?",
            r"tmo?rrow",
            r"na+li?kk?u",
            r"कल",
            r"நாளை",
            r"நாளைக்",
            r"na+la[iy](?:ku|kku)?",
        ),
        1,
    ),
    (words(r"nar+so+n?", r"नरसों"), 3),
    (
        words(
            r"today",
            r"todays?",
            r"2day",
            r"tonight",
            r"tdy",
            r"tody",
            r"toda",
            r"aaj",
            r"aj",
            r"आज",
            r"இன்று",
            r"இன்னைக்",
            r"இன்னிக்",
            r"இன்றே",
            r"in+[ai]i?k+[iu]",
            r"innaiku",
            r"innikku",
        ),
        0,
    ),
]
# "Right now" is a wish for today only when they ask for something: not in "I'm busy right now".
_NOW = words(
    r"right now", r"immediately", r"abhi", r"अभी", r"at the moment", r"ippo(?:ve)?", r"இப்போ|இப்ப"
)
_ASKS_NOW = words(
    r"deliver\w*", r"send", r"bring", r"come", r"resend", r"re-?schedule", r"(?:can|could|will|please|pls) (?:you|do)", r"(?:want|need) (?:it|this|my|the)", r"(?:i'?m|i am|we are|am) (?:at |in )?(?:home|here|free|available)",
    r"bhej\w*", r"bhijwa\w*", r"aa ?(?:jao|jana|jaiye|jaao)", r"aana", r"aao", r"aaiye", r"la ?(?:do|dijiye|dena)", r"le ?aao", r"chahiye", r"chaiye", r"ghar (?:pe|par|me|mein) (?:hi )?(?:hu|hoon|hun|hai|hain)", r"free (?:hu|hoon|hun)",
    r"भेज\S*", r"आ (?:जाओ|जाइए|जाना)", r"आओ", r"आइए", r"ला (?:दो|दीजिए)", r"चाहिए", r"घर (?:पर|पे) (?:ही )?(?:हूं|हैं)", r"डिलीवर\S*", r"அனுப்பு", r"வாங்க", r"கொண்டு வா", r"வேணும்", r"வேண்டும்", r"வீட்\S+ (?:தான் )?இருக்", r"anupp?u\w*", r"vaa?nga", r"kondu\w*", r"venum", r"veetla (?:dhan )?iruk\w+",
)  # fmt: skip
_CANT_NOW = words(
    r"(?:not|no|don'?t|dont|can'?t|cannot|won'?t|isn'?t|haven'?t)", r"busy", r"(?:in|at) (?:a |the |my )?(?:meeting|class|office|work|school|college|hospital)", r"driving", r"sleeping", r"travell?ing", r"outside", r"out", r"away",
    r"nahi+n?", r"nhi", r"mat", r"bahar", r"(?:office|meeting|kaam|class) (?:me|mein|pe|par)", r"नहीं", r"मत", r"बाहर", r"व्यस्त", r"बिजी", r"(?:ऑफिस|मीटिंग|काम) (?:में|पर)", r"இல்ல", r"வேண்டாம்", r"வேணாம்", r"முடியாது", r"பிஸி", r"வெளிய", r"illa\w*", r"vendam", r"venam", r"mudiya\w*", r"veliya",
)  # fmt: skip
_BUSY = words(
    r"(?:i'?m|i am|am|we are) (?:very |so |a bit |little |quite |still )?(?:busy|occupied|driving|in (?:a |the )?(?:meeting|class))", r"^\W*(?:very )?busy\W*$", r"busy (?:hu|hoon|hun)", r"(?:meeting|class) (?:me|mein) (?:hu|hoon|hun)", r"(?:व्यस्त|बिजी|मीटिंग में) (?:हूं|हूँ)", r"பிஸியா", r"(?:busy ?(?:ya|yaa|ah)?|meeting ?la) (?:iruk\w+)",
)  # fmt: skip  # fmt: skip
_WEEKDAYS = [
    (r"mon(?:day)?", r"monda?y?", r"som[vw]aa?r", "सोमवार", "திங்கள்", "திங்கட்கிழமை", "திங்கக்கிழமை", r"thing[ak]\w*(?: ?k[ie](?:zh|l)a?mai)?"), (r"tue(?:s|sday)?", r"tues?da?y", r"tusday", r"mangal[vw]aa?r", r"mangal ko", "मंगलवार", "செவ்வாய்", r"sevv?ai\w*(?: ?k[ie](?:zh|l)a?mai)?"),
    (r"wed(?:nesday)?", r"wedn?e?sda?y", r"wensday", r"budh[vw]aa?r", r"budh ko", "बुधवार", "புதன்", r"budhan(?: ?k[ie](?:zh|l)a?mai)?", r"pudhan(?: ?k[ie](?:zh|l)a?mai)?"), (r"thu(?:rs?|rsday)?", r"thr?u?r?sda?y", r"guru[vw]aa?r", r"veer[vw]aa?r", r"b[ir]+ih?aspati(?:[vw]aa?r)?", "गुरुवार", "बृहस्पतिवार", "वीरवार", "வியாழ", r"viya[zl]h?[ae]n(?: ?k[ie](?:zh|l)a?mai)?"),
    (r"fri(?:day)?", r"fri?da?y", r"firday", r"shukr?a?[vw]aa?r", r"jumm?[ae](?: ko| ke din)?", "शुक्रवार", "जुम्मे", "வெள்ளி", r"vell?i(?: ?k[ie](?:zh|l)a?mai)?"), (r"sat(?:urday)?", r"sat[eu]?r?da?y", r"shani[vw]aa?r", r"shanichar", "शनिवार", "शनिचर", "சனி", r"sani(?: ?k[ie](?:zh|l)a?mai)?"), (r"sun(?:day)?", r"ravi[vw]aa?r", r"it[vw]aa?r", "रविवार", "इतवार", "ஞாயிறு", "ஞாயிற்று", "ஞாயித்து", r"n[yj]a+yi[rt]\w*(?: ?k[ie](?:zh|l)a?mai)?"),
]  # fmt: skip
_WEEKEND = words(r"weekends?", r"week end")
_WEEKDAY_RE = [words(*names) for names in _WEEKDAYS]
_MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
# Whole month names only: "10 Marine Lines" is not 10 March.
_MONTH = (
    r"(jan(?:uary)?|feb(?:r?uary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])"
)
_DATE_WORD = re.compile(
    r"(?<!\d)(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?"
    + _MONTH
    + r"|(?<!\w)"
    + _MONTH
    + r"\s+(\d{1,2})(?!\d)"
)
_DATE_NUM = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])")
_NO_DATE = r"(?!\s*(?:floor|flr|cross|main|street|st|road|rd|lane|block|stage|phase|manzil|man?jil|maa?la|avenue|ave|sector|gali|galli|gate|house|flat|मंजिल|माला|मंज़िल|மாடி|தளம்|maadi|building|tower|wing)(?!\w))"
_DATE_TH = re.compile(
    r"(?<![\d/])(\d{1,2})\s*(?:st|nd|rd|th|tarikh|tareekh|तारीख|தேதி|thedhi|thethi)(?!\w)"
    + _NO_DATE
    + r"|(?<![\d/:.])(1[3-9]|2\d|3[01])\s*(?:ko|ki|को|की)(?=\s*(?:$|[,.]|\w*\s*(?:subah|sha+m|dopahar|raat|bhej|aana|aao|aa|सुबह|शाम|दोपहर|भेज|आ)))"
)

_DATE_SLOT = re.compile(
    r"(?<![\d:/.-])(1[3-9]|2\d|3[01])\s+(?:morn|after|even|night|subah|dopahar|sha+m|सुबह|दोपहर|शाम|காலை|மதிய|மாலை)"
)
_SLOT_WORDS: list[tuple[re.Pattern[str], Slot]] = [
    (words(r"before (?:noon|lunch|12(?! ?pm))", r"b4 (?:noon|12|lunch)"), "morning"),
    (words(r"before (?:it (?:gets|is|goes) )?dark", r"before (?:the )?(?:evening|sun ?set)", r"sha+m (?:se|ke|hone se) (?:pehle|pahle)", r"शाम (?:से|के|होने से) पहले", r"early afternoon"), "afternoon"),
    (words(r"early evening", r"late afternoon"), "evening"),
    (words(r"(?:after|once|when|gets?|getting|goes|is|turns?|till|until) (?:(?:it|it's|it is|gets?|getting|goes|is) )*dark", r"dark (?:outside|ho)", r"(?:the )?sun (?:sets?|goes down|has set|has gone down|is down|down)", r"(?:at|by|after|around|near|till|until|during|post) (?:the )?sun ?set(?: time)?", r"sun ?set (?:time|ke|ko|par|pe)", r"(?:lamps?|street ?lights?) (?:are |come |get )?(?:lit|on)", r"after (?:my |the )?(?:duty|shift)(?: (?:ends|is over|gets over))?", r"andhera", r"andhere (?:me|mein|ke)", r"(?:suraj|sooraj|surya) (?:ke )?(?:dhal|dub|doob|dhul)\w*", r"(?:duty|kaam|office) se (?:laut|aa|wapas|vapas|ghar)\w*(?: \w+){0,2} (?:baad|bad)", r"(?:अंधेरा|अंधेरे)", r"(?:सूरज|सूर्य) (?:के )?(?:ढल|डूब|अस्त)\S*", r"(?:ड्यूटी|काम|ऑफिस|दफ्तर) से (?:लौट|आ|वापस|घर)\S*(?: \S+){0,2} बाद", r"இருட்ட", r"இருட்டி", r"இருட்டு", r"(?:சூரியன்|சூரிய) (?:மறை|அஸ்தம|இறங்)", r"iruttu", r"irutt?[ia]\w*", r"(?:suriyan|sooriyan) (?:marai|marain|erang)\w*"), "evening"),
    (words(r"(?:the )?sun(?: is|'s)? (?:right |directly )?(?:overhead|high|on top|above)(?: \w+)?", r"mid ?day", r"(?:suraj|sooraj) (?:bilkul )?(?:sir|sar)(?: (?:ke upar|par|pe))?", r"(?:sir|sar) (?:ke upar|par|pe) (?:suraj|sooraj)", r"(?:सूरज|सूर्य) (?:बिल्कुल )?(?:सिर|सर)(?: (?:के ऊपर|पर|पे))?", r"(?:सिर|सर) (?:के ऊपर|पर) (?:सूरज|सूर्य)", r"(?:சூரியன்|வெயில்) (?:உச்சி|தலைக்கு|தலை)", r"உச்சி (?:வெயில்|நேரம்|வேளை|வெய்யில்)", r"சாப்பாட்டு (?:நேரம்|டைம்|வேளை)", r"uchi (?:veyil|neram|vela)\w*"), "afternoon"),
    (words(r"(?:the )?sun (?:rises?|comes up|is up|has risen|up)(?! \w*(?:apart|height|tower|build|resid|villa|enclave|nagar|colony|complex))", r"(?:at|by|after|around|till|until|during|post|before) (?:the )?sun ?rise(?! (?:apart|height|tower|build|resid|villa|enclave|nagar|colony|complex)\w*)", r"day ?break", r"(?:at|by|after|around|before) dawn", r"break ?fast", r"(?:suraj|sooraj|surya) (?:ke )?(?:nikal|ug|uug)\w*", r"(?:nashta|naashta|nasta|nashte|naashte)", r"(?:सूरज|सूर्य) (?:के )?(?:निकल|उग|उदय)\S*", r"(?:नाश्ता|नाश्ते)", r"(?:சூரியன்|சூரிய) (?:உதி|உதய|வந்த|வரும்)", r"விடிஞ்ச", r"விடிய", r"(?:டிபன்|டிஃபன்)", r"tiff?in", r"(?:suriyan|sooriyan) (?:udhi|uthi)\w*", r"vidinj\w*"), "morning"),
    (words(r"after dinner", r"(?:dinner|raat|night)(?: \w+){0,3} (?:baad|bad)", r"रात (?:का|के|को)(?: \S+){0,2} बाद"), "evening"),
    (words(r"(?:second|2nd|latter) half", r"dop[aeh]+r", r"(?:lunch|kha+na|khane|khana khane) (?:ke|k|karne ke) (?:baad|bad)", r"(?:खाना )?खाने के बाद", r"लंच के बाद", r"(?:சாப்பாட்டுக்கு|சாப்பிட்ட|சாப்பாடு)\S* (?:அப்புறம்|பிறகு|பின்)", r"sa+p+[ao]*[dt]+u?(?:ku|ku?ku)? (?:app?[ua]r[au]m|piragu)", r"(?:after|post) lunch", r"before (?:evening|sunset)", r"after ?noon\w*", r"aftern?oo?n", r"aftrnoon", r"noon", r"dopah?[ae]r", r"dopehar", r"dophar", r"dupahar", r"duphar", r"lunch ?time", r"दोपहर", r"दुपहर", r"மதிய", r"மத்தியான", r"பிற்பகல்", r"madh?iyam", r"ma[dt]h?i?y[ae]+m\w*", r"ma[dt]h?y[ae]+n[ae]+m\w*", r"aftr?n?oon", r"aft"), "afternoon"),
    (words(r"(?:first|1st) half", r"morn\w*", r"subha", r"mornings?", r"mrng", r"mornin", r"mng", r"early(?! (?:evening|afternoon|dinner|sleep))(?<!sleep\x20early)", r"before (?:noon|lunch|12)", r"b4 (?:noon|12|lunch)", r"முற்பகல்", r"kaa?thaa?la\w*", r"sbh", r"forenoon", r"subah?", r"subeh", r"savere", r"sawere", r"सुबह", r"सवेरे", r"காலை", r"காலையில", r"kaa?lai\w*"), "morning"),
    (words(r"to ?night", r"(?:end of (?:the )?day|eod)", r"office (?:se )?(?:\w+ ){0,2}(?:ke|k) (?:baad|bad)", r"ऑफिस (?:से )?(?:\S+ ){0,2}के बाद", r"(?:ஆபீஸ்|ஆபிஸ்|ஆஃபீஸ்|வேலை)\S* (?:முடிஞ்ச|முடித்த|விட்டு|முடிந்த)", r"(?:office|velai|vela) (?:mudinj\w*|mudich\w*|vittu)", r"ராத்திரி", r"நைட்", r"ra+th?i?ri", r"evenings?", r"evng", r"evening?", r"eve", r"evn?ing", r"nights?", r"late(?! (?:reply|response|answer|message|msg|delivery|ho|mat|na|pann))(?<!too\x20late)(?<!be\x20late)(?<!come\x20late)", r"sandhya", r"संध्या", r"sa+y[ao]?nda?h?a?ra?m\w*", r"sa+y[ao]n?ka+l\w*", r"சாயந்தர", r"evn?in?g", r"evening?s?", r"after (?:work|office)", r"sha+m", r"sham", r"raat", r"office ke baad", r"शाम", r"रात", r"sa+ya+ngaa?lam", r"மாலை", r"சாயங்கால", r"சாயந்திர", r"இரவு", r"ஈவ்னிங்", r"maa?lai\w*"), "evening"),
]  # fmt: skip
_ANYTIME = words(r"any ?time", r"whenever(?= (?:you|u|possible|is (?:ok|fine|convenient)|works|suits)(?!\w)|\W*$)", r"whole day", r"all day", r"any slot", r"kabhi bhi", r"kisi bhi (?:time|samay|waqt)", r"kabhi b", r"पूरे दिन", r"कभी भी", r"किसी भी समय", r"எப்போ வேணா", r"எப்போது வேண்டுமானாலும்", r"எந்த நேர")  # fmt: skip
_CLOCK = re.compile(
    r"(?:(before|by|till|until|se pehle|பதற்கு முன்)\s+)?(?<![\d/])(\d{1,2})(?:[:.]\d{2})?\s*(?:-|to|se|and|से)?\s*(?:\d{1,2}(?:[:.]\d{2})?)?\s*"
    r"(a\.?m\.?|p\.?m\.?|baje|bje|बजे|மணி\S*|mani|o'? ?clock)(?!\w)"
)
_BEFORE_IT = re.compile(
    r"\s*(?:se|ke|से|के)?\s*(?:pehle|pahle|phle|पहले|munnadi|முன்)"
)  # after the time
_CLOCK_RANGE = re.compile(
    r"(?<!\w)(?:between\s+)?(\d{1,2})\s*(?:-|to|and|se)\s*(\d{1,2})(?![\d/]|\s*(?:days?|din|%))"
)
_CLOCK_BARE = re.compile(
    r"(?<!\w)(after|before|by|around|post)\s+(?:like\s+|about\s+|around\s+)?(\d{1,2}|three|four|five|six|seven)(?![\w/]|\s*(?:days?|din|st|nd|rd|th|%|hours?|hrs?|min\w*|weeks?))"
)
# "Tomorrow at 9". Not "at 12 Gandhi Street": nothing but a day or a few small words may follow.
_CLOCK_AT = re.compile(
    r"(?<!\w)(?:at|@)\s*(\d{1,2})(?=\W*$|\s*[,.;]|\s+(?:today|to?m+or+ow|tmrw?|kal|please|pls|then|only|sharp|ish|if|and|but)(?!\w))"
)
_BUSY_TILL = re.compile(
    r"(?<!\w)(?:work|office|busy|college|school|class|meeting|out)(?:\s+\w+){0,2}\s+(?:till|until|til|upto)\s+(\d{1,2})(?![\d/])"
)
_JUST_A_TIME = re.compile(
    r"\W*(?:(?:at|by|around|about|after|say|maybe|like)\s+)?(\d{1,2})(?:[:.]\d{2})?(?:\s*(?:please|pls|ish|sharp|ok))?\W*"
)
_ANY = words(
    r"any(?: (?:time|slot|one|of (?:them|these)))?",
    r"anything",
    r"no preference",
    r"koi bhi",
    r"कोई भी",
    r"எதுவும்",
    r"edhuvum",
    r"ethuvum",
)
_PAST = words(r"tha", r"thi", r"thay", r"waited", r"gaya tha", r"था", r"थी", r"थे", r"yesterday", r"was(?! (?:saying|thinking|wondering|asking|hoping))", r"missed", r"இருந்தேன்")  # fmt: skip
# Two patterns: one with Hindi letters in it gets no English word edges ("thi" in "this").
# "Once the sun has gone down" is a time of day, not Sunday.
_THE_SUN = words(
    r"the sun",
    r"sun(?:'s| is| has| goes| sets| set| rises| comes| overhead)",
    r"sun (?:rise|down|up)",
)
_PAST_START = words(r"(?:\S+ ){0,9}(?:tha|thi)", r"(?:\S+ ){0,9}(?:था|थी|थे)")
_BUT = words(
    r"but", r"lekin", r"par", r"magar", r"instead", r"लेकिन", r"मगर", r"पर", r"ஆனால்", r"ஆனா", r"change", r"badal\w*", r"बदल\S*", r"மாற்ற"
)  # fmt: skip
# "Not in the morning", "subah nahi", "காலையில் வேண்டாம்": a time they name but do not want.
_HARMLESS = words(  # a "no" that rules nothing out, or a question about the times
    r"what time is (?:the )?(?:morning|afternoon|evening)", r"what (?:do you mean by|is) (?:morning|afternoon|evening)",
    r"why (?:not|don'?t (?:you|we)|can'?t (?:you|we))", r"(?:can'?t|won'?t|don'?t|couldn'?t) you", r"(?:no|not an?|not any) (?:problem|issue|issues|worries)", r"(?:don'?t|do not) (?:worry|forget|mind|be late|delay)(?: to)?",
    r"(?:not|don'?t|do not)(?: \w+){0,3} (?:before|until|till)", r"(?:se pehle|tak) (?:nahi|nhi|mat)(?: aana| bhejna)?", r"से पहले (?:नहीं|मत)(?: आना| भेजना)?",
    r"(?:kyu|kyun|kyon) (?:nahi|nhi)", r"(?:nahi|nahin|nhi) (?:to|toh)", r"(?:koi )?(?:baat|problem|dikkat|issue) (?:nahi|nahin|nhi)(?: hai)?", r"क्यों नहीं", r"नहीं तो", r"(?:कोई )?(?:बात|दिक्कत|परेशानी) नहीं(?: है)?", r"problem illai?", r"பிரச்\S* இல்ல",
)  # fmt: skip
_HOUR = r"(\d{1,2}(?:[:.]\d{2})?|three|four|five|six|seven)(?![\w/]|\s*(?:days?|din|st|nd|rd|th|%|hours?|hrs?|min\w*|weeks?))"
_NOT_BEFORE = re.compile(  # "not before 4" = after 4
    rf"(?<!\w)(?:not|no|never|don'?t|do not|can'?t|won'?t|isn'?t)(?:\s+(?!call|phone|ring|message|msg)\w+){{0,4}}?\s+(?:before|until|till|earlier than|sooner than)\s+(?:like\s+|about\s+)?(?={_HOUR}|lunch|noon)"
)
_UNIT = r"(?:\s*(?:a\.?m\.?|p\.?m\.?|baje|bje|बजे|மணி|mani|o'? ?clock))?"
_NOT_BEFORE_IT = re.compile(  # "4 baje se pehle mat aana", "4 மணிக்கு முன்னாடி வேண்டாம்"
    rf"(?<![\d/])(\d{{1,2}}(?:[:.]\d{{2}})?{_UNIT})\s*(?:se|ke|से|के|க்கு|ku|kku)?\s*(?:pehle|pahle|phle|पहले|முன்னாடி|முன்னாலே?|முன்பு?|முன்|munn?a+di|munnaala)"
    r"\s*(?:to\s+|ghar\s+(?:pe|par)\s+)?(?:(?:nahi+n?|nhi|mat|na)(?:\s+(?:aana|bhejna|hu|hoon|rahunga|rahungi|milunga|milungi|aao|bhejo))*|(?:नहीं|मत|ना)(?:\s+(?:आना|भेजना|आओ|भेजो))?|(?:வர\s+|அனுப்ப\s+)?(?:வேண்டாம்|வேணாம்|வராதீங்க|வராதீர்கள்|அனுப்பாதீங்க)|(?:vara\s+|anuppa\s+)?(?:vendam|venam|vendaam|venaam|varadh?ee?nga))(?!\w)"
)
_NOT_NEXT = words(  # about the time that follows
    r"(?:don'?t|dont|do not|never)(?: (?:please|ever))? (?:come|deliver|send|bring|want|do)(?: (?:it|delivery))?", r"(?:leave|skip|forget)(?: (?:out|about))?", r"not", r"no", r"except", r"avoid", r"other than", r"(?:mat|nahi|nahin|nhi) (?:aana|bhejna)", r"(?:मत|नहीं) (?:आना|भेजना)",
)  # fmt: skip
_AT_WORK = words(  # "at work in the morning" rules out the morning, never the whole day
    r"(?:i'?m|i am|i'?ll be|i will be|we are|i have)(?: (?:always|usually|normally|still|mostly))? (?:(?:at|in) )?(?:(?:the|my|a) )?(?:work|office|college|school|class(?:es)?|meetings?)(?! (?:till|until|after|before|by))",
    r"(?:office|kaam|college|school|class|meeting) (?:me|mein|main|pe|par) (?:(?:hota|hoti|hote|rehta|rehti|rehte|rahunga|rahungi) ?(?:hu|hoon|hun|hai|hain)?|hu|hoon|hun)", r"(?:ऑफिस|काम|कॉलेज|स्कूल|मीटिंग) (?:में|मे|पर) (?:(?:रहता|रहती|होता|होती|रहूंगा|रहूंगी)(?: हूं| है)?|हूं)",
    r"(?:office|velai|vela|college)(?: ?(?:la|le|il))? (?:irupp?en|irukk?en)", r"(?:ஆபீஸ்|ஆபிஸ்|ஆஃபீஸ்|வேலை)\S* (?:இருப்பேன்|இருக்கேன்|இருக்கிறேன்)",
)  # fmt: skip
_SKIP = r"(?:(?:ka |ke )?(?:din |liye )?(?:ko )?(?:chh?o[rd]+|skip|rehne) ?(?:do|dijiye|de|dena|kar do|karo|ke|kar))"
_NOT_THEN = words(  # about the time before it, or else the one that follows
    r"(?:no ?body|no ?one)(?: (?:is|will|be|are|at|there|home|available))*", r"(?:not|won'?t|isn'?t|never)(?: (?:be|at|going|to|a|very))* (?:home|available|possible|free|there|good|ok|okay|fine|convenient)(?: for me)?",
    r"(?:can'?t|cannot|won'?t)(?: (?:be|able|to|do|make|take|receive|collect|come|work|it))*", r"(?:doesn'?t|don'?t|does not) (?:suit|work)(?: for)?(?: me| us)?", r"(?:am|i'?m|be) (?:out(?! for)|away|busy|travell?ing)(?: of (?:town|station))?",
    r"(?:bahar|busy) (?:hu|hoon|hun|rahunga|rahungi|rehta hu|rehti hu)", r"(?:बाहर|व्यस्त) (?:हूं|रहूंगा|रहूंगी|रहता हूं|रहती हूं)",
    r"(?:nahi|nahin|nhi|mat)(?: (?:aana|bhejna|hota|hoti|hote|hoga|hai|hain|hu|hoon|rehta|rahunga|rahungi|rahega|chahiye|chalega|ho|payega|ghar|pe))*", r"(?:नहीं|मत)(?: (?:आना|भेजना|होता|होती|होते|होगा|है|हैं|हूं|रहता|रहूंगा|रहूंगी|रहेगा|चाहिए|चलेगा|हो|पाएगा))*",
    r"(?:vara |anuppa |irukka )?(?:vendam|vendaam|venam|venaam|illai?|mudiyadh?u|mudiyathu|maatt?\w+|varaa?dh?ee?nga)", r"(?:வர |அனுப்ப |இருக்க )?(?:வேண்டாம்|வேணாம்|இல்ல|முடியாது|மாட்ட|வராதீ|அனுப்பாதீ)", _SKIP, r"(?:(?:का|के) )?(?:(?:दिन|लिए|को) )?(?:छोड़|रहने|स्किप) ?(?:दो|दीजिए|देना|के|कर|कर दो)", r"(?:ஐ |ை )?விட்டு(?:ட்டு|டுங்க|ருங்க|விடு)", r"vitt?u(?:ttu|dunga|runga|du)", r"ke alawa", r"के अलावा", r"தவிர",
)  # fmt: skip
_NOT_HERE = words(r"i'?ll", r"we", r"i", r"koi", r"ghar", r"mat", r"कोई", r"घर", r"मत", r"யாரும்?", r"வீட்", r"yaarum", r"veetla", r"no ?body", r"no ?one", r"\w+'t", r"not", r"am", r"i'?m", r"be")  # fmt: skip
_OTHER_THING = words(r"cash", r"paise", r"upi", r"online", r"card", r"cod", r"calls?", r"phone", r"messages?", r"pata", r"कैश", r"पैसे", r"ऑनलाइन", r"कॉल", r"फोन", r"पता", r"காசு", r"பணம்", r"போன்", r"kaasu", r"panam")  # fmt: skip
_MOVED = re.compile(
    r"\b(?:i'?ve|i have|we'?ve|we have|has|have|i|we)?\s*(?:shifted|moved)\b"
    r"|shift(?:ed)? (?:kar|ho) (?:liya|gaya|diya|gaye)|badal gaya|shift ho gaya|moved (?:to|out)",
    re.IGNORECASE,
)

_ASKS = words(r"come", r"deliver", r"send", r"bring", r"fine", r"ok(?:ay)?", r"better", r"aana", r"aao", r"aa jao", r"bhej\w*", r"theek", r"thik", r"chalega", r"आना", r"आओ", r"आइए", r"भेज\S*", r"ठीक", r"வாங்க", r"வரவும்", r"அனுப்பு", r"vaanga", r"anupp?unga")  # fmt: skip
_ASKS_AFTER = words(r"is (?:fine|ok|okay|better|good)", r"aana", r"aao", r"aa jao", r"bhej\w*", r"theek", r"आना", r"आओ", r"आइए", r"भेज\S*", r"ठीक", r"வாங்க", r"வரவும்", r"vaanga")  # fmt: skip
_LINKS = re.compile(r"\s*(?:(?:ko|me|mein|ke|ki|the|in|on|at|for|la|को|में|के|की)(?:\s+|$))*")


def _rule_out(c: str) -> tuple[str, set[bool], list[str]]:
    """One part of a message without the times it rules out, what kind went (day = True,
    time of day = False), and the refusals that were only about a time ("subah nahi chahiye")."""
    days = (_IN_DAYS, _DATE_WORD, _DATE_TH, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE)
    slots = (*(p for p, _ in _SLOT_WORDS), _CLOCK, _CLOCK_BARE, _CLOCK_AT)
    found: list[tuple[int, int, bool]] = []
    for patterns, is_day in ((days, True), (slots, False)):
        for m in (m for p in patterns for m in p.finditer(c)):
            if all(m.end() <= s or m.start() >= e for s, e, _ in found):
                found.append((*m.span(), is_day))
    found.sort()
    gone, cut, refusals = set(), [], []
    for pattern in (_NOT_THEN, _NOT_NEXT, _AT_WORK):
        for m in pattern.finditer(c):
            if any(m.start() < e and m.end() > s for s, e in cut):
                continue
            near = [x for x in found if not x[2]] if pattern is _AT_WORK else found
            before = next((x for x in reversed(near) if x[1] <= m.start()), None)
            after = next((x for x in near if x[0] >= m.end()), None)
            if after:
                asked = _ASKS_AFTER.match(c, _LINKS.match(c, after[1]).end())
                between = c[m.end() : after[0]]
                if pattern is _AT_WORK:  # "at work tomorrow morning"
                    for start, end, _ in found:
                        between = between.replace(c[start:end], " ")
                if asked or not _LINKS.fullmatch(between):
                    after = None
            hit = None
            if pattern is _NOT_NEXT:
                # "No tomorrow evening" is an answer; "no morning" alone is not.
                hit = after if after and (m[0] != "no" or not c[after[1] :].strip()) else None
            elif not _OTHER_THING.search(c[before[1] if before else 0 : m.end()]):
                if before and not _ASKS.search(c[before[1] : m.start()]):
                    hit = before
                    if after and before[2] and not after[2]:
                        hit = after  # "tomorrow I won't be home in the morning"
                elif _NOT_HERE.search(c[: m.end()]):  # not a bare "nahi": "nahi, subah"
                    hit = after
            if hit:
                gone.add(hit[2])
                cut += [hit[:2], m.span()]
                if _LINKS.fullmatch(c[min(hit[1], m.end()) : max(hit[0], m.start())]):
                    refusals.append(c[min(hit[0], m.start()) : max(hit[1], m.end())])
    left = "".join(" " if any(s <= i < e for s, e in cut) else ch for i, ch in enumerate(c))
    return left, gone, refusals


def _find_day(t: str, today: date) -> int | None:
    t = _THE_SUN.sub(" ", t)  # "when the sun sets" is not Sunday
    if (after := _day_after(t, today)) is not None:
        return after
    if m := _IN_DAYS.search(t):
        raw = next(g for g in m.groups() if g)
        return int(raw) if raw.isdigit() else {norm(k): v for k, v in _NUM.items()}[raw]
    if m := _DATE_WORD.search(t):
        day, month = int(m[1] or m[4]), _MONTHS.index((m[2] or m[3])[:3]) + 1
        return _offset(day, month, today)
    m = _DATE_NUM.search(t)
    if m and (found := _offset(int(m[1]), int(m[2]), today)) is not None:
        return found
    if m := _DATE_TH.search(t):
        day = int(m[1] or m[2])
        month = today.month if day >= today.day else today.month % 12 + 1
        return _offset(day, month, today)
    for pattern, offset in _DAY_WORDS:
        if pattern.search(t):
            return offset
    if any(_means_today(c) for c in re.split(r"[,.;!]", t)):
        return 0
    if m := _DATE_SLOT.search(t):  # "31 evening"
        month = today.month if int(m[1]) >= today.day else today.month % 12 + 1
        return _offset(int(m[1]), month, today)
    if (offset := _feast(t, today)) is not None and offset >= 0:
        return offset
    if _WEEKEND.search(t) and not _WEEKDAY_RE[6].search(t):
        return (5 - today.weekday()) % 7  # the Saturday: we don't deliver on Sundays
    for number, pattern in enumerate(_WEEKDAY_RE):
        if pattern.search(t):
            return (number - today.weekday()) % 7 or 7
    return None


def _means_today(c: str) -> bool:
    """ "Send it right now" or only "right now"; not "I don't have cash right now"."""
    if not _NOW.search(c) or _CANT_NOW.search(c):
        return False
    return bool(_ASKS_NOW.search(c)) or _only(_NOW, c)


def _offset(day: int, month: int, today: date) -> int | None:
    try:
        wanted = date(today.year, month, day)
    except ValueError:
        return None
    if (today - wanted).days > 60:  # "2 Jan" said in December
        wanted = date(today.year + 1, month, day)
    offset = (wanted - today).days
    return offset if -31 <= offset <= 366 else None


def find_hours(t: str) -> float | None:
    m = _IN_HOURS.search(t)
    if not m:
        return None
    found = m.groupdict()
    count = next(v for k, v in found.items() if k[0] == "n" and v)
    unit = next(v for k, v in found.items() if k[0] == "u" and v)
    number = next((n for n, w in _HOUR_WORDS.items() if count in w.split("|")), None)
    hours = float(count) if number is None else number
    hours = hours / 60 if re.match(r"min|मि|நிமி", unit) else hours
    return hours if hours <= 400 else None


def _find_slot(t: str) -> Slot | None:
    for pattern, slot in _SLOT_WORDS:
        if pattern.search(t):
            return slot
    if m := _CLOCK.search(t):
        hour, unit = int(m[2]), m[3]
        if unit.startswith("p") and hour < 12:
            hour += 12
        elif not unit.startswith("a") and 1 <= hour <= 8:
            hour += 12  # "5 baje" for a delivery means 5 in the evening
        return _slot_at(
            hour - (2 if m[1] == "before" or _BEFORE_IT.match(t, m.end()) else 1 if m[1] else 0)
        )
    if m := _CLOCK_RANGE.search(t):
        hour = int(m[1])
        return _slot_at(hour + 12 if 1 <= hour <= 8 else hour)
    if m := _BUSY_TILL.search(t):  # "at work till 6": after that
        hour = int(m[1])
        return _slot_at(hour + 12 if 1 <= hour <= 8 else hour)
    if m := _CLOCK_BARE.search(t):
        hour = _NUM.get(m[2]) or int(m[2])
        hour += 12 if 1 <= hour <= 8 else 0
        return _slot_at(hour - {"before": 2, "by": 1}.get(m[1], 0))
    if m := _CLOCK_AT.search(t):
        hour = int(m[1])
        return _slot_at(hour + 12 if 1 <= hour <= 8 else hour)
    return "morning" if _ANYTIME.search(t) else None


def _time_only(t: str) -> Slot | None:
    """The answer to "what time suits you?": "5" is a time there, and only there."""
    if m := _JUST_A_TIME.fullmatch(t):
        hour = int(m[1])
        return _slot_at(hour + 12 if 1 <= hour <= 8 else hour) if hour <= 21 else None
    return "morning" if _ANY.search(t) and _only(_ANY, t) else None


def _slot_at(hour: int) -> Slot | None:
    if not 0 <= hour <= 24:
        return None
    return "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"


def find_when(text: str, today: date) -> tuple[int | None, Slot | None]:
    """The day (as days from today, valid or not) and slot the customer asks for."""
    if (after := _day_after_that(norm(text), today)) is not None:
        return after
    current = _IN_HOURS.sub(" ", _current(text))
    if False in _read_times(text)[1]:  # "any time except morning" is not the morning
        current = _ANYTIME.sub(" ", current)
    current = _wanted_part(current, today)[0]
    return _find_day(current, today), _find_slot(current)


_CORRECTS = words(
    r"no,? wait", r"wait,? no", r"wait", r"sorry", r"actually", r"i mean(?:t)?", r"oops", r"no no", r"nahi nahi", r"arre? (?:nahi|rehne do)", r"rehne do", r"illa illa", r"नहीं नहीं", r"सॉरी", r"रहने दो", r"இல்ல இல்ல", r"சாரி"
)  # fmt: skip
_ONE_OF = re.compile(  # "tomorrow or Friday", "Friday to Saturday": any of them will do
    r"\s*(?:(?:morning|afternoon|evening|subah|dopahar|sha+m|ko|ke|the|on|in|is|at)\s+)*(?:or|ya|or else|and|aur|to|till|se|tak|also|bhi|both|/|-|&|या|और|से|அல்லது|illa|illana|இல்ல|இல்லனா)(?!\w)"
)
_REQUEST = words(
    r"(?:re-?)?deliver\w*", r"send", r"bring", r"come(?! (?:home|back))", r"resend", r"(?:re-?)?schedule\w*", r"make it", r"try", r"please", r"pls", r"plz", r"(?:is|works|will be|be) (?:\w+ )?(?:ok|okay|fine|best|better|good)", r"works", r"(?:any ?time|any slot)", r"slot",
    r"bhej\w*", r"bhijwa\w*", r"aa ?(?:jao|jana|jaiye|jaao|jaana)", r"aana", r"aao", r"aaiye", r"aaye", r"la(?:o| ?(?:do|dijiye|dena|na))", r"le ?aa\w*", r"kar ?(?:do|dena|dijiye)", r"theek", r"thik", r"chalega", r"rakh ?(?:do|lo)", r"milega", r"mil jayega", r"de ?(?:do|dena|jao|jana)",
    r"भेज\S*", r"आ(?:ना|ओ|इए|ए)", r"आ (?:जाओ|जाना|जाइए)", r"ला(?:ओ|ना)", r"कर (?:दो|देना|दीजिए)", r"दे (?:दो|देना|जाना|जाओ)", r"ठीक", r"चलेगा",
    r"(?:வாங்க|வாருங்க|வந்துடு|வரலாம்|வரவும்|அனுப்பு|அனுப்பி|கொண்டு|டெலிவரி|கொடு|குடு)", r"(?:vaanga|vaa?ng?a|vandhu\w*|varalaa?m|varavum|anupp\w*|kondu\w*|kudu\w*|kodu\w*|deliver\w*)",
)  # fmt: skip
_BUSY_THEN = words(  # said about a day: not the day they want
    r"(?:nahi|nahin|nhi) (?:chahiye|chaiye)", r"नहीं चाहिए", r"(?:வேண்டாம்|வேணாம்)", r"(?:vendam|venam)",
    r"(?:exams?|wedding|function|marriage|flight|train|salary|interview|meeting|guests?|party|shift|appointment|difficult|closed|shut|naps?|sleeps?|out of town|office|work|busy)", r"i (?:finish|open|sleep|told|said|will be back|return|leave|get paid)", r"(?:he|she|they|you) (?:told|said|came|promised)", r"(?:aa|a) gay[ae]", r"no cash", r"(?:cash|money) (?:nahi|nhi)",
    r"(?:shaa?di|pariksha|imtihan|tankhwah|tankhwa|lautunga|lautungi|laut\w*|aaunga|aaungi|jaunga|jaungi|jata|jati|jana|sota|soti|nikal\w*|bola|bahar|gaon|chutti|kaam|puja|pooja|rehta|rehti|hota|hoti)", r"(?:शादी|परीक्षा|एग्जाम|सैलरी|तनख्वाह|लौट\S*|आऊंगा|आऊंगी|जाऊंगा|जाऊंगी|जाता|जाती|जाना|सोता|सोती|निकल\S*|बाहर|गांव|छुट्टी|काम|पूजा|ऑफिस|मीटिंग)",
    r"(?:கஷ்ட|வேலை|ஊருக்கு|போறே|போகிறே|வருவே|திரும்பி|கல்யாண|பரீட்சை|எக்ஸாம்|மீட்டிங்|சம்பள|விசேஷ|தூங்கு)", r"(?:kashtam\w*|velai|vela|ooru?k+u|oorla|poren|pogiren|varuven|reach|thirumbi|kalya?nam|exam|meeting|sambalam|visesham|thoonguv\w*)",
)  # fmt: skip
_UNTIL = words(  # "in hospital till tomorrow": when they are away, not the day they want
    r"(?:till|until|til|up ?to)", r"tak", r"तक", r"வரை", r"varai\w*"
)
_PARTS = re.compile(
    r"[,.;:!?\u0964\n]+|(?<!\S)(?:so|then|but|and|because|to(?=h)|toh|isliye|phir|aur|lekin|magar|par(?= )|तो|इसलिए|और|लेकिन|फिर|मगर|ஆனா|அதனால|அதனால்|adhanala)(?!\S)"
)


def _spans(t: str, day: bool) -> list[tuple[int, int]]:
    patterns = (
        (_IN_DAYS, _DATE_WORD, _DATE_NUM, _DATE_TH, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE)
        if day
        else (*(p for p, _ in _SLOT_WORDS), _CLOCK, _CLOCK_BARE, _CLOCK_AT)
    )
    if day:
        t = _THE_SUN.sub(lambda m: " " * len(m[0]), t)
    found: list[tuple[int, int]] = []
    for m in (m for p in patterns for m in p.finditer(t)):
        if all(m.end() <= s or m.start() >= e for s, e in found):
            found.append(m.span())
    return sorted(found)


def _values(t: str, today: date, day: bool) -> list:
    """Every different day (or time of day) named, unless they say any of them will do."""
    if day and (after := _day_after(t, today)) is not None:
        return [after]  # "the day after Friday"
    out, last = [], None
    for start, end in _spans(t, day):
        value = _find_day(t[start:end], today) if day else _find_slot(t[start:end])
        near = last is not None and not t[last:start].strip(" ,")
        if not day and near and re.search(r"\d", t[start:end]):
            last = end  # "raat 9 baje": the word says which 9
            continue
        if value is None:
            continue
        either = last is not None and _ONE_OF.match(t, last) and start - last < 25
        if value not in out and not either:
            out.append(value)
        last = end
    return out


def _wanted_part(t: str, today: date) -> tuple[str, bool, bool]:
    """When two days or two times are named: the part that asks for the delivery, if exactly one
    does ("exam kal hai, friday ko bhejna"). Otherwise the whole, and what we can't choose."""
    two_days, two_slots = len(_values(t, today, True)) > 1, len(_values(t, today, False)) > 1
    if not (two_days or two_slots):
        return t, False, False
    if fix := list(_CORRECTS.finditer(t)):  # "tomorrow, no wait, day after": the last word counts
        before, after = t[: fix[-1].start()], t[fix[-1].end() :]
        kept = [after]
        for d in (True, False):
            found = _values(after, today, d) or _values(before, today, d)
            if len(found) != 1:
                break
            if not _values(after, today, d):
                kept += [before[s:e] for s, e in _spans(before, d)][:1]
        else:
            return " , ".join(kept), False, False
    parts = [p for p in _PARTS.split(t) if p and p.strip()]
    timed = [p for p in parts if _values(p, today, True) or _values(p, today, False)]
    away = [p for p in timed if _UNTIL.search(p) and not _REQUEST.search(p)]
    asks = [p for p in timed if not _BUSY_THEN.search(p) and p not in away]
    both = " , ".join(asks)  # "you said Friday. Friday evening, come": the same day twice
    if asks and all(len(_values(both, today, d)) == 1 for d in (True, False)):
        return both, False, False
    if len(asks) != 1:
        asks = [p for p in asks or timed if _REQUEST.search(p)]
    if len(asks) == 1 and not _BUSY_THEN.search(asks[0]):
        part = asks[0]
        days, slots = _values(part, today, True), _values(part, today, False)
        if len(days) < 2 and len(slots) < 2:
            if days and slots:
                return part, False, False
            # "Tomorrow I'm at the ATM in the morning, come in the evening": the day is shared.
            every = _values(t, today, True)
            if not days and len(every) == 1:
                rest = " , ".join(p for p in timed if _values(p, today, True))
                day = next(rest[s:e] for s, e in _spans(rest, True))
                return f"{day} {part}", False, False
            if not slots and len(_values(t, today, False)) < 2 and not any(
                _BUSY_THEN.search(p) and _values(p, today, False) for p in timed
            ):  # fmt: skip
                slot = next((t[s:e] for s, e in _spans(t, False)), "")
                return f"{part} {slot}", False, False
            return part, two_days and not days, False
    return t, two_days, two_slots


def two_times(text: str, today: date) -> tuple[bool, bool]:
    """Two different days, or two times of day, and nothing says which one they want."""
    return _wanted_part(_IN_HOURS.sub(" ", _current(text)), today)[1:]


def named(text: str, today: date) -> tuple[list[int], list[Slot]]:
    """Every day and time of day in the message. The AI may choose between them, not add one."""
    t = _IN_HOURS.sub(" ", _current(text))
    days = _values(t, today, True)
    if meaning.NEXT_ONE.search(t):  # "the day after that"
        days += [d + 1 for d in days]
    return days, _values(t, today, False)


def _day_after_that(t: str, today: date) -> tuple[int, Slot | None] | None:
    """ "Not today, the day after that, evening": one day on from the day they name first."""
    m = meaning.NEXT_ONE.search(t)
    if not m or meaning.EITHER.search(t[: m.start()]):
        return None
    first = _find_day(t[: m.start()], today)
    return None if first is None else (first + 1, find_when(t[m.end() :], today)[1])


def _current(text: str) -> str:
    return _read_times(text)[0]


_DAY_NAME = rf"(?:{'|'.join(n for names in _WEEKDAYS for n in names)})"
_FEAST = r"(?:(?:new year'?s?|christmas|xmas|x-mas)(?: (?:eve|day))?|क्रिसमस|नए साल|न्यू ईयर|கிறிஸ்துமஸ்|புத்தாண்டு)"
_TH = r"(?:st|nd|rd|th|tarikh|tareekh|तारीख|தேதி)"
_A_DATE = rf"(?:\d{{1,2}}\s*{_TH}?\s*(?:of\s+)?{_MONTH}|{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?|\d{{1,2}}\s*{_TH})"
_A_DAY = rf"(?:{_FEAST}|{_A_DATE}|(?:(?:this|next|coming)\s+)?{_DAY_NAME})"
_AFTER_DAY = re.compile(
    rf"(?<![\w\u0900-\u0dff])(?:(?:the\s+|a\s+)?(?:next\s+)?day\s+after|after)\s+(?:the\s+)?(?P<a>{_A_DAY})(?![\w\u0900-\u0dff])"
    rf"|(?<![\w\u0900-\u0dff])(?P<b>{_A_DAY})[\u0b80-\u0bff]*\s*(?:(?:ke|k)\s+(?:baad|bad|agle\s+din|next\s+day)|के\s+(?:बाद|अगले\s+दिन)|(?:க்கு\s*)?(?:அப்புறம்|பிறகு|அடுத்த\s+நாள்)|(?:ku\s+)?(?:app?[ua]r[au]m|piragu|adutha\s+naal))(?![\w\u0900-\u0dff])"
)
_FEAST_DAYS = (  # (day, month), the longer names first
    (re.compile(r"(?:christmas|xmas|x-mas) eve"), 24, 12), (re.compile(r"new year'?s? eve"), 31, 12),
    (re.compile(r"christmas|xmas|x-mas|क्रिसमस|கிறிஸ்துமஸ்"), 25, 12), (re.compile(r"new year|नए साल|न्यू ईयर|புத்தாண்டு"), 1, 1),
)  # fmt: skip
# "Out of town till Friday, come Saturday": Friday is when they are back, not the day they ask for.
_AWAY_TILL = re.compile(
    rf"(?<![\w\u0900-\u0dff])(?:(?:out|away|busy|travell?ing|holiday|vacation|leave|not\s+(?:here|home|available|free|there|in\s+town)|won'?t\s+be\s+(?:here|home|available|there|free)|office|work|town|station|city|unavailable|exams?)"
    rf"(?:\s+(?!and|but|so|come|deliver|send|bring)[a-z']+){{0,4}}?\s+(?:till|until|til|upto|up\s+to|through)\s+(?:the\s+)?{_A_DAY}"
    rf"|(?:back|return(?:ing)?|reach(?:ing)?(?:\s+home)?|coming\s+back|got\s+back)(?:\s+(?:home|only))?(?:\s+(?:on|by))?\s+{_A_DAY}"
    rf"|{_A_DAY}\s*(?:tak|तक|வரை[\u0b80-\u0bff]*|varaikk?um|varai)(?=.*(?:(?<!\w)(?:bahar|busy|nahi+n?|nhi|gaon|veliya|oorla|illa\w*)(?!\w)|बाहर|व्यस्त|नहीं|गांव|வெளிய|ஊர|இல்ல|பிஸி)))(?![\w\u0900-\u0dff])"
)


def _feast(t: str, today: date) -> int | None:
    """ "On Christmas". Not "before new year"."""
    for feast, day, month in _FEAST_DAYS:
        m = feast.search(t)
        if m and not re.search(r"(?:before|by|happy|merry)\s+(?:the\s+)?$", t[: m.start()]):
            return _offset(day, month, today)
    return None


def _day_after(t: str, today: date) -> int | None:
    m = _AFTER_DAY.search(t)
    if not m:
        return None
    named = m["a"] or m["b"]
    day = _feast(named, today)
    if day is None:
        day = _find_day(named, today)
    return None if day is None else day + 1


def _read_times(text: str) -> tuple[str, set[bool], list[str]]:
    """The parts that are a request, not a story about the past or a time they rule out."""
    t = _GREETING.sub(" ", norm(text))
    back = _AWAY_TILL.sub(" , ", t)
    if back != t and _names_a_day(back):  # alone, "I'm back on Friday" does mean Friday
        t = back
    t = _NOT_BEFORE_IT.sub(r" after \1 ", _NOT_BEFORE.sub(" after ", t))
    t = _HARMLESS.sub(" ", t)
    t = re.sub(r"(?<!\w)(ghar|office) par(?!\w)", r"\1 pe", t)  # not "par" = but
    # "Kal ghar pe nahi tha, parso bhejo": a day in a past-tense part is not a request.
    clauses = [c for c in re.split(r"[,.;!?\u0964\n]| but | lekin | par | so | isliye | to please ", t) if c.strip()]  # fmt: skip
    clauses = [_PAST_START.sub(" ", c) for c in clauses]
    read = [_rule_out(c) for c in clauses if not _PAST.search(c)]
    gone = {kind for _, kinds, _ in read for kind in kinds}
    # "Not tomorrow morning, today evening": the part that says it all is the request.
    whole = [r for r in read if not r[1] and _has_day(r[0]) and _find_slot(r[0])]
    if gone and whole:
        read = [*whole, *(("", kinds, refusals) for _, kinds, refusals in read if kinds)]
    return " , ".join(c for c, _, _ in read), gone, [r for _, _, rs in read for r in rs]


def _names_a_day(t: str) -> bool:
    return _has_day(t) or any(
        p.search(t) for p in (_DATE_TH, _DATE_NUM, _WEEKEND, *(f[0] for f in _FEAST_DAYS))
    )


def _has_day(t: str) -> bool:
    return any(
        p.search(t) for p in (_IN_DAYS, _DATE_WORD, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE)
    )


def no_cash_and_more(text: str) -> bool:
    """ "I have no cash" with clearly more, such as when they will have it."""
    t = _NOW.sub(" ", norm(text))
    return not _only(_FILLER, _NO_CASH.sub(" ", t), spare_words=2)


def leaves_words_over(text: str) -> bool:
    """True when a message says clearly more than the day or time the rules can read."""
    rest, gone, _ = _read_times(text)
    if gone:
        return False  # ask them: a guess could be the very time they ruled out
    for pattern in (_IN_DAYS, _DATE_WORD, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE,
                    *(p for p, _ in _SLOT_WORDS), _WANTS, _YES):  # fmt: skip
        rest = pattern.sub(" ", rest)
    return not _only(_FILLER, rest, spare_words=2)


def _only(pattern: re.Pattern[str], t: str, spare_words: int = 0) -> bool:
    """The message is this and nearly nothing else."""
    rest = _FILLER.sub(" ", _THANKS.sub(" ", pattern.sub(" ", t)))
    # Split on spaces and marks: \\w+ would cut Hindi and Tamil words at their vowel signs.
    return (
        sum(bool(re.search(r"\w", w)) for w in re.split(r"[\s,.;:!?\u0964_-]+", rest))
        <= spare_words
    )


def _clear_yes(text: str, t: str, asked: str, exact: bool = False) -> tuple[bool, tuple[str, ...]]:
    """Only this may book. When in doubt it says no, and we ask the customer again.

    Returns (clear for any question, the actions it is clear for). "Yes, return it" is a yes
    to a return and to nothing else. `asked` = the details in our question: "yes, flat 12" only
    repeats them. `exact` = not one word more than we know.
    """
    if "?" in t or _NO_EMOJI.search(text) or _NO.search(t) or _BUT.search(t):
        return False, ()
    rest = _WANTS_NOW.sub(" | ", _GREETING.sub(" ", t))  # a mark that nothing below removes
    rest = _HMM.sub(" ", rest)
    known = set(_SPLIT.split(norm(asked))) - {""}
    rest = " ".join(w for w in _SPLIT.split(rest) if w not in known)
    if not (_YES_EMOJI.search(text) or _YES.search(rest)):
        return False, ()
    if _agrees(rest, rest, exact):
        return True, ()
    return False, tuple(
        a for acts, p in _YES_TO.items() if _agrees(p.sub(" ", rest), rest, exact) for a in acts
    )


def _yes_to(pending: str, text: str, t: str, asked: str) -> bool:
    """A clear yes to the question we are waiting on, with what people say along with it."""
    t = _GREETING.sub(" ", t).strip()  # "good morning" is not "morning is good"
    if agrees.blocked(t, pending):
        return False
    left = agrees.plain(t, pending, _without_times(t))
    if pending != "reattempt" and _without_times(left) != left:
        return False  # "yes, tomorrow evening" does not answer "is this address correct?"
    if pending != "prepaid" and _PREPAID.search(left):
        return False
    known = set(_SPLIT.split(norm(asked))) - {""}
    unknown = " ".join(w for w in _SPLIT.split(t) if w not in known)
    if pending == "address_update" and agrees.tells_a_part(unknown):
        return False
    exact = agrees.names_a_part(unknown)
    for message in (left, t):  # as it is too: "perfect" is both the yes and what goes with it
        clear, clear_for = _clear_yes(text, message, asked, exact)
        if clear or pending in clear_for:
            return True
    # "Yes that's correct, it's the blue building": yes and correct, then a few words that name
    # no part of the address, no doubt and no other wish.
    if "?" in t or _NO_EMOJI.search(text) or _NO.search(left) or _BUT.search(left):
        return False
    left = " ".join(w for w in _SPLIT.split(left) if w not in known)
    plain_yes = _PLAIN_YES.match(_FILLER.sub(" ", left).strip())
    said_twice = plain_yes and _CORRECT.search(left)
    return bool(
        said_twice
        and not _DOUBT.search(left)
        and not agrees.names_a_part(left)
        and not any(p.search(left) for p in (_RTO, _DISPUTE, _DISCOUNT, _HUMAN, _ABUSE))
        and _left_over(left) <= 6
    )


def _without_times(t: str) -> str:
    for pattern in (_IN_DAYS, _DATE_WORD, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE, _CLOCK,
                    *(p for p, _ in _SLOT_WORDS)):  # fmt: skip
        t = pattern.sub(" ", t)
    return t


def _agrees(rest: str, said: str, exact: bool = False) -> bool:
    extra = _left_over(rest)
    if not extra or exact:
        return not extra
    # "Yes that is right, near the blue door": a plain yes first, and a second sign of agreeing.
    first = _PLAIN_YES.match(_FILLER.sub(" ", rest).strip())
    second = _CORRECT.search(said) or _WANTS.search(said)
    return bool(first and second and extra <= 2 and "|" not in rest and not _DOUBT.search(rest))


def _left_over(rest: str) -> int:
    """How many words there are beside the yes and the details they repeat with it.

    Whether the day or time is the one we asked about is checked later, against the question.
    """
    details = (_IN_DAYS, _DATE_WORD, *(p for p, _ in _DAY_WORDS), *_WEEKDAY_RE, _CLOCK,
               *(p for p, _ in _SLOT_WORDS), _PREPAID)  # fmt: skip
    for pattern in details:
        rest = pattern.sub(" ", rest)
    # Both orders, because one list can cut a phrase of the other in half ("kar do", "i'm sure").
    first = _FILLER.sub(" ", _BESIDE_YES.sub(" ", _YES.sub(" ", rest)))
    second = _FILLER.sub(" ", _YES.sub(" ", _BESIDE_YES.sub(" ", rest)))
    return min(_count(first), _count(second))


def _count(rest: str) -> int:
    return sum(bool(re.search(r"[\w|]", w)) for w in _SPLIT.split(rest))


def not_a_stop(text: str) -> bool:
    """It sounds like a STOP but only says how to reach them, or names a bus stop."""
    return bool(_NOT_OPT_OUT.search(norm(text)))


_SAME_ADDRESS = words(
    r"same (?:old )?(?:address|place|house|location)", r"address (?:is |will be )?(?:the )?same", r"address (?:wahi|vahi|same)(?: hi)?(?: hai)?", r"(?:wahi|usi|same) (?:pata|address|pate)",
    r"(?:वही|उसी) (?:पता|पते|एड्रेस)", r"(?:அதே|பழைய) (?:அட்ரஸ|முகவரி)", r"(?:adhe|athe|adhae) (?:address|mugavari)",
)  # fmt: skip


def read(
    text: str,
    today: date,
    expecting: frozenset[str] = frozenset(),
    asked: str = "",
    asked_time: bool = False,
    pending: str = "",
) -> Intent:
    """Turn one message into an intent. See _read()."""
    intent = _read(text, today, expecting, asked, asked_time, pending)
    if pending != "rto" or intent.action not in ("rto", "confirm"):
        return intent
    if intent.action == "confirm" and not (intent.yes or "rto" in intent.yes_for):
        return intent
    if safety.sure_return(norm(text)):
        return intent.model_copy(update={"yes": True})
    return Intent(action="unclear")  # "don't return it", "ok, I'll take it": ask, never book


def _read(
    text: str,
    today: date,
    expecting: frozenset[str] = frozenset(),
    asked: str = "",
    asked_time: bool = False,
    pending: str = "",
) -> Intent:
    """Turn one message into an intent. `expecting` = address parts we just asked for.
    `pending` = what we read back and wait for a yes to, such as "prepaid".
    `asked` = the details in the question we are waiting on. `asked_time` = we have the day and
    just asked what time suits them."""
    t = norm(text)
    if (but := safety.tamil_but(t)) != t:
        text = t = but
    emoji_yes = bool(_YES_EMOJI.search(text))
    if not re.search(r"\w", t):
        if _NO_EMOJI.search(text) and re.search("[\U0001f44e\u274c]", text):
            return Intent(action="deny")
        return Intent(action="confirm" if emoji_yes else "thanks" if "\U0001f64f" in text else "unclear", yes=_clear_yes(text, t, asked)[0])  # fmt: skip

    if _OPT_OUT.search(_NOT_OPT_OUT.sub(" ", t)):
        rest = safety.not_all_messages(t, _OPT_OUT)
        if rest is None:
            return Intent(action="opt_out")
        if not re.search(r"\w", rest) or rest == t:  # "don't call, message me": carry on
            return Intent(action="question")
        other = read(rest, today, expecting, asked, asked_time, pending)
        return Intent(action="question") if other.action in ("unclear", "opt_out") else other
    if _NOTHING_MORE.search(t) and not _NOTHING_BUT.search(t):
        return Intent(action="opt_out")
    if _DONT_BOTHER.search(t):  # a STOP, unless it comes with an insult or a day to deliver
        rest = _DONT_BOTHER.sub(" ", t)
        if not (_ABUSE.search(rest) or _WANTS.search(rest) or any(find_when(rest, today))):
            return Intent(action="opt_out")

    for request, asks in _REQUESTS:
        wish = asks.search(t)
        if wish and not _DONT_END.search(
            t[: wish.start()]
        ):  # note it, and read the rest of the message as usual
            rest = asks.sub(" ", t).strip()
            more = (today, expecting, asked, asked_time, pending)
            other = read(rest, *more) if re.search(r"\w", rest) else Intent(action="request")
            if other.action == "unclear":
                other = Intent(action="request")
            return other.model_copy(update={"request": other.request or request})
    if again.asked(t):  # "repeat that, I didn't get it"
        return Intent(action="question", about="again")
    if kept := _unless_cancel(t, today):
        text = t = kept
    parts = address.parse(text, expecting)
    day, slot = find_when(text, today)
    which_day, which_slot = two_times(text, today)
    if (
        "line1" in expecting
        and parts.line1
        and address.looks_like_line(parts.line1)
        and not (_CLOCK.search(t) or _DATE_WORD.search(t))
    ):  # "22/4 Temple Street", "3rd Street": those numbers are the address, not a date
        day, slot = find_when(re.sub(r"\S*\d\S*", " ", text), today)
        which_day = which_slot = False
    if meaning.only_asking(t) and not parts.is_strong and not _DISCOUNT.search(t):
        return Intent(action="question")
    agreed = not (which_day or which_slot) and bool(pending) and _yes_to(pending, text, t, asked)
    if agreed and pending == "reattempt" and (day is not None or slot is not None):
        return Intent(action="reattempt", day_offset=day, slot=slot, yes=True)
    if agreed:
        return Intent(action="confirm", yes=True)
    if not parts.is_strong and meaning.new_place(t):
        # "I moved to Bangalore" is plain enough for the rules; "deliver to my office instead" is
        # for the AI to read, and with the AI down we ask.
        if _MOVED.search(t):
            return Intent(action="address_update", new_place=True)
        return Intent(action="unclear")
    in_hours = find_hours(_current(text))
    if in_hours is not None and slot and day is None:
        day, in_hours = 0, None  # "back in 3 hours, come in the evening": today
    elif day is not None:
        in_hours = None
    if asked_time and slot is None:
        slot = _time_only(t)
    said_no = bool(_NO.search(t))
    # A yes counts at the start of a message, or when there is little else in it.
    yes_word = _YES.search(t)
    starts = bool(yes_word) and not re.search(r"\w", _FILLER.sub(" ", t[: yes_word.start()]))
    yes = emoji_yes or starts or (bool(yes_word) and _only(_YES, t, 1))
    yes = yes and not said_no and not _BUT.search(t) and "?" not in t
    _, gone, refusals = _read_times(text)
    ruled_out = {
        "not_day": True in gone and day is None,
        "not_slot": False in gone and slot is None,
    }
    if any(ruled_out.values()):
        yes = False  # "ok but not in the morning" is not a yes to the morning
    clear, clear_for = (
        _clear_yes(text, t, asked) if yes else (False, ())
    )  # "yes" sorts the message; only a clear one may book
    if pending:  # _yes_to() knows the question, so it has the last word
        clear, clear_for = agreed, ()
    if not day and slot is None and not clear and not said_no and _SOON.search(t):
        day, yes = 0, False
    if yes and not parts.found_any and _only(_YES, t):
        return Intent(action="confirm", yes=clear, yes_for=clear_for)
    if parts.is_strong or (expecting and parts.found_any and day is None and slot is None):
        return Intent(action="address_update")

    not_refused = bool(_NOT_REFUSED.search(t))
    said = _NOT_REFUSED.sub(" ", t)
    keep = not_refused or bool(_DONT_CANCEL.search(t))
    plain = _NO_CALL.sub(" ", _NO_CHANGE.sub(" ", _DONT_CANCEL.sub(" ", said)))
    if _LATER.search(t):
        plain = _NOT_NOW.sub(" ", plain)
    for phrase in refusals:  # "kaalaila vendam" refuses the morning, not the parcel
        plain = plain.replace(phrase, " ")
    plain, unclear_what = meaning.refused(plain)  # "cash ka jhanjhat nahi chahiye"
    wants = keep or bool(_WANTS.search(_RTO.sub(" ", t)))

    knows_who = pending == "rto" and _KIN_DID.search(t) and not said_no
    if (_SOMEONE_ORDERED.search(t) or knows_who) and not _RTO.search(plain):
        if day is None and slot is None:
            return Intent(action="wants_parcel")
        return Intent(action="reattempt", day_offset=day, slot=slot)
    if _DISPUTE.search(t) and not _MSG_RECEIVED.search(t):
        return Intent(action="dispute")
    if _DISCOUNT.search(t):
        return Intent(action="discount")
    if _TALK_TO.search(t):
        return Intent(action="human")
    if _ASKS_FACT.search(t) and not _ABOUT_US.search(t):
        return Intent(action="off_topic")
    plain = _SAME_MIND.sub(" ", plain)
    changed = bool(agrees.CHANGED_MIND.search(plain))
    if changed or pending == "rto":  # what do they want now?
        rest = agrees.CHANGED_MIND.sub(" ", plain)
        after_all = _NEVER_ORDERED.sub(" ", rest) if pending == "rto" else rest
        refuses = bool(_RTO.search(rest) or re.search(_CANCEL, rest) or _WANT_RETURN.search(rest))
        takes_back = not refuses and (_keeps_it(after_all) or (changed and pending == "rto"))
        if takes_back and yes_word and changed and not _keeps_it(after_all):
            return Intent(action="confirm")  # "yes, I changed my mind": which way? Ask again.
        if takes_back and not _PREPAID.search(rest):
            if day is None and slot is None:
                return Intent(action="wants_parcel")
            return Intent(action="reattempt", day_offset=day, slot=slot)
        if (
            refuses
            and pending == "rto"
            and _KEEPS.search(_RTO.sub(" ", _WANT_RETURN.sub(" ", rest)))
        ):
            return Intent(action="unclear")  # both in one message: never book on that
        if changed and not refuses and (day is not None or slot is not None):
            plain = rest  # "changed my mind, evening is better": about the time
        elif changed and not takes_back:  # alone, before we offered a return, it refuses
            plain = rest if refuses else f"{rest} cancel"
    if _WANT_RETURN.search(plain):
        return Intent(action="rto", yes=clear)
    if _NEVER_ORDERED.search(said):
        return Intent(action="rto", never_ordered=True, yes=clear)
    no_cod = bool(_NO_COD.search(t))  # "I don't want COD" is about paying, not the parcel
    other_time = (day is not None or slot is not None) and not _SURE_RTO.search(plain)
    if other_time:  # "nahi chahiye kal, parso": no to the time, not to the parcel
        plain = _NOT_WANTED.sub(" ", plain)
    if _RTO.search(_NO_COD.sub(" ", plain)) and not (day is not None and wants):
        return Intent(action="rto", yes=clear)
    if unclear_what and day is None and slot is None and not _PREPAID.search(t):
        return Intent(action="unclear")  # "I don't want the drama": ask, don't offer a return
    paid = bool(_ALREADY_PAID.search(t))
    if paid and day is None and slot is None:
        return Intent(action="human")
    if no_cod or _PREPAID.search(_ALREADY_PAID.sub(" ", _CANT_PAY_ONLINE.sub(" ", t))):
        return Intent(action="prepaid", yes=clear, yes_for=clear_for)
    if _OFF_TOPIC.search(t) and slot is None and not (wants and day is not None):
        return Intent(action="off_topic")
    if in_hours is not None:
        return Intent(action="reattempt", in_hours=in_hours)
    if which_day or which_slot:  # never pick one: the AI reads the whole message, or we ask
        return Intent(
            action="reattempt",
            day_offset=None if which_day else day,
            slot=None if which_slot else slot,
            not_day=which_day,
            not_slot=which_slot,
            two_times=True,
        )
    if day is not None or slot is not None:
        return Intent(action="reattempt", day_offset=day, slot=slot, yes=clear, **ruled_out)
    for about, asks in _QUESTIONS:  # who, which order, how much
        if asks.search(t):
            return Intent(action="question", about=about)
    if _NO_CASH.search(t) and "?" not in t:  # offer online payment or another day
        return Intent(action="wants_parcel", no_cash=True)
    if _CASH.search(t) and not _NO_CASH.search(t):
        return Intent(action="wants_parcel", cash=True)
    if _HAVE_ADDRESS.search(t):
        return Intent(action="wants_parcel")
    if _HUMAN.search(t):
        return Intent(action="human")
    if _ABUSE.search(t) and (plain == said or _ABUSE.search(plain)):  # not "cash thollai vendam"
        return Intent(action="abuse")
    if yes and _only(_YES, t, 3) and not wants:
        return Intent(action="confirm", yes=clear, yes_for=clear_for)
    if _SAME_ADDRESS.search(t) and not parts.found_any and not said_no:
        return Intent(action="wants_parcel")  # nothing to change there
    if parts.talks_about_address and not _DONT_KNOW.search(t):
        return Intent(action="address_update")
    if _AWAY.search(t) and "?" not in t:
        return Intent(action="wants_parcel", not_day=True)
    if _BUSY.search(t) and "?" not in t:  # ask which day suits them
        return Intent(action="wants_parcel")
    if _LATER.search(_BYE.sub(" ", t)):  # also takes back a time we had offered
        return Intent(action="wants_parcel", not_day=True, not_slot=True)
    if keep:  # before the "no" in "cancel mat karo" can be read as a no
        return Intent(action="wants_parcel", yes=clear, yes_for=clear_for)
    if said_no and _only(_NO, t, 2) and not _DONT_KNOW.search(t):
        return Intent(action="deny")
    if gone:  # only a time they do not want: ask for one they do
        return Intent(action="wants_parcel", **ruled_out)
    if wants:
        return Intent(action="wants_parcel", yes=clear, yes_for=clear_for)
    if _THANKS.search(t):
        return Intent(action="thanks")
    if parts.landmark_guess:
        return Intent(action="address_update")
    return Intent(action="unclear", yes=clear)
