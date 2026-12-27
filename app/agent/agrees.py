"""What people say along with a yes, for each question we ask.

"Yes, I'll pay by UPI" is a plain yes to online payment, "yes, 400013 is right" to an address
and "haan, main ghar pe rahunga" to a delivery time. rules.py takes these phrases out before it
checks that nothing unexpected is left. Whatever is not listed here still gets asked again.
"""

import re

from app.agent.words import words

_OK = r"(?:correct|right|fine|ok(?:ay)?|good|perfect|great|sahi|theek|thee?k|thik|sari|seri|crct|best|better)"
_OK_HI, _OK_TA = r"(?:सही|ठीक|करेक्ट|बढ़िया)", r"(?:சரி|கரெக்ட்|ஓகே)"
_IS = r"(?:is|are|was|looks?|seems?|hai|hain|h|bhi|hi|also|all|both|bilkul|ekdum|absolutely|now|ab|then|that)"
_END = r"(?: (?:hai|hain|h|ji|now|to me|for me|for us|with me|dhan|dhaan|than|iruku|irukku|nga|rahega|rahenge))*"
_SOON = r"(?:jaldi(?: se)?|soon|quickly|fast|asap|on time|time pe|time par|samay par|samay pe)"
_WHO = (
    r"(?:(?:my|our|mere|meri|mera|en|the) )?(?:wife|husband|mother|father|mom|mum|mummy|mumm?a|dad|papa|brother|sister|son|daughter"
    r"|family|friend|roommate|someone|somebody|koi|bhai|behen|biwi|pati|beta|beti|amma|appa|anna|akka|thambi|thangachi|yaaravadhu|yaravadhu|yaaravathu)"
)
_WHO_HI = r"(?:(?:मेरी|मेरा|मेरे) )?(?:पत्नी|पति|मम्मी|पापा|मां|भाई|बहन|बेटा|बेटी|कोई)"

# A "no" or "sorry" that takes nothing back. Taken out before we look for doubts.
_NO_HARM = words(
    r"lock it in", r"(?:maine |mene )?(?:bol|keh|kah) (?:diya|di) na",
    r"(?:please )?call (?:me|us|my number|this number|on (?:this|my) number)?(?: ?if (?:needed|required|necessary|(?:you|he|they) (?:can'?t|cannot|don'?t) find(?: (?:it|the (?:house|place|address)))?|(?:you|he|they) get lost|(?:there is |there'?s )?any (?:problem|issue|trouble|confusion)))", r"(?:zaroorat (?:ho|pade)|(?:ghar |address )?na mile|koi (?:problem|dikkat) ho) (?:to|toh) (?:mujhe )?(?:call|phone) (?:kar|karna|karo|kar ?(?:lena|dena|dijiye|lijiye))", r"(?:जरूरत (?:हो|पड़े)|(?:घर |पता )?न मिले|कोई दिक्कत हो) तो (?:मुझे )?(?:कॉल|फोन) (?:करना|करो|करें|कीजिए|कर (?:लेना|देना|दीजिए|लीजिए))",
    r"no (?:more |other )?(?:changes?|problems?|issues?|mistakes?|errors?|corrections?|worries)(?: (?:needed|required|at all|now|there|from my side))*", r"nothing (?:else )?(?:to change|to correct|wrong)", r"not wrong(?: now)?", r"(?:don'?t|do not|no need to) change(?: (?:it|anything))?",
    r"(?:so |very |i'?m |i am )*sorry(?: (?:about|for) (?:that|this|(?:the|my) (?:confusion|trouble|mistake|error|delay|typo)))?", r"my (?:mistake|bad)", r"typo", r"thank god", r"at last",
    r"(?<=haan\x20)na\W*$", r"(?<=hai\x20)na\W*$", r"koi (?:galti|change|changes|dikkat|problem|issue|baat|badlav) (?:nahi|nahin|nhi)(?: hai)?", r"(?:meri )?(?:galti|mistake) ho (?:gayi|gyi|gai)(?: (?:thi|hai))?", r"maaf (?:kijiye|karna|karo)(?:ga)?",
    r"(?:कोई )?(?:गलती|दिक्कत|परेशानी|बदलाव|समस्या) नहीं(?: है)?", r"गलती हो गई(?: थी)?", r"(?:माफ|सॉरी)(?: (?:कीजिए|करना|करें|कीजिएगा))?", r"(?:மாத்த|மாற்ற) (?:வேண்டாம்|வேணாம்)", r"(?:எந்த )?(?:தப்பு|தவறு|பிரச்சனை|பிரச்சினை) (?:இல்ல|கிடையாது)", r"(?:சாரி|மன்னிக்கவும்|மன்னிச்சிடுங்க)", r"maath?a (?:vendam|venam|venaam)", r"(?:thappu|problem) (?:illa|ille|illai)",
)  # fmt: skip
_NONE_CASH = words(  # the reason they want to pay online
    r"(?:i |we )?(?:don'?t|do not|dont|have no|no|not|without|instead of|rather than)(?: (?:have|got|any|the|enough|much))* cash(?: (?:with me|now|right now|today|at home|ready))*", r"(?:mere paas |abhi )*(?:cash|nakad|paise) (?:abhi )?(?:nahi|nahin|nhi)(?: (?:hai|h|hain))?", r"(?:मेरे पास |अभी )*(?:कैश|नकद) नहीं(?: है)?", r"(?:என்கிட்ட |கையில )?(?:கேஷ்|காசு|பணம்) (?:இல்ல|கிடையாது)", r"(?:cash|kaasu) (?:illa|ille|illai)",
)  # fmt: skip
_NOBODY = words(  # nobody at home ordered it
    r"(?:வீட்ல |வீட்டில் |வீட்டுல )?யாரும்? (?:ஆர்டர் )?(?:போடல|போடவில்லை)", r"கேட்டுட்டே",
    r"(?:no ?body|no ?one|none of us)(?: (?:here|at home|in (?:my|our|the) (?:family|house|home)|of us))*(?: (?:has |have |had |knows? |did ?)*(?:ordered|order|did|knows?|about|placed|bought)?(?: (?:about )?(?:it|this|that|anything))*)?", r"(?:it'?s |it is |this is |that is |that's )?not (?:mine|ours|my order|our order|my parcel|our parcel)",
    r"(?:i|we)(?: have|'ve)? (?:all )?(?:asked|checked)(?: (?:with|everyone|everybody|all|at home|my family|the family|in the house|them))*", r"(?:i|we)(?:'ve| have)? changed (?:my|our) mind", r"(?:i|we)(?: have|'ve)?(?: already)? (?:bought|got|purchased) (?:it |one |another(?: one)? )?(?:from |in |at )?(?:a |the |some )?(?:shop|store|market|else ?where|another)?",
    r"(?:ghar (?:pe|par|me|mein) (?:se )?)?kisi ne (?:bhi )?(?:order )?(?:nahi|nahin|nhi)(?: (?:kiya|mangaya|mangwaya|manga|kia))?(?: (?:hai|tha))?", r"(?:ghar (?:me|mein|pe) )?(?:sab ?se|sabko|sab) (?:poo?cha?h?|puch|pooch)\w*(?: (?:liya|lia))?", r"(?:ye |yeh )?(?:hamara|mera|humara) (?:nahi|nhi)(?: hai)?", r"m[ae]n (?:badal|change ho) (?:gaya|gya)",
    r"(?:घर (?:में|पर|पे) (?:से )?)?किसी ने (?:भी )?(?:ऑर्डर )?नहीं(?: (?:किया|मंगवाया|मंगाया))?(?: है)?", r"(?:घर (?:में|पर) )?सब ?से पू\S+(?: लिया)?", r"(?:यह |ये )?(?:हमारा|मेरा) नहीं(?: है)?", r"मन बदल गया",
    r"(?:வீட்ல |வீட்டில் )?யாரும்? (?:ஆர்டர் )?(?:பண்ணல|செய்யல|செய்யவில்லை|பண்ணவில்லை|பண்ணலை|வாங்கல)", r"(?:வீட்ல )?எல்லார்[\u0b80-\u0bff]* (?:கேட்ட|கேட்டு)", r"(?:எங்களோடது|எங்களுடையது|என்னோடது|என்னுடையது|எங்களது) (?:இல்ல|அல்ல)", r"(?:veetla )?yaaru?m (?:order )?(?:pann?ala|pann?ale|pann?alai|vaangala)", r"(?:engaludhu|engalodhu|ennodadhu|ennodhu) (?:illa|ille|illai)",
)  # fmt: skip
# "I changed my mind": to a return we read back, that takes the return back.
CHANGED_MIND = words(
    r"(?:(?:i|we)(?:'ve| have)? )?(?:just )?chang(?:ed|e|ing) (?:my|our) mind", r"(?:my|our) mind (?:has )?changed", r"(?:mera |hamara )?(?:m[ae]nn?|irada) (?:badal|change ho|change kar)(?: (?:gaya|gya|liya|lia|diya))?(?: (?:hai|h))?",
    r"(?:मेरा |हमारा |मैंने )?(?:मन|इरादा) बदल(?: (?:गया|लिया|दिया))?(?: है)?", r"(?:மனசு?|மனம்) (?:மாறி|மாத்தி|மாற்றி)", r"manas[ua]? (?:maari|maathi)\w*",
)  # fmt: skip
_OK_LEAVE_IT = words(  # "சரி விடுங்க": never mind, drop it
    r"(?:சரி|ஓகே|பரவாயில்ல\S*)\W* (?:விடு|விட்டுடு|விட்டுரு)", r"(?:s[ae]ri|ok|okay|paravaa?illa\w*)\W* (?:vidu|vidunga|vitt?udu|vitt?udunga|vitt?urunga)"
)  # fmt: skip
_DO_IT = words(  # polite Tamil: "அனுப்பிடுங்க", "வந்துருங்க", "வரட்டும்" and in English letters
    r"(?:அனுப்பி|(?:கொண்டு |எடுத்துட்டு )?வந்து|கொடுத்து|குடுத்து|பண்ணி|செஞ்சி|செஞ்சு|செய்து|போட்டு|வெச்சு|வச்சு|முடிச்சி|முடிச்சு|குறிச்சு) ?(?:விடு|டு|ரு)ங்க(?!ளா)", r"(?:அனுப்ப|(?:கொண்டு )?வர|இருக்க|ஆக|பண்ண|குடுக்க|கொடுக்க)ட்டும்",
    r"(?:anupp?i|(?:kondu |eduthutu )?van?dh?u|k[uo]duth+u|pann?i|senj[iu]|seidhu|pott?u|v[ae]ch+u|mudich+[iu]|kurich+u) ?(?:vi)?(?:du|dhu|ru)nga(?:l|la)?", r"(?:anuppa|(?:kondu )?vara|irukka|aaga|panna|kudukka)tt?um",
)  # fmt: skip
_SMALL_WORDS = words(  # Hindi, Hinglish and Tamil ways to say "just so"
    r"(?:yahi|yehi|wahi|vahi|ye|yeh|usi|isi|aisa|aise)(?: (?:hi|to|wala|wali|par|pe|din|time))*(?: (?:rakho|rakhna|rakhiye|likhna|daal(?: do)?|final))?", r"tab", r"us (?:time|din)", r"sahi (?:samjh\w+|pakd\w*)", r"(?:sahi|theek|thik) (?:ho gaya|likh diya|kar diya)", r"mast", r"badhiya", r"perfect", r"same", r"1 number", r"jod (?:do|dijiye)", r"mangwana hai", r"yahin", r"(?:fix|pakka|final) kar do", r"bhejna", r"share kar do", r"isme",
    r"(?:यही|वही|इसी|उसी|ऐसा|यह|तब)(?: (?:ही|तो|पर|वाला|समय|दिन))*(?: (?:रखिए|रखो|रखना|फाइनल|डाल दीजिए))?", r"बढ़िया", r"परफेक्ट", r"सही (?:पकड़ा|पकड़े|समझा|समझे|हो गया)", r"ठीक (?:कर दिया|हो गया)", r"दर्ज कर (?:लीजिए|लो|दीजिए)", r"जोड़ (?:दीजिए|दो)", r"मंगवाना है", r"भेजिएगा", r"भिजवा (?:दीजिए|दो)", r"समय",
    r"(?:இதான்|அதான்|இதுவே|அதுவே|அதே|இதே|இதுக்கே|அங்கேயே|அங்க|அப்போ)", r"மிகவும்", r"(?:மாத்தி|போட்டு|குறிச்சு|பண்ணி)க்கோ", r"கொள்ளுங்கள்", r"சொன்னது", r"சொன்னீங்க", r"கரெக்டு", r"விவர", r"டீடெயில்", r"பர்ஃபெக்ட்", r"சூப்பர்", r"நேரம்", r"வரச் சொல்லுங்க", r"(?:பா|ஐயா)(?![\u0b80-\u0bff])", r"re", r"(?:attempt|arrange|again|redelivery)", r"सुरक्षित", r"(?:isi|iss?|mere|same) (?:number|whatsapp) (?:pe|par)", r"ஆன்லைனே",
    r"(?:adhu|athu|idhu|ithu|adhe|athe)(?:ve)? ?(?:dh?aa?n|thaa?n)", r"(?:அது|இது) ?தான்", r"वहीं(?: (?:पर|पे|ही))*",
    r"(?:potu|pottu|note pann?i|pann?i)konga", r"sariyana", r"inime", r"andha(?: time)?", r"appo", r"ae",
)  # fmt: skip
_NOBODY_DID = words(
    r"no ?body", r"no ?one", r"none of us", r"kisi ne", r"किसी ने", r"யாரும்?", r"yaaru?m"
)
_NO_WORDS = words(
    r"no", r"nahi+n?", r"nhi", r"did", r"illa\w*", r"kiya", r"नहीं", r"இல்ல", r"என்", r"sir", r"ji"
)
_NOW = words(
    r"now", r"ab", r"abhi", r"ippo", r"ipo", r"ippa", r"अब", r"अभी", r"(?:இப்போ|இப்ப|இப்போது)"
)

_ANY_QUESTION = (
    words(
        r"lock it(?: in)?", r"आगे (?:बढ़िए|बढिए|बढ़ो|बढो|बढ़ें|बढें)", r"(?:बहुत )?(?:अच्छा|बढ़िया|बढिया)", r"that(?:'ll| will) do", r"(?:that(?:'s| is) )?(?:accurate|precise(?:ly)?|indeed|verified|checked|confirming)", r"(?:i |we )?(?:have )?(?:checked|verified)(?: (?:it|everything|the details))?", r"(?:that |it |this )?should (?:be (?:fine|ok|okay|good|correct|right)|work|do)", r"that'?s what i (?:meant|said|want|wanted|asked for)", r"(?:check|verify) (?:kar|kr) (?:liya|lia)",
        r"confirm (?:karta|karti|kar raha|kar rahi) (?:hu|hoon|hun)", r"कन्फर्म (?:करता|करती) हूं", r"(?:जांच|चेक कर) लिया", r"உறுதி செய்கிறே", r"(?:மிகச்?|முழுசா|சரியா) ?(?:சரி|சொன்னீங்க)", r"இதையே", r"வச்சுக்", r"confirm pann?r[ae]n",
        r"(?:thanks?|thank ?(?:you|u))(?: (?:so|very|a) (?:much|lot))?(?: sir| madam| ji)?", r"dhanyava?a?d", r"dhanyawa?a?d", r"(?:romba|mikka) nandri", r"(?:बहुत )?(?:बहुत )?(?:धन्यवाद|शुक्रिया)", r"(?:ரொம்ப|மிக்க) நன்றி",
        r"100 ?(?:%|percent)", _SOON, r"(?:please )?(?:be|come|reach|arrive|deliver) on time(?: please)?", rf"{_SOON} (?:aana|aao|aaiye|aa jana|bhej\w*(?: (?:do|dena|dijiye))?)", r"(?:जल्दी|समय पर|टाइम पर) (?:आना|आइए|आ जाना|भेजो|भेज (?:दो|देना|दीजिए))?",
        r"(?:don'?t|do not) (?:be late|delay|miss it|forget)", r"be careful(?: with it)?", r"(?:please )?ring the (?:door ?)?bell(?: when (?:you|he|they) (?:come|reach|arrive)s?)?",
        r"(?:ask|tell) (?:him|them|the (?:delivery )?(?:boy|guy|man|person)|delivery boy|the courier)(?: to (?:come|deliver)(?: (?:here|there|then|on time|soon))?)?", r"(?:delivery (?:boy|wale|wala)|courier wale) ko (?:bol|bata) (?:do|dena|dijiye)",
        r"you(?:'ve| have)? got it right(?: this time| now)?", r"exactly as (?:written|you said|you wrote)", r"டைமுக்கு", r"time ku",
    ),
)  # fmt: skip
_CHANGE_IT = words(
    r"(?:make|do) (?:the|that|this) change",
    r"(?:please )?(?:change|convert|switch|make|shift|move)(?: (?:it|this|that|the|my|order|payment|payment method|mode))* (?:to|into|as)? ?(?:online|pre ?paid|upi)(?: payment| mode)?",
    r"(?:please )?(?:change|convert|switch)(?: (?:it|this|the payment|payment|the payment method|the mode))?",
    r"(?:(?:online|prepaid|upi)(?: payment)? (?:me|mein|main|pe|par) )?(?:badal|change|convert) ?(?:do|dijiye|den|dein|kar ?do|kar dijiye|karo|dena)",
    r"(?:ऑनलाइन (?:पेमेंट )?(?:में|पे|पर) )?(?:बदल|चेंज कर) ?(?:दो|दीजिए|दें|देना)", r"(?:ஆன்லைனுக்கு |ஆன்லைனா )?(?:மாத்து|மாற்று|மாத்திடு|மாற்றிடு)", r"(?:online ?(?:ku|ah|aa)? )?maath?[iu]\w*",
)  # fmt: skip
_BY = r"(?:(?:by|through|via|with|using|on|from) )?(?:the )?"
_APP = r"(?:upi|online|g ?pay|google ?pay|phone ?pe|paytm|bhim|card|net ?banking|(?:payment )?link)"
_NOWISH = r"(?:now|right now|right away|today|immediately|soon|itself|(?:after|when|once) (?:i )?(?:get(?:ting)?|receiv(?:e|ing)) (?:the |your )?(?:payment )?link)"
_PAY = words(
    r"(?:i|we)(?:'ll| will) (?:g ?pay|phone ?pe|paytm|upi) (?:it|now|you)", r"on whatsapp", r"kattid\w+", r"(?:isi|iss?|mere|same) (?:number|whatsapp) (?:pe|par)(?: bhej\w*(?: (?:do|dena|dijiye))?)?",
    rf"(?:i|we)(?:'ll| will| can| am going to| want to| would like to|'m going to)? (?:pay|do|complete|make|use|finish)(?: (?:it|this|that|the payment|the amount|payment|for it))*(?: {_BY}{_APP}(?: payment)?)*(?: {_NOWISH})*",
    r"(?:i'?m|i am|we are) ready(?: to pay(?: online| now)*)?",
    r"(?:please |pls )?(?:send|share|give)(?: (?:me|us|it))*(?: (?:the|a|that|your))?(?: payment)? ?(?:link)?(?: (?:to|on) (?:this|my|the same) (?:number|whatsapp|phone)| (?:on|to) (?:whatsapp|this chat)| here)?(?: now)?",
    rf"(?:(?:main|mai|mein|hum) )?(?:(?:abhi|aaj|turant) )?(?:paise |payment |amount )?(?:{_APP} )?(?:(?:se|me|mein|pe|par|hi) )*(?:payment |paise |pay )?(?:kar|kr|de|bhar) ?(?:dunga|dungi|doonga|doongi|denge|deta|deti|dete|lunga|lungi|raha|rahi)(?: (?:hu|hoon|hun|hai))?",
    rf"(?:(?:main|mai|hum) )?(?:abhi )?(?:{_APP} )?(?:se )?(?:payment |pay )?(?:karunga|karungi|karenge|karta|karti)(?: (?:hu|hoon|hun))?", r"(?:payment )?link (?:jaldi )?(?:bhej|de)\w*(?: (?:do|dijiye|dena))?",
    r"(?:मैं |हम )?(?:अभी |आज )?(?:पैसे |पेमेंट |भुगतान )?(?:(?:ऑनलाइन|यूपीआई|गूगल पे|फोनपे|फोन पे|पेटीएम)(?: (?:से|में|ही))? )?(?:पेमेंट |भुगतान |पैसे )?(?:कर|दे) (?:दूंगा|दूंगी|देंगे|देता|देती)(?: हूं)?", r"(?:मैं |हम )?(?:अभी )?(?:ऑनलाइन )?(?:पेमेंट |भुगतान )?(?:करूंगा|करूंगी|करेंगे)",
    r"(?:நான் |நாங்க )?(?:இப்பவே |இப்போ |இன்னைக்கு )?(?:பணம் |காசு )?(?:(?:ஆன்லை|யுபிஐ|ஜிபே|போன்பே)[\u0b80-\u0bff]* (?:மூலம் |ல )?)?(?:பே |பேமெண்ட் |பணம் )?(?:கட்டிடு|கட்டு|கட்டுறே|பண்றே|பண்ணிடு|பண்ணுறே|செலுத்து|செலுத்தி|அனுப்புறே)",
    rf"(?:naan |nan )?(?:ippo(?:ve)? )?(?:panam |kaasu )?(?:{_APP} ?(?:la|le|moolam)? )?(?:pay |payment )?(?:pann?i?r[ae]n|pannuren|pann?idr[ae]n|pann?iduren|kattida?r[ae]n|kattiduren|kattr[ae]n|katt[ur]+en)",
    rf"{_APP}(?: payment)?(?: (?:is|works|hi|se|dhan|than))*(?: {_OK}| convenient| easier| easy)?(?: for me| hai)?",  # last: it is a part of the ones above
)  # fmt: skip
_BADAL = words(r"(?:haan |ha |ji )?badal", r"बदल")
_PART = (
    r"(?:pin ?code|pin|land ?mark|address|house (?:number|no)|flat (?:number|no)|spelling|number)"
)
_A_PART = words(
    _PART, r"near", r"opp(?:osite)?", r"behind", r"beside", r"next to", r"floor", r"street", r"road", r"should", r"must", r"actually", r"instead", r"add\w*", r"remove", r"paas", r"saamne", r"samne", r"manzil", r"फ्लोर", r"मंजिल", r"पास", r"सामने", r"पिनकोड", r"लैंडमार्क", r"மாடி", r"அருகில்", r"பக்கத்", r"பின்கோடு", r"லேண்ட்மார்க்", r"side", r"left",
)  # fmt: skip
_PLACE = words(
    r"(?:office|naya|naye|new) wal[aie] hi", r"(?:ऑफिस|नए|नया) वाल[ाेी] ही",
    r"(?:that(?:'s| is)|this is|it'?s)? ?where (?:i|we) (?:live|stay|am|are)(?: now| staying| living)*", r"(?:he|they|the (?:boy|guy|courier|delivery boy)) (?:can|will) find (?:it|me|us|the (?:house|place))(?: now| easily)*", r"easy to find", r"(?:aa?ra?a?m se |aa?saa?ni se )?mil ja(?:y|e|ye)ga", r"(?:that|this)(?:'s| is) (?:me|our (?:building|new place)|the (?:building|place|house))", r"(?:ye |yeh )?(?:mera |hamara )?(?:naya |nayi )?(?:ghar|pata|address)(?: (?:yahi|yehi))?(?: hai)?", r"(?:isko |ise |isse )?(?:save|update) (?:karo|kar do|kar dijiye|karna)",
    r"(?:इसे |इसको )?सेव कर (?:दो|दीजिए|लो)", r"(?:आसानी से )?मिल जाएगा", r"கண்டுபிடிச்சி", r"(?:rendum|moonum)", r"idhe", r"sariya", r"(?:both|all three|all of (?:it|them)|teeno|dono)(?: (?:are|is))?",
    rf"(?:the |my |new |full )*{_PART}(?:(?: and|,| aur)? (?:the )?{_PART})*(?: {_IS})*(?: {_OK})?{_END}",
    r"(?:लैंडमार्क|पिनकोड|पिन|पता|एड्रेस)(?: (?:और|भी|ही|बिल्कुल|एकदम|है))*(?: (?:लैंडमार्क|पिनकोड|पता))?(?: (?:भी|ही|बिल्कुल|एकदम))*(?: सही| ठीक)?(?: (?:है|हैं))?",
    r"(?:please )?(?:deliver|send|come|bring|ship)(?: (?:it|this|the parcel|my parcel|the order|my order))? ?(?:to |at |on )?(?:this|the same|same|that|the new|this new|here|there)(?: (?:address|place|one))?", r"(?:please )?(?:change|update|set)(?: (?:it|the address|my address))? to (?:this|that)(?: (?:one|address))?",
    r"(?:i|we)(?:'m|'ve| am| have| are)? (?:live|stay|living|staying|stay now|live now) (?:here|there)(?: now| only)*", r"(?:that|this)(?:'s| is) (?:my|our|the) (?:new |correct |right |current )*(?:house|home|place|address|flat)",
    r"(?:is|isi|iss|yahi|yehi|naye) (?:pate|address|jagah) (?:pe|par|pr|ko)(?: (?:hi|please))*(?: (?:bhej\w*|aa\w*|deliver)(?: (?:do|dena|dijiye|jana|jao|kar do|karo|karna))*)?", r"(?:(?:main|mai|mein|hum) )?(?:yahin?|wahin?|idhar|yaha|yahan)(?: (?:hi|pe|par))* (?:reh?ta|reh?ti|reh?te) ?(?:hu|hoon|hun|hain|hai)?",
    r"(?:yahin?|yehi|wahi) (?:pe |par )?(?:mera|hamara) (?:ghar|pata|address)(?: hai)?", r"(?:update|save|note) ?(?:kar|kr) ?(?:lijiye|lo|lena|dena|do|dijiye|dein)", r"(?:ke |k )?(?:paas|pass|saamne|samne)(?: (?:hi|me|mein))?", r"near(?:by)?", r"next to", r"opposite", r"it'?s", 
    r"(?:इसी|इस|यही|नए) (?:पते|एड्रेस|जगह) (?:पर|पे)(?: ही)?(?: (?:भेज|आ|डिलीवर कर)(?:ो|ना|िए)?(?: (?:दो|देना|दीजिए|जाना|जाइए))?)?", r"(?:मैं |हम )?(?:यहीं|यहां|वहीं)(?: (?:ही|पर|पे))* (?:रहता|रहती|रहते) (?:हूं|हैं)", r"के (?:पास|सामने)", r"(?:अपडेट|सेव|नोट) कर (?:लीजिए|लो|दीजिए|दो|दें)",
    r"(?:இந்த|இதே|புது) (?:அட்ரஸ்|முகவரி)[\u0b80-\u0bff]*(?: (?:அனுப்பு|வாங்க|கொண்டு வா))?", r"(?:நான் |நாங்க )?(?:இங்க|இங்கே|இங்கதான்)(?: தான்)? இருக்", r"(?:அருகில்|பக்கத்தில்|பக்கத்துல|எதிரில்|கிட்ட)",
    r"(?:indha|inda|intha|idhe|pudhu) (?:address|adress|mugavari) ?(?:ku|kku|ukku|la)?(?: (?:anupp?u\w*|vaa?nga|kondu vaa?nga))?", r"(?:naan |nan )?(?:inga|ingaye|inge)(?: (?:dhan|than))? iru\w+", r"(?:pakkath\w+|kitta|arug\w+)",
)  # fmt: skip
_HOME = r"(?:(?:at|in) )?(?:home|there|here|available|free|around|waiting|in|ready)"
_THERE = words(
    rf"(?:i|we|{_WHO})(?:'ll| will| shall| would|'m| am| is| are)(?: (?:be|definitely|surely|also|then))* {_HOME}(?: (?:then|that time|at that time|that day|only|to (?:take|receive|collect) it|all day))*", rf"{_WHO} (?:will|can) (?:receive|take|collect|get|accept)(?: (?:it|the parcel|the order))?",
    r"(?:(?:that|this|the|it)(?: (?:time|day|slot))?(?: is)? )?(?:suits|works)(?: (?:me|us|for me|for us|fine|well|perfectly))*", r"(?:(?:i|we)(?:'ll| will|'ve| have)? )?(?:keep|got|have|kept)?(?: (?:the|my))? ?(?:cash|money|amount|change) (?:is )?ready", r"(?:cash|paise|paisa|amount) (?:ready|taiyar|tayyar|tayar)(?: (?:rakhunga|rakhungi|rakhenge|hai|rahega|rakha))?(?: hai)?", 
    r"see (?:you|u|ya)(?: then)?", rf"(?:that|this|the) (?:slot|time|day) is {_OK}", r"fix it", r"(?:i|we)(?:'ll| will) (?:take|collect|receive|accept) (?:it|the parcel|the order|my parcel)", r"(?:yes )?(?:i|we) (?:need|want) (?:it|this|the parcel|my parcel|my order)",
    rf"(?:(?:main|mai|mein|hum|{_WHO}|ghar wale) )?(?:(?:pakka|zaroor|us din|tab) )*ghar (?:pe|par|pr|mein|me)(?: hi)? (?:rahunga|rahungi|rahenge|rahega|rahegi|rahuga|hu|hoon|hun|hai|hoga|hogi|honge|milunga|milungi|milega)", rf"{_WHO} (?:le|receive kar|collect kar) ?(?:lega|legi|lenge|lengi|lunga|lungi)", r"(?:main |mai |hum )?(?:intee?zaa?r|intajaa?r|wait) (?:karunga|karungi|karenge|kar raha hu|kar rahi hu)",
    rf"(?:(?:मैं|हम|{_WHO_HI}) )?(?:पक्का )?घर (?:पर|पे|में)(?: ही)? (?:रहूंगा|रहूंगी|रहेंगे|रहेगा|रहेगी|हूं|होगा|होगी|होंगे|मिलूंगा|मिलूंगी)", rf"{_WHO_HI} ले (?:लेगा|लेगी|लेंगे|लेंगी)", r"(?:मैं |हम )?(?:इंतजार|इंतज़ार|वेट) (?:करूंगा|करूंगी|करेंगे)", r"(?:पैसे|कैश|नकद) तैयार (?:रखूंगा|रखूंगी|रखेंगे|है|हैं|रहेंगे)",
    r"(?:நான் |நாங்க |யாராவது |அம்மா |அப்பா |மனைவி |கணவர் )?(?:வீட்ல|வீட்டில்|வீட்டுல)(?: தான்| யாராவது)? (?:இருப்பே|இருப்பா|இருப்போ|இருக்கே|இருக்கோ|இருக்கிறே|இருப்பார்)", r"(?:அம்மா|அப்பா|அண்ணா|அக்கா|தம்பி|மனைவி|கணவர்|யாராவது) (?:வாங்கிப்பா|வாங்கிக்குவா|வாங்கிக்கொள்வா|வாங்கிப்பார்)", r"(?:பணம்|காசு|கேஷ்) (?:ரெடி|தயார்)",
    rf"(?:(?:naan|nan|naanga|{_WHO}) )?(?:veetla|veettla|veetula|vitla)(?: (?:dhan|than|{_WHO}))? (?:irupp?en|irukk?en|irupp?om|irupp?anga|irukk?om|irupp?ar)", rf"{_WHO} (?:vaa?ngipanga|vaa?ngippanga|vaa?ngikuvanga|vaa?ngipar)",
)  # fmt: skip
_TAKE_BACK = words(
    r"(?:maine |mene )?(?:bol|keh|kah) (?:diya|di)(?: (?:hai|tha))*",
    r"laut[ae](?: ?(?:do|dena|dijiye|dein))?", r"(?:wapas|vapas|return)(?: (?:hi|bhi))?(?: (?:mangwa|karwa|kar|bhej|bhijwa|le|la|karna|bhejna))*(?: ?(?:lo|do|dijiye|lijiye|jao|jaiye|dena|hai))*", r"(?:le (?:jaiye|jao|lo|lijiye))", r"hata (?:do|dijiye)", r"cancel (?:hi )?(?:kar do|kar dijiye|karo)", r"mat bhej\w*", r"rehne do", r"(?:koi )?(?:zaroorat|zarurat|jarurat) (?:nahi|nahin|nhi)(?: hai)?", r"(?:mujhe |hume )?(?:nahi|nhi) (?:lena|chahiye)(?: (?:hai|mujhe))?", r"cancel pann?i?d?unga",
    r"लौटा (?:दो|दीजिए|देना)", r"(?:वापस|वापिस|रिटर्न)(?: (?:मंगवा|भिजवा|कर|भेज|ले))*(?: (?:लो|दो|दीजिए|लीजिए|जाओ|जाइए))?", r"रहने (?:दो|दीजिए)", r"मत (?:भेजो|भेजिए|भेजना)", r"(?:कैंसल|कैंसिल|रद्द) (?:ही )?कर (?:दो|दीजिए)", r"हटा (?:दो|दीजिए)", r"(?:अब )?(?:कोई )?(?:जरूरत|आवश्यकता) नहीं(?: है)?", r"(?:मुझे )?नहीं (?:चाहिए|लेना)(?: मुझे)?",
    r"(?:திருப்பி |திரும்ப |ரிட்டர்ன் )எடு(?:ங்க|த்துக்கோங்க)", r"(?:திருப்பி |திரும்ப |ரிட்டர்ன் )?(?:எடுத்துட்டு போங்க|எடுத்துக்கோ|அனுப்பிட|அனுப்பி விடு)", r"தேவை ?(?:யில்ல|இல்ல)", r"(?:எங்களுக்கு |எனக்கு )?(?:அனுப்ப )?(?:வேண்டாம்|வேணாம்)", r"(?:கேன்சல்|ரத்து) (?:பண்ணி|பண்ணு|செய்)", r"எடுத்து(?:ட்டு|க்கிட்டு)? (?:போயிடு|போயிரு|போங்க)", r"(?:thiruppi |return )?eduthu\w*(?: po(?:yi|i)?(?:du|ru)?nga)?", r"theva?i ?(?:illa|ille|illai)",
)  # fmt: skip
_EASIER = words(
    r"(?:i |we )?prefer (?:to pay )?online", r"(?:that|this|it|online)(?:'s| is) (?:much )?(?:easier|better|more convenient|convenient|simpler)(?: for me)?", r"(?:much )?(?:easier|better|simpler)", r"will pay(?: (?:it|online|now|by upi))*", r"(?:i |we )?(?:need|want) (?:the |a )?(?:payment )?link", r"link (?:would be (?:great|good)|chahiye|venum)", r"लिंक चाहिए", r"லிங்க் (?:வேணும்|வேண்டும்)", r"வசதி",
)  # fmt: skip
_WITH_YES: dict[str, tuple[re.Pattern[str], ...]] = {
    "prepaid": (_DO_IT, _CHANGE_IT, _PAY, *_ANY_QUESTION, _EASIER, _NOW),
    "address_update": (_DO_IT, _PLACE, *_ANY_QUESTION, _THERE, _NOW),
    "reattempt": (_DO_IT, _THERE, *_ANY_QUESTION),
    "rto": (_NOBODY, _TAKE_BACK, *_ANY_QUESTION),
}

# Whole messages that say it is all right without the word yes.
_SMALL = r"(?:please|pls|sir|madam|ji|bhai\w*|ok|okay|thanks?|thank you|yes|haan|ha|aama|and)"
_ALL_FINE = re.compile(
    rf"\W*(?:{_SMALL}\W+)*(?:(?:it |this |that )?(?:all )?(?:looks?|sounds?|seems?) (?:all )?{_OK}(?: to me)?"
    rf"|(?:all|every ?thing|sab(?: kuch)?|ella?me?|(?:all )?(?:the |my )?details?|(?:saari|sari|sab) (?:jaankari|jankari|details?))(?: {_IS})* {_OK}{_END}"
    rf"|(?:सब(?: कुछ)?|(?:सारी|सब|पूरी) (?:जानकारी|डिटेल्स?))(?: (?:बिल्कुल|एकदम|भी))* {_OK_HI}(?: (?:है|हैं))?"
    rf"|(?:எல்லாம்|எல்லாமே|எல்லா (?:விவரமும்|விவரங்களும்|டீடெயில்ஸும்))\s+{_OK_TA}[\u0b80-\u0bff]*(?:\s+(?:இருக்கு|உள்ளது|தான்))?)(?:\W+{_SMALL})*\W*"
)  # fmt: skip
_SAYS_YES = re.compile(  # short answers that can only mean yes here
    r"\W*(?:(?:it|that) is|indeed|yes indeed|verified|checked|confirming|(?:i|we) confirm(?: it)?|roger|aye|yahi hai|yehi hai|(?:main )?confirm kart[ai] (?:hu|hoon|hun)|यही है|(?:मैं )?कन्फर्म करत[ाी] हूं|உறுதி செய்கிறேன்"
    r"|(?:that'?s |that is )?accurate|that(?:'?s| is) the one|(?:(?:perfect|great|ok|okay|yes|sure)\W+)?lock it(?: in)?|(?:cool|great)(?:\W+(?:thanks?|thank you|thx))?|சரியா சொன்னீங்க|no changes?(?: (?:needed|required))?|nothing to change|koi change nahi(?: hai)?|sariya (?:iruku|irukku))\W*"
)
_SAVE_IT = re.compile(
    r"\W*(?:(?:please|pls|ok|ji|now|go ahead and)\s+)*(?:(?:save|update)(?:\s+(?:it|this|that|the address|this address|the new address))?|(?:isko |ise )?(?:save|update) (?:kar ?do|karo|kar dijiye|kardo|kar lo|kar lijiye|pann?unga|pann?idunga)"
    r"|(?:इसे )?(?:सेव|अपडेट|दर्ज) (?:कर (?:दो|दीजिए|दें|लो|लीजिए)|करो|करें)|(?:சேமிக்கவும்|சேமிங்க|(?:சேவ்|அப்டேட்) பண்ணு[\u0b80-\u0bff]*))(?:\s+(?:please|pls))?\W*"
)  # fmt: skip
_PAYS_ONLINE = re.compile(  # "I'll pay online", "send the link": the same answer again is a yes
    rf"\W*(?:{_SMALL}\W+)*(?:(?:(?:i|we)(?:'ll| will| want to| would like to)|will) pay(?: (?:it|this))? {_BY}{_APP}|(?:please )?(?:send|share)(?: me)?(?: the| a)?(?: payment)? link"
    rf"|(?:main |mai )?(?:{_APP}) (?:se |payment |pay |hi )*(?:kar|de) ?(?:dunga|dungi|denge)|(?:payment )?link (?:bhej|de) ?(?:do|dijiye|dena)|(?:पेमेंट )?लिंक (?:भेज|दे) ?(?:दो|दीजिए|दें)|link (?:anupp?unga|anupunga)|லிங்க் அனுப்பு[\u0b80-\u0bff]*)(?:\W+{_SMALL})*\W*"
)  # fmt: skip
_ADDRESS_FINE = re.compile(
    rf"\W*(?:{_SMALL}\W+)*(?:(?:this|that|yahi|yehi|ye|yeh|idhu|naya|new|my|the|full|is|hai|mera|bilkul|en)\s+)*(?:address|adress|pata|mugavari)(?: {_IS})* (?:the )?{_OK}{_END}(?:\W+{_SMALL})*\W*"
    rf"|\W*(?:{_SMALL}\W+)*(?:this|that|it)(?:'s| is) (?:the |my )?(?:correct|right) address\W*"
    rf"|\W*(?:(?:यही|यह|नया|मेरा)\s+)*(?:पता|एड्रेस)(?: (?:बिल्कुल|एकदम|भी|अब))* {_OK_HI}(?: है)?\W*"
    rf"|\W*(?:(?:இந்த|புது|இது)\s+)?(?:முகவரி|அட்ரஸ்)\s+{_OK_TA}[\u0b80-\u0bff]*(?:\s+(?:இருக்கு|உள்ளது|தான்))?\W*"
)  # fmt: skip
_TIME_FINE = re.compile(  # what is left of "tomorrow morning is fine" without the day and time
    rf"\W*(?:(?:in|on|at|the|that|this|it|time|slot|{_IS})\W+)*(?:{_OK}|works|suits me|chalega|{_OK_HI}|{_OK_TA}[\u0b80-\u0bff]*)(?: (?:for (?:me|us)|with me|hai|है|rahega|रहेगा|dhan|than|தான்))*(?:\W+{_SMALL})*\W*"
)  # fmt: skip

# Never a clear yes: a question, a greeting, a mistake, a condition, or a wish of another kind.
_NOT_YET = words(
    r"^\W*(?:(?:ok|and|but|so) )?(?:is|are|do|does|did|can|could|will|would|should|kya|what|why|how|when|where|which|who)", r"^\W*(?:yes|haan|ha|ji|yeah|ok)?\W*(?:hi+|hello+|hey|speaking|tell me|bolo|boliye)\W*$", r"(?:i am|i'?m) here", r"^\W*(?:yes|haan|ok)\W* here\W*$",
    r"(?:one|a|small|some) (?:correction|change|mistake|question|problem|doubt|issue|thing)s?", r"but", r"if", r"unless", r"mistake", r"wrong", r"galat", r"later", r"lost", r"think\w*", r"maybe", r"mag(?:ar|ar)", r"lekin", r"agar", r"shayad", r"baad (?:me|mein)", r"लेकिन", r"मगर", r"अगर", r"गलत", r"शायद", r"बाद में", r"ஆனா", r"தப்பு", r"தவறு", r"அப்புறம்", r"aana(?! (?:kal|jaldi))\W+\w+ (?:thappu|venam|vendam)",
)  # fmt: skip
_NOT_ONLINE = words(  # beside a yes to online payment: they mean cash, or have paid
    r"(?:kar|kr|de|ho|bhar) (?:diya|diye|di|chuka|chuki|gaya|gya|gayi)", r"(?:कर|दे|हो) (?:दिया|दिए|दी|चुका|चुकी|गया)",
    r"cash", r"cod", r"delivery", r"deliver\w*", r"courier", r"boy", r"door", r"already", r"paid", r"first", r"pehle", r"nakad", r"nagad", r"parcel", r"tomorrow", r"kal", r"नकद", r"कैश", r"डिलीवरी", r"पहले", r"कल", r"கேஷ்", r"டெலிவரி", r"நாளை",
)  # fmt: skip
_KEEPS_IT = words(  # beside a yes to a return: they want the parcel, or know who ordered it
    r"(?:i|we)(?:'ll| will| want to| can)? (?:take|collect|accept|receive|keep|pay)(?: (?:it|this|the parcel))?", r"will (?:take|collect|accept|receive) it", r"deliver\w*", r"(?:i|we) (?:want|need)", r"(?<!nahi\x20)(?<!nhi\x20)chahiye(?! (?:nahi|nhi|hi nahi))", r"le (?:lunga|lungi|lenge)", r"(?<!नहीं\x20)चाहिए(?! नहीं)", r"ले (?:लूंगा|लूंगी|लेंगे)", r"வேணும்", r"வேண்டும்", r"venum",
)  # fmt: skip
_FIX_IT = words(  # beside a yes to an address: something in it is wrong or old
    r"(?:it|that|this|address) was", r"earlier", r"\w+'s (?:place|house|home|flat|address|office)", r"(?:want|need) (?:it|this|the parcel|delivery) (?:at|in|to)", r"correct (?:it|this|that|(?:the|my) \w+)(?! (?:is|looks|one|will|works)|'s)", r"(?:sahi|theek|thee?k|thik) (?:karo|kar ?do|kar dijiye|kardo|karna|karein|karwa\w*)", r"(?:update|change|save|correct|edit)(?: (?:the|my))? (?:pin ?code|pin|land ?mark|phone|number|name|mobile|flat|house|street)", r"old", r"purana", r"purani", r"previous", r"don'?t (?:live|stay)", r"(?:left|right) side",
    r"(?:सही|ठीक) (?:करो|कर दो|कर दीजिए|करना|करें|करवा\S*)", r"पुरान\S*", r"(?:சரி|கரெக்ட்) (?:பண்ணு|செய்யு|பண்ணணும்)", r"பழைய", r"(?:sari|seri|correct) pann?\w*", r"pazhaya", r"palaya",
)  # fmt: skip
_MINE = words(  # beside a yes to a return: it is theirs after all
    r"(?:do|really|still|actually|also|definitely) (?:want|need)", r"(?:want|need) (?:it|this|that|the|my|our)", r"give", r"keep", r"(?:it'?s|it is|that'?s|that is|this is|is) (?:mine|ours|my (?:order|parcel)|our (?:order|parcel))", r"(?:mera|hamara|humara)(?: (?:order|parcel))? (?:hi )?(?:hai|h)", r"(?:मेरा|हमारा)(?: (?:ऑर्डर|पार्सल))? (?:ही )?है", r"(?:என்னோடது|எங்களோடது|என்னுடையது|எங்களுடையது)(?!\S*\s+(?:இல்ல|அல்ல))", r"(?:ennodadhu|engalodadhu|engaludhu)(?! illa)", r"rakh ?(?:lo|na|unga|ungi)", r"bring", r"to me",
)  # fmt: skip
_SEND = words(
    r"send", r"bhej\w*", r"भेज\S*", r"அனுப்பி? ?(?:வை|டு|ங்க|வும்)?", r"anupp?u\w*", r"anupp?i\w*"
)
_GIVE = words(
    r"de ?(?:do|dena|dijiye)", r"दे (?:दो|दीजिए|देना)", r"(?:குடு|கொடு)", r"kudu\w*", r"kodu\w*"
)
_NOT_TO_THEM = words(  # "send it back", "don't send it"
    r"back", r"return\w*", r"cancel\w*", r"wapas", r"vapas", r"vapis", r"wapis", r"mat", r"nahi", r"nhi", r"don'?t", r"no", r"to (?:the )?(?:seller|company|brand|sender)", r"वापस", r"वापिस", r"रिटर्न", r"मत", r"नहीं", r"திருப்பி", r"திரும்ப", r"ரிட்டர்ன்", r"வேண்டாம்", r"வேணாம்", r"thiruppi", r"thirumba", r"vendam", r"venam",
)  # fmt: skip
_BLOCKS = {
    "prepaid": (_NOT_ONLINE,),
    "rto": (_KEEPS_IT, _MINE),
    "address_update": (_FIX_IT,),
}


def harmless_out(t: str, pending: str) -> str:
    """Without "no problem", "sorry, my mistake" and, for a return, "nobody ordered it"."""
    t = _NO_HARM.sub(" ", t)
    if pending == "prepaid":
        t = _NONE_CASH.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


# "Yes that's correct, landmark is Big Bazaar": they tell us a part, so all of it must match.
_TELLS_A_PART = re.compile(
    rf"(?:{_PART})\s+(?:is|hai|to be)\s+(?!(?:{_IS}\s+)*{_OK}(?!\w)|(?:the |a )?(?:same|this|that)(?!\w))[^\W\d]+"
)


def tells_a_part(t: str) -> bool:
    return bool(_TELLS_A_PART.search(t))


def _left(t: str) -> bool:
    return bool(re.search(r"\w", _NO_WORDS.sub(" ", t)))


def names_a_part(t: str) -> bool:
    """A number, or a word like "landmark": more words beside it may correct the address."""
    return bool(re.search(r"\d", t) or _A_PART.search(t))


def blocked(t: str, pending: str) -> bool:
    """Something in it makes the yes unclear for this question."""
    t = harmless_out(t, pending)
    if pending == "rto" and CHANGED_MIND.search(t) and not _NOT_TO_THEM.search(t):
        return True  # "yes, I changed my mind": about refusing it, or about the return?
    if pending == "rto" and (_SEND.search(t) or _GIVE.search(t)) and not _NOT_TO_THEM.search(t):
        return True  # "yes, send it": to them, or back?
    return (
        "?" in t
        or bool(_NOT_YET.search(t) or _OK_LEAVE_IT.search(t))
        or any(p.search(t) for p in _BLOCKS.get(pending, ()))
    )


def plain(t: str, pending: str, without_times: str) -> str:
    """The message with what goes along with a yes to this question taken out.

    `without_times` = the same message without the days and times in it.
    """
    if _ALL_FINE.fullmatch(t) or _SAYS_YES.fullmatch(t):
        return "yes"
    if pending == "address_update" and (_ADDRESS_FINE.fullmatch(t) or _SAVE_IT.fullmatch(t)):
        return "yes"
    if (
        pending == "rto"
        and _NOBODY_DID.search(t)
        and not _left(_NOBODY_DID.sub(" ", _NOBODY.sub(" ", t)))
    ):
        return "yes"  # "nobody", "no, nobody ordered it": the answer our question asks for
    if pending == "prepaid" and _PAYS_ONLINE.fullmatch(t):
        return "yes"
    if pending == "reattempt" and without_times != t and _TIME_FINE.fullmatch(without_times):
        return "yes"
    t = harmless_out(t, pending)
    for pattern in (*_WITH_YES.get(pending, ()), _SMALL_WORDS):
        t = pattern.sub(" ", t)
    return t
