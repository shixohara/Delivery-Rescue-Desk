"""Every sentence the agent can send. All approved text; the AI never writes any of it.

To change what customers see, change it here. Order: English, Hinglish, Hindi, Tamil.
"""

from datetime import date

from app.domain import LANGS, Lang, Slot

_T: dict[str, tuple[str, str, str, str]] = {
    # ----- opening message, one per reason code -----
    "open_CUSTOMER_NOT_REACHABLE": (
        "Hi! {brand} order update: our courier could not reach you to deliver your {item}. When should we come again? You can pick any day up to {last_day} (no Sundays): morning, afternoon or evening.",
        "Hi! {brand} order update: courier aapse sampark nahi kar paya, isliye {item} deliver nahi hua. Dobara kab aayein? {last_day} tak koi bhi din chuniye (Sunday nahi): subah, dopahar ya shaam.",
        "नमस्ते! {brand} ऑर्डर: कूरियर आपसे संपर्क नहीं कर पाया, इसलिए {item} डिलीवर नहीं हुआ। दोबारा कब आएँ? {last_day} तक कोई भी दिन चुनिए (रविवार नहीं): सुबह, दोपहर या शाम।",
        "வணக்கம்! {brand} ஆர்டர்: கூரியரால் உங்களைத் தொடர்பு கொள்ள முடியவில்லை, அதனால் {item} டெலிவரி ஆகவில்லை. மீண்டும் எப்போது வரலாம்? {last_day} வரை எந்த நாளும் சொல்லுங்கள் (ஞாயிறு தவிர): காலை, மதியம் அல்லது மாலை.",
    ),
    "open_FUTURE_DELIVERY_REQUESTED": (
        "Hi! {brand} order update: you asked us to bring your {item} later. Which day and time suits you? You can pick any day up to {last_day} (no Sundays): morning, afternoon or evening.",
        "Hi! {brand} order update: aapne {item} baad mein laane ko kaha tha. Kaunsa din aur time theek rahega? {last_day} tak koi bhi din chuniye (Sunday nahi): subah, dopahar ya shaam.",
        "नमस्ते! {brand} ऑर्डर: आपने {item} बाद में लाने को कहा था। कौन सा दिन और समय ठीक रहेगा? {last_day} तक कोई भी दिन चुनिए (रविवार नहीं): सुबह, दोपहर या शाम।",
        "வணக்கம்! {brand} ஆர்டர்: {item} பிறகு கொண்டு வரச் சொன்னீர்கள். எந்த நாள், எந்த நேரம் வசதி? {last_day} வரை எந்த நாளும் சொல்லுங்கள் (ஞாயிறு தவிர): காலை, மதியம் அல்லது மாலை.",
    ),
    "open_ADDRESS_ISSUE": (
        "Hi! {brand} order update: we could not find your address to deliver your {item}. Please send your house number and street, a nearby landmark, and your 6-digit pincode.",
        "Hi! {brand} order update: address nahi mila, isliye {item} deliver nahi hua. Apna house number aur street, paas ka landmark, aur 6 digit ka pincode bhej dijiye.",
        "नमस्ते! {brand} ऑर्डर: पता नहीं मिला, इसलिए {item} डिलीवर नहीं हुआ। अपना मकान नंबर और गली, पास का लैंडमार्क, और 6 अंकों का पिनकोड भेजिए।",
        "வணக்கம்! {brand} ஆர்டர்: முகவரி கிடைக்காததால் {item} டெலிவரி ஆகவில்லை. வீட்டு எண் மற்றும் தெரு, அருகிலுள்ள அடையாளம், 6 இலக்க பின்கோடு அனுப்புங்கள்.",
    ),
    "open_COD_NOT_READY": (
        "Hi! {brand} order update: the cash for your {item} was not ready. Would you like to pay online with a payment link, or keep cash ready for another day? If another day, tell us the day and morning, afternoon or evening.",
        "Hi! {brand} order update: {item} ke liye cash ready nahi tha. Online payment link chahiye, ya kisi aur din cash se lena hai? Doosre din ke liye din aur time batayein: subah, dopahar ya shaam.",
        "नमस्ते! {brand} ऑर्डर: {item} के लिए नकद तैयार नहीं था। ऑनलाइन पेमेंट लिंक चाहिए, या किसी और दिन नकद देकर लेंगे? दूसरे दिन के लिए दिन और समय बताइए: सुबह, दोपहर या शाम।",
        "வணக்கம்! {brand} ஆர்டர்: {item} வாங்க பணம் தயாராக இல்லை என்று தெரிந்தது. ஆன்லைனில் செலுத்த லிங்க் வேண்டுமா, அல்லது வேறு நாள் பணம் கொடுத்து வாங்குகிறீர்களா? வேறு நாள் என்றால் நாளும் நேரமும் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை.",
    ),
    "open_CUSTOMER_REFUSED": (
        "Hi! {brand} order update: your {item} was not accepted at the door. Do you still want it? If yes, tell us a day and time. If not, just say so and we will arrange the return.",
        "Hi! {brand} order update: {item} door par nahi liya gaya. Kya aapko abhi bhi chahiye? Haan, to din aur time batayein. Nahi, to bata dijiye, hum return kar denge.",
        "नमस्ते! {brand} ऑर्डर: {item} दरवाज़े पर नहीं लिया गया। क्या आपको अब भी चाहिए? अगर हाँ, तो दिन और समय बताइए। अगर नहीं, तो बता दीजिए, हम वापस भेज देंगे।",
        "வணக்கம்! {brand} ஆர்டர்: {item} வாசலில் பெறப்படவில்லை. இன்னும் வேண்டுமா? ஆம் என்றால் நாளும் நேரமும் சொல்லுங்கள். வேண்டாம் என்றால் சொல்லுங்கள், திருப்பி அனுப்பிவிடுவோம்.",
    ),
    # ----- day and slot -----
    "ask_day_slot": (
        "Sure. Which day, and what time: morning, afternoon or evening? You can pick any day up to {last_day}, except Sunday.",
        "Zaroor. Kaunsa din, aur kaunsa time: subah, dopahar ya shaam? {last_day} tak koi bhi din, Sunday chhodkar.",
        "ज़रूर। कौन सा दिन, और कौन सा समय: सुबह, दोपहर या शाम? {last_day} तक कोई भी दिन, रविवार छोड़कर।",
        "சரி. எந்த நாள், எந்த நேரம்: காலை, மதியம் அல்லது மாலை? {last_day} வரை எந்த நாளும், ஞாயிறு தவிர.",
    ),
    "ask_slot": (
        "{day}, noted. What time suits you: morning, afternoon or evening?",
        "{day}, theek hai. Kaunsa time: subah, dopahar ya shaam?",
        "{day}, ठीक है। कौन सा समय: सुबह, दोपहर या शाम?",
        "{day}, சரி. எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
    ),
    "ask_day": (
        "{slot}, noted. Which day? You can pick any day up to {last_day}, except Sunday.",
        "{slot}, theek hai. Kaunsa din? {last_day} tak koi bhi din, Sunday chhodkar.",
        "{slot}, ठीक है। कौन सा दिन? {last_day} तक कोई भी दिन, रविवार छोड़कर।",
        "{slot}, சரி. எந்த நாள்? {last_day} வரை எந்த நாளும், ஞாயிறு தவிர.",
    ),
    "bad_sunday": (
        "We don't deliver on Sundays.",
        "Sunday ko delivery nahi hoti.",
        "रविवार को डिलीवरी नहीं होती।",
        "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை.",
    ),
    "bad_too_far": (
        "We can only book up to 3 days ahead.",
        "Hum sirf 3 din aage tak book kar sakte hain.",
        "हम सिर्फ़ 3 दिन आगे तक बुक कर सकते हैं।",
        "3 நாட்கள் வரை மட்டுமே முன்பதிவு செய்ய முடியும்.",
    ),
    "bad_past": (
        "That day has already passed.",
        "Woh din nikal chuka hai.",
        "वह दिन निकल चुका है।",
        "அந்த நாள் முடிந்துவிட்டது.",
    ),
    "bad_slot_over": (
        "That time is over for today.",
        "Aaj ke liye woh time nikal chuka hai.",
        "आज के लिए वह समय निकल चुका है।",
        "இன்றைக்கு அந்த நேரம் முடிந்துவிட்டது.",
    ),
    "nearest_ask_slot": (
        "The nearest day is {day}. What time suits you: morning, afternoon or evening?",
        "Sabse nazdeek ka din {day} hai. Kaunsa time: subah, dopahar ya shaam?",
        "सबसे नज़दीकी दिन {day} है। कौन सा समय: सुबह, दोपहर या शाम?",
        "அருகிலுள்ள நாள் {day}. எந்த நேரம்: காலை, மதியம் அல்லது மாலை?",
    ),
    "nearest_confirm": (
        "The nearest we can do is {day}, {slot}. Shall we book that? Please reply Yes, or tell us another day.",
        "Sabse nazdeek {day}, {slot} ho sakta hai. Book kar dein? Haan likhiye, ya doosra din batayein.",
        "सबसे नज़दीक {day}, {slot} हो सकता है। बुक कर दें? हाँ लिखिए, या दूसरा दिन बताइए।",
        "அருகில் {day}, {slot} முடியும். பதிவு செய்யலாமா? ஆம் என்று பதிலளியுங்கள், அல்லது வேறு நாள் சொல்லுங்கள்.",
    ),
    # ----- read back, then wait for a yes -----
    "confirm_reattempt": (
        "Let me check: deliver on {day}, {slot}. Is that correct? Please reply Yes to book it.",
        "Check kar lein: delivery {day}, {slot}. Sahi hai? Book karne ke liye Haan likhiye.",
        "जाँच लीजिए: डिलीवरी {day}, {slot}। क्या यह सही है? बुक करने के लिए हाँ लिखिए।",
        "சரிபார்க்கவும்: டெலிவரி {day}, {slot}. சரியா? பதிவு செய்ய ஆம் என்று பதிலளியுங்கள்.",
    ),
    "confirm_address": (
        "Let me check the new address: {line1}. Landmark: {landmark}. Pincode: {pincode}. Is that correct? Please reply Yes to save it.",
        "Naya address check kar lein: {line1}. Landmark: {landmark}. Pincode: {pincode}. Sahi hai? Save karne ke liye Haan likhiye.",
        "नया पता जाँच लीजिए: {line1}। लैंडमार्क: {landmark}। पिनकोड: {pincode}। क्या यह सही है? सेव करने के लिए हाँ लिखिए।",
        "புதிய முகவரியைச் சரிபார்க்கவும்: {line1}. அடையாளம்: {landmark}. பின்கோடு: {pincode}. சரியா? சேமிக்க ஆம் என்று பதிலளியுங்கள்.",
    ),
    "confirm_prepaid": (
        "Let me check: change this order from cash to online payment, and send you a payment link. Is that correct? Please reply Yes.",
        "Check kar lein: is order ko cash se online payment mein badalna hai, aur payment link bhejna hai. Sahi hai? Haan likhiye.",
        "जाँच लीजिए: इस ऑर्डर को नकद से ऑनलाइन पेमेंट में बदलना है, और पेमेंट लिंक भेजना है। क्या यह सही है? हाँ लिखिए।",
        "சரிபார்க்கவும்: இந்த ஆர்டரை ஆன்லைன் கட்டணத்திற்கு மாற்றி, பேமெண்ட் லிங்க் அனுப்ப வேண்டும். சரியா? ஆம் என்று பதிலளியுங்கள்.",
    ),
    "confirm_rto": (
        "Let me check: you don't want this order, and we should send it back to {brand}. Is that correct? Please reply Yes.",
        "Check kar lein: aapko yeh order nahi chahiye, aur ise {brand} ko wapas bhejna hai. Sahi hai? Haan likhiye.",
        "जाँच लीजिए: आपको यह ऑर्डर नहीं चाहिए, और इसे {brand} को वापस भेजना है। क्या यह सही है? हाँ लिखिए।",
        "சரிபார்க்கவும்: இந்த ஆர்டர் உங்களுக்கு வேண்டாம், {brand}-க்கு திருப்பி அனுப்ப வேண்டும். சரியா? ஆம் என்று பதிலளியுங்கள்.",
    ),
    "confirm_rto_not_ordered": (
        "Sorry about that. Could someone at home have ordered it? If so, tell us a day to deliver. If nobody ordered it, reply Yes and we will send it back to {brand}.",
        "Maaf kijiye. Kya ghar mein kisi aur ne order kiya ho sakta hai? Agar haan, to delivery ka din batayein. Agar kisi ne order nahi kiya, to Haan likhiye, hum ise {brand} ko wapas bhej denge.",
        "माफ़ कीजिए। क्या घर में किसी और ने ऑर्डर किया हो सकता है? अगर ऐसा है, तो डिलीवरी का दिन बताइए। अगर किसी ने ऑर्डर नहीं किया, तो हाँ लिखिए, हम इसे {brand} को वापस भेज देंगे।",
        "மன்னிக்கவும். வீட்டில் வேறு யாராவது ஆர்டர் செய்திருக்கலாமா? அப்படியென்றால் டெலிவரி நாளைச் சொல்லுங்கள். யாரும் ஆர்டர் செய்யவில்லை என்றால் ஆம் என்று பதிலளியுங்கள், {brand}-க்கு திருப்பி அனுப்பிவிடுவோம்.",
    ),
    "ask_change": (
        "No problem, nothing is booked. What should we change?",
        "Koi baat nahi, abhi kuch book nahi hua. Kya badalna hai?",
        "कोई बात नहीं, अभी कुछ बुक नहीं हुआ। क्या बदलना है?",
        "பரவாயில்லை, எதுவும் பதிவு செய்யவில்லை. எதை மாற்ற வேண்டும்?",
    ),
    # ----- after the TMS confirms -----
    "booked_reattempt": (
        "Booked. Your {item} will come on {day}, {slot}. Thank you!",
        "Book ho gaya. Aapka {item} {day}, {slot} aayega. Dhanyavaad!",
        "बुक हो गया। आपका {item} {day}, {slot} आएगा। धन्यवाद!",
        "பதிவு செய்யப்பட்டது. உங்கள் {item} {day}, {slot} வரும். நன்றி!",
    ),
    "booked_address_update": (
        "Saved. Your new address is with the courier for the next delivery. Thank you!",
        "Save ho gaya. Naya address courier ko mil gaya hai, agli delivery wahin hogi. Dhanyavaad!",
        "सेव हो गया। नया पता कूरियर को मिल गया है, अगली डिलीवरी वहीं होगी। धन्यवाद!",
        "சேமிக்கப்பட்டது. அடுத்த டெலிவரிக்கு புதிய முகவரி கூரியருக்குக் கொடுக்கப்பட்டது. நன்றி!",
    ),
    "booked_prepaid": (
        "Done. Your order is changed to online payment, and the payment link will be sent to you. Thank you!",
        "Ho gaya. Order online payment mein badal diya hai, payment link aapko bheja jayega. Dhanyavaad!",
        "हो गया। ऑर्डर ऑनलाइन पेमेंट में बदल दिया है, पेमेंट लिंक आपको भेजा जाएगा। धन्यवाद!",
        "முடிந்தது. ஆர்டர் ஆன்லைன் கட்டணத்திற்கு மாற்றப்பட்டது, பேமெண்ட் லிங்க் உங்களுக்கு அனுப்பப்படும். நன்றி!",
    ),
    "booked_rto": (
        "Done. The order is marked for return to {brand}. You don't need to do anything. Thank you!",
        "Ho gaya. Order {brand} ko wapas bhejne ke liye mark kar diya hai. Aapko kuch nahi karna. Dhanyavaad!",
        "हो गया। ऑर्डर {brand} को वापस भेजने के लिए मार्क कर दिया है। आपको कुछ नहीं करना है। धन्यवाद!",
        "முடிந்தது. ஆர்டர் {brand}-க்கு திருப்பி அனுப்ப குறிக்கப்பட்டது. நீங்கள் எதுவும் செய்ய வேண்டாம். நன்றி!",
    ),
    "saving": (
        "Thank you. We have your request and are still confirming it with the courier system. We will message you here once it is confirmed.",
        "Dhanyavaad. Aapki request mil gayi hai, courier system se confirm ho rahi hai. Confirm hote hi yahin message karenge.",
        "धन्यवाद। आपका अनुरोध मिल गया है, कूरियर सिस्टम से कन्फ़र्म हो रहा है। कन्फ़र्म होते ही यहीं मैसेज करेंगे।",
        "நன்றி. உங்கள் கோரிக்கை கிடைத்தது, கூரியர் அமைப்பில் உறுதி செய்யப்படுகிறது. உறுதியானதும் இங்கேயே தெரிவிப்போம்.",
    ),
    "already_done": (
        "You're all set. If you need to change anything, tell us and our team will help.",
        "Sab set hai. Kuch badalna ho to bata dijiye, hamari team madad karegi.",
        "सब तैयार है। कुछ बदलना हो तो बता दीजिए, हमारी टीम मदद करेगी।",
        "எல்லாம் தயார். ஏதாவது மாற்ற வேண்டுமென்றால் சொல்லுங்கள், எங்கள் குழு உதவும்.",
    ),
    # ----- address -----
    "ask_address_parts": (
        "Thanks. We still need: {missing}. Please send that.",
        "Dhanyavaad. Abhi yeh chahiye: {missing}. Bhej dijiye.",
        "धन्यवाद। अभी यह चाहिए: {missing}। भेज दीजिए।",
        "நன்றி. இன்னும் தேவை: {missing}. அனுப்புங்கள்.",
    ),
    "bad_pincode": (
        "The pincode {pincode} is not valid. An Indian pincode has 6 digits. Please send the correct pincode.",
        "Pincode {pincode} sahi nahi hai. Pincode 6 digit ka hota hai. Sahi pincode bhej dijiye.",
        "पिनकोड {pincode} सही नहीं है। पिनकोड 6 अंकों का होता है। सही पिनकोड भेजिए।",
        "பின்கோடு {pincode} சரியில்லை. பின்கோடு 6 இலக்கம் இருக்க வேண்டும். சரியான பின்கோடு அனுப்புங்கள்.",
    ),
    "pincode_not_served": (
        "Sorry, we don't deliver to pincode {pincode}. Please check it, or send another address we can deliver to.",
        "Maaf kijiye, pincode {pincode} par delivery nahi hoti. Ek baar check kar lein, ya doosra address bhejein.",
        "माफ़ कीजिए, पिनकोड {pincode} पर डिलीवरी नहीं होती। एक बार जाँच लीजिए, या दूसरा पता भेजिए।",
        "மன்னிக்கவும், பின்கோடு {pincode}-க்கு டெலிவரி இல்லை. சரிபார்க்கவும், அல்லது வேறு முகவரி அனுப்புங்கள்.",
    ),
    # ----- short answers: brand, item and amount only, no links and no promises -----
    "about_who": (
        "This chat is about the delivery of your {brand} order: {item}. The courier could not deliver it.",
        "Yeh chat aapke {brand} order ki delivery ke baare mein hai: {item}. Courier ise deliver nahi kar paya.",
        "यह चैट आपके {brand} ऑर्डर की डिलीवरी के बारे में है: {item}। कूरियर इसे डिलीवर नहीं कर पाया।",
        "இந்த உரையாடல் உங்கள் {brand} ஆர்டரின் டெலிவரி பற்றியது: {item}. கூரியரால் இதை டெலிவரி செய்ய முடியவில்லை.",
    ),
    "about_order": (
        "This is your {brand} order: {item}.",
        "Yeh aapka {brand} order hai: {item}.",
        "यह आपका {brand} ऑर्डर है: {item}।",
        "இது உங்கள் {brand} ஆர்டர்: {item}.",
    ),
    "about_pay": (
        "The amount for your {brand} order ({item}) is ₹{amount}.",
        "Aapke {brand} order ({item}) ka amount ₹{amount} hai.",
        "आपके {brand} ऑर्डर ({item}) की रकम ₹{amount} है।",
        "உங்கள் {brand} ஆர்டருக்கான ({item}) தொகை ₹{amount}.",
    ),
    # ----- "call me before coming", "give it to the guard": the desk sees it, no promise -----
    "request_noted": (
        "Our team will see your request for the courier. I can't promise it.",
        "Courier ke liye aapki request hamari team dekhegi. Main iska vaada nahi kar sakta.",
        "कूरियर के लिए आपका अनुरोध हमारी टीम देखेगी। मैं इसका वादा नहीं कर सकता।",
        "கூரியருக்கான உங்கள் கோரிக்கையை எங்கள் குழு பார்க்கும். இதற்கு என்னால் உறுதி அளிக்க முடியாது.",
    ),
    # ----- everything else -----
    "ask_refused": (
        "Would you like us to deliver it again, or send it back? For delivery, tell us the day and time.",
        "Dobara deliver karein, ya wapas bhej dein? Delivery ke liye din aur time batayein.",
        "दोबारा डिलीवर करें, या वापस भेज दें? डिलीवरी के लिए दिन और समय बताइए।",
        "மீண்டும் டெலிவரி செய்யலாமா, அல்லது திருப்பி அனுப்பலாமா? டெலிவரிக்கு நாளும் நேரமும் சொல்லுங்கள்.",
    ),
    "ask_cod": (
        "Would you like the online payment link, or delivery with cash on another day? For another day, tell us the day and time.",
        "Online payment link chahiye, ya kisi aur din cash ke saath delivery? Doosre din ke liye din aur time batayein.",
        "ऑनलाइन पेमेंट लिंक चाहिए, या किसी और दिन नकद के साथ डिलीवरी? दूसरे दिन के लिए दिन और समय बताइए।",
        "ஆன்லைன் பேமெண்ட் லிங்க் வேண்டுமா, அல்லது வேறு நாள் பணத்துடன் டெலிவரியா? வேறு நாள் என்றால் நாளும் நேரமும் சொல்லுங்கள்.",
    ),
    "no_promise": (
        "Sorry, we can't change the price or offer discounts or refunds. We can deliver your order again or send it back. Which would you like? For delivery, tell us the day and time.",
        "Maaf kijiye, hum price nahi badal sakte, na discount ya refund de sakte hain. Hum order dobara deliver kar sakte hain ya wapas bhej sakte hain. Kya karein? Delivery ke liye din aur time batayein.",
        "माफ़ कीजिए, हम कीमत नहीं बदल सकते, न छूट या रिफ़ंड दे सकते हैं। हम ऑर्डर दोबारा डिलीवर कर सकते हैं या वापस भेज सकते हैं। क्या करें? डिलीवरी के लिए दिन और समय बताइए।",
        "மன்னிக்கவும், விலையை மாற்றவோ தள்ளுபடி அல்லது ரீஃபண்ட் தரவோ முடியாது. ஆர்டரை மீண்டும் டெலிவரி செய்யலாம் அல்லது திருப்பி அனுப்பலாம். எது வேண்டும்? டெலிவரிக்கு நாளும் நேரமும் சொல்லுங்கள்.",
    ),
    "no_promise_booked": (
        "Sorry, we can't change the price or offer discounts or refunds. Your booking stays as it is.",
        "Maaf kijiye, hum price nahi badal sakte, na discount ya refund de sakte hain. Aapki booking waisi hi rahegi.",
        "माफ़ कीजिए, हम कीमत नहीं बदल सकते, न छूट या रिफ़ंड दे सकते हैं। आपकी बुकिंग वैसी ही रहेगी।",
        "மன்னிக்கவும், விலையை மாற்றவோ தள்ளுபடி அல்லது ரீஃபண்ட் தரவோ முடியாது. உங்கள் பதிவு அப்படியே இருக்கும்.",
    ),
    "off_topic": (
        "I can only help with your {brand} delivery here.",
        "Yahan main sirf aapki {brand} delivery mein madad kar sakta hoon.",
        "यहाँ मैं सिर्फ़ आपकी {brand} डिलीवरी में मदद कर सकता हूँ।",
        "இங்கே உங்கள் {brand} டெலிவரிக்கு மட்டுமே உதவ முடியும்.",
    ),
    "unclear": (
        "Sorry, I did not understand that.",
        "Maaf kijiye, main samajh nahi paya.",
        "माफ़ कीजिए, मैं समझ नहीं पाया।",
        "மன்னிக்கவும், எனக்குப் புரியவில்லை.",
    ),
    "not_a_clear_yes": (
        "I am not sure if that was a yes, so nothing is done yet. Please reply Yes or No.",
        "Mujhe pakka nahi pata ki yeh haan hai, isliye abhi kuch nahi kiya gaya. Haan ya Nahi likhiye.",
        "मुझे पक्का नहीं पता कि यह हाँ है, इसलिए अभी कुछ नहीं किया गया। हाँ या नहीं लिखिए।",
        "இது ஆம் என்று தெளிவாகத் தெரியவில்லை, அதனால் இன்னும் எதுவும் செய்யவில்லை. ஆம் அல்லது இல்லை என்று பதிலளியுங்கள்.",
    ),
    "close_politely": (
        "We are sorry for the trouble. We will end this chat here. If you need help with your delivery, please contact {desk}.",
        "Takleef ke liye maaf kijiye. Hum yeh chat yahin band kar rahe hain. Delivery mein madad chahiye ho to {desk} se sampark karein.",
        "तकलीफ़ के लिए माफ़ कीजिए। हम यह चैट यहीं बंद कर रहे हैं। डिलीवरी में मदद चाहिए हो तो {desk} से संपर्क करें।",
        "சிரமத்திற்கு மன்னிக்கவும். இந்த உரையாடலை இங்கே முடிக்கிறோம். டெலிவரிக்கு உதவி தேவைப்பட்டால் {desk}-ஐத் தொடர்பு கொள்ளுங்கள்.",
    ),
    "to_desk": (
        "I am passing this to our team. A person from {desk} will reply to you here.",
        "Main yeh hamari team ko de raha hoon. {desk} se koi aapko yahin reply karega.",
        "मैं यह हमारी टीम को दे रहा हूँ। {desk} से कोई आपको यहीं जवाब देगा।",
        "இதை எங்கள் குழுவுக்கு அனுப்புகிறேன். {desk}-லிருந்து ஒருவர் இங்கேயே பதிலளிப்பார்.",
    ),
    "disputed": (
        "Thank you for telling us, and sorry about this. Our team will check what happened with the courier and reply to you here.",
        "Batane ke liye dhanyavaad, takleef ke liye maaf kijiye. Hamari team courier se check karke aapko yahin reply karegi.",
        "बताने के लिए धन्यवाद, और माफ़ कीजिए। हमारी टीम कूरियर से जाँच करके आपको यहीं जवाब देगी।",
        "தெரிவித்ததற்கு நன்றி, மன்னிக்கவும். எங்கள் குழு கூரியரிடம் விசாரித்து இங்கேயே பதிலளிக்கும்.",
    ),
    "change_after_booking": (
        "Your earlier request is already booked, so I can't change it here. I am passing this to our team, and a person will reply to you.",
        "Aapki pehli request book ho chuki hai, isliye main yahan badal nahi sakta. Hamari team ko de raha hoon, koi aapko reply karega.",
        "आपका पहला अनुरोध बुक हो चुका है, इसलिए मैं यहाँ बदल नहीं सकता। हमारी टीम को दे रहा हूँ, कोई आपको जवाब देगा।",
        "உங்கள் முந்தைய கோரிக்கை ஏற்கனவே பதிவாகிவிட்டது, அதனால் இங்கே மாற்ற முடியாது. எங்கள் குழுவுக்கு அனுப்புகிறேன், ஒருவர் பதிலளிப்பார்.",
    ),
    "with_desk": (
        "Our team has your request and will reply to you here.",
        "Aapki request hamari team ke paas hai, woh yahin reply karenge.",
        "आपका अनुरोध हमारी टीम के पास है, वे यहीं जवाब देंगे।",
        "உங்கள் கோரிக்கை எங்கள் குழுவிடம் உள்ளது, இங்கேயே பதிலளிப்பார்கள்.",
    ),
    "reminder": (
        "A quick reminder about your {brand} order. Reply here and we will sort out the delivery.",
        "Aapke {brand} order ke baare mein ek reminder. Yahin reply kijiye, hum delivery ka intezaam kar denge.",
        "आपके {brand} ऑर्डर के बारे में एक रिमाइंडर। यहीं जवाब दीजिए, हम डिलीवरी का इंतज़ाम कर देंगे।",
        "உங்கள் {brand} ஆர்டர் பற்றிய ஒரு நினைவூட்டல். இங்கே பதிலளியுங்கள், டெலிவரிக்கு ஏற்பாடு செய்கிறோம்.",
    ),
    "opted_out": (
        "Understood. We will not message you again.",
        "Theek hai. Ab hum aapko message nahi karenge.",
        "ठीक है। अब हम आपको मैसेज नहीं करेंगे।",
        "சரி. இனி உங்களுக்கு மெசேஜ் அனுப்ப மாட்டோம்.",
    ),
}  # fmt: skip

_SLOTS: dict[Slot, tuple[str, str, str, str]] = {
    "morning": ("morning", "subah", "सुबह", "காலை"),
    "afternoon": ("afternoon", "dopahar", "दोपहर", "மதியம்"),
    "evening": ("evening", "shaam", "शाम", "மாலை"),
}
_NEAR = {
    0: ("today", "aaj", "आज", "இன்று"),
    1: ("tomorrow", "kal", "कल", "நாளை"),
    2: ("day after tomorrow", "parso", "परसों", "நாளை மறுநாள்"),
}
_WEEKDAY = (
    ("Monday", "Monday", "सोमवार", "திங்கள்"),
    ("Tuesday", "Tuesday", "मंगलवार", "செவ்வாய்"),
    ("Wednesday", "Wednesday", "बुधवार", "புதன்"),
    ("Thursday", "Thursday", "गुरुवार", "வியாழன்"),
    ("Friday", "Friday", "शुक्रवार", "வெள்ளி"),
    ("Saturday", "Saturday", "शनिवार", "சனி"),
    ("Sunday", "Sunday", "रविवार", "ஞாயிறு"),
)
_MONTH = (
    ("Jan", "Jan", "जनवरी", "ஜனவரி"), ("Feb", "Feb", "फ़रवरी", "பிப்ரவரி"), ("Mar", "Mar", "मार्च", "மார்ச்"),
    ("Apr", "Apr", "अप्रैल", "ஏப்ரல்"), ("May", "May", "मई", "மே"), ("Jun", "Jun", "जून", "ஜூன்"),
    ("Jul", "Jul", "जुलाई", "ஜூலை"), ("Aug", "Aug", "अगस्त", "ஆகஸ்ட்"), ("Sep", "Sep", "सितंबर", "செப்டம்பர்"),
    ("Oct", "Oct", "अक्टूबर", "அக்டோபர்"), ("Nov", "Nov", "नवंबर", "நவம்பர்"), ("Dec", "Dec", "दिसंबर", "டிசம்பர்"),
)  # fmt: skip
_PARTS = {
    "line1": ("house number and street", "house number aur street", "मकान नंबर और गली", "வீட்டு எண் மற்றும் தெரு"),
    "landmark": ("a nearby landmark", "paas ka landmark", "पास का लैंडमार्क", "அருகிலுள்ள அடையாளம்"),
    "pincode": ("6-digit pincode", "6 digit ka pincode", "6 अंकों का पिनकोड", "6 இலக்க பின்கோடு"),
}  # fmt: skip
_DESK = ("the Dellivery help desk", "Dellivery help desk", "Dellivery हेल्प डेस्क", "Dellivery உதவி மையம்")  # fmt: skip
# "formal" brands get no exclamation marks and a plainer hello.
_FORMAL = (
    ("Hi! ", "Hello. "),
    ("नमस्ते! ", "नमस्ते। "),
    ("வணக்கம்! ", "வணக்கம். "),
    ("!", "."),
)

KEYS = tuple(_T)


def _i(lang: Lang) -> int:
    return LANGS.index(lang)


def day_label(day: date, today: date, lang: Lang) -> str:
    i = _i(lang)
    full = f"{_WEEKDAY[day.weekday()][i]} {day.day} {_MONTH[day.month - 1][i]}"
    near = _NEAR.get((day - today).days)
    return f"{near[i]} ({full})" if near else full


def slot_label(slot: Slot, lang: Lang) -> str:
    return _SLOTS[slot][_i(lang)]


def parts_label(missing: list[str], lang: Lang) -> str:
    return ", ".join(_PARTS[m][_i(lang)] for m in missing)


def desk_label(contact: str, lang: Lang) -> str:
    return f"{_DESK[_i(lang)]} ({contact})" if contact else _DESK[_i(lang)]


def render(key: str, lang: Lang, params: dict, *, formal: bool = False) -> str:
    text = _T[key][_i(lang)].format(**params)
    if formal:
        for old, new in _FORMAL:
            text = text.replace(old, new)
    return text[0].upper() + text[1:]
