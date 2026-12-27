"""The customer's chat page, opened from a private link. Works without a login."""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, Response

from app import clock, db, service
from app.config import get_settings
from app.ledger.models import BrandSetting, Conversation
from app.web import queries
from app.web.auth import SECURITY_HEADERS, FormBody, render

MAX_CHARS = 1000
HTMX_STOP_POLLING = 286

router = APIRouter(prefix="/c")

# Words on the page itself. What the agent says comes from the reply templates, not from here.
UI = {
    "en": {
        "lang": "en-IN",
        "parcel": "Your parcel",
        "help": "Help",
        "assistant": "Automated delivery assistant",
        "placeholder": "Type a message",
        "address_placeholder": "House no., street, landmark, 6-digit pincode",
        "send": "Send",
        "typing": "Typing",
        "sending": "Checking with the courier. This can take a few seconds.",
        "error": "No connection. If no reply appears in a minute, send it again.",
        "empty": "No messages yet.",
        "staff": "Delivery desk",
        "call": "Talk instead",
        "end_call": "End call",
        "listening": "Listening",
        "speaking": "Speaking",
        "voice_note": "Your browser's own speech service processes the audio.",
        "ringing": "is calling about your delivery",
        "answer": "Answer",
        "decline": "Not now",
        "voice_error": "The microphone is not available. You can type instead.",
        "booking": "Booking in progress",
        "booked": "Booked",
        "desk": "With our team",
        "opted_out": "Messages are off",
    },
    "hinglish": {
        "lang": "hi-Latn",
        "parcel": "Aapka parcel",
        "help": "Madad",
        "assistant": "Automated delivery assistant",
        "placeholder": "Message likhiye",
        "address_placeholder": "Ghar no., gali, landmark, 6 digit pincode",
        "send": "Bhejein",
        "typing": "Likh rahe hain",
        "sending": "Courier se check kar rahe hain. Kuch second lagenge.",
        "error": "Connection nahi hai. Ek minute mein reply na aaye toh phir se bhejein.",
        "empty": "Abhi koi message nahi hai.",
        "staff": "Delivery desk",
        "call": "Bolkar baat karein",
        "end_call": "Call band karein",
        "listening": "Sun rahe hain",
        "speaking": "Bol rahe hain",
        "voice_note": "Audio aapke browser ki apni speech service process karti hai.",
        "ringing": "aapki delivery ke baare mein call kar raha hai",
        "answer": "Call uthayein",
        "decline": "Abhi nahi",
        "voice_error": "Microphone nahi chal raha. Aap type kar sakte hain.",
        "booking": "Booking ho rahi hai",
        "booked": "Book ho gaya",
        "desk": "Hamari team ke paas",
        "opted_out": "Messages band hain",
    },
    "hi": {
        "lang": "hi",
        "parcel": "आपका पार्सल",
        "help": "मदद",
        "assistant": "ऑटोमेटेड डिलीवरी असिस्टेंट",
        "placeholder": "संदेश लिखिए",
        "address_placeholder": "मकान नं., गली, लैंडमार्क, 6 अंकों का पिनकोड",
        "send": "भेजें",
        "typing": "लिख रहे हैं",
        "sending": "कूरियर से जाँच रहे हैं। कुछ सेकंड लगेंगे।",
        "error": "कनेक्शन नहीं है। एक मिनट में जवाब न आए तो फिर से भेजें।",
        "empty": "अभी कोई संदेश नहीं है।",
        "staff": "डिलीवरी डेस्क",
        "call": "बोलकर बात करें",
        "end_call": "कॉल बंद करें",
        "listening": "सुन रहे हैं",
        "speaking": "बोल रहे हैं",
        "voice_note": "ऑडियो आपके ब्राउज़र की अपनी स्पीच सेवा प्रोसेस करती है।",
        "ringing": "आपकी डिलीवरी के बारे में कॉल कर रहा है",
        "answer": "कॉल उठाएँ",
        "decline": "अभी नहीं",
        "voice_error": "माइक्रोफ़ोन नहीं चल रहा। आप लिखकर भेज सकते हैं।",
        "booking": "बुकिंग हो रही है",
        "booked": "बुक हो गया",
        "desk": "हमारी टीम के पास",
        "opted_out": "संदेश बंद हैं",
    },
    "ta": {
        "lang": "ta",
        "parcel": "உங்கள் பார்சல்",
        "help": "உதவி",
        "assistant": "தானியங்கி டெலிவரி உதவியாளர்",
        "placeholder": "செய்தியை எழுதுங்கள்",
        "address_placeholder": "வீட்டு எண், தெரு, அடையாளம், 6 இலக்க பின்கோடு",
        "send": "அனுப்பு",
        "typing": "எழுதுகிறோம்",
        "sending": "கூரியரிடம் சரிபார்க்கிறோம். சில வினாடிகள் ஆகும்.",
        "error": "இணைப்பு இல்லை. ஒரு நிமிடத்தில் பதில் வராவிட்டால் மீண்டும் அனுப்புங்கள்.",
        "empty": "இன்னும் செய்திகள் இல்லை.",
        "staff": "டெலிவரி டெஸ்க்",
        "call": "பேசித் தெரிவிக்க",
        "end_call": "அழைப்பை முடி",
        "listening": "கேட்கிறோம்",
        "speaking": "பேசுகிறோம்",
        "voice_note": "ஆடியோவை உங்கள் பிரவுசரின் பேச்சு சேவை செயலாக்குகிறது.",
        "ringing": "உங்கள் டெலிவரி பற்றி அழைக்கிறது",
        "answer": "பதிலளி",
        "decline": "இப்போது வேண்டாம்",
        "voice_error": "மைக்ரோஃபோன் கிடைக்கவில்லை. நீங்கள் எழுதி அனுப்பலாம்.",
        "booking": "பதிவு செய்கிறோம்",
        "booked": "பதிவாகிவிட்டது",
        "desk": "எங்கள் குழுவிடம் உள்ளது",
        "opted_out": "செய்திகள் நிறுத்தப்பட்டன",
    },
}

# (button label, message sent). The messages are phrasings the rules already understand.
CONFIRM = {
    "en": [("Yes, correct", "Yes, correct"), ("Change", "No, change it")],
    "hinglish": [("Haan sahi hai", "Haan sahi hai"), ("Badlo", "Nahi, badalna hai")],
    "hi": [("हाँ, सही है", "हाँ, सही है"), ("बदलें", "नहीं, बदलना है")],
    "ta": [("ஆம், சரி", "ஆம், சரி"), ("மாற்று", "இல்லை, மாற்றுங்கள்")],
}
# Each slot: days from today, label, message.
SLOTS = {
    "en": [
        (1, "Tomorrow morning", "Please come tomorrow morning"),
        (1, "Tomorrow evening", "Please come tomorrow evening"),
        (2, "Day after, morning", "Please come day after tomorrow morning"),
        (2, "Day after, evening", "Please come day after tomorrow evening"),
    ],
    "hinglish": [
        (1, "Kal subah", "Kal subah ko bhej do"),
        (1, "Kal shaam", "Kal shaam ko bhej do"),
        (2, "Parso subah", "Parso subah ko bhej do"),
        (2, "Parso shaam", "Parso shaam ko bhej do"),
    ],
    "hi": [
        (1, "कल सुबह", "कल सुबह को भेज दीजिए"),
        (1, "कल शाम", "कल शाम को भेज दीजिए"),
        (2, "परसों सुबह", "परसों सुबह को भेज दीजिए"),
        (2, "परसों शाम", "परसों शाम को भेज दीजिए"),
    ],
    "ta": [
        (1, "நாளை காலை", "நாளை காலை அனுப்புங்கள்"),
        (1, "நாளை மாலை", "நாளை மாலை அனுப்புங்கள்"),
        (2, "நாளை மறுநாள் காலை", "நாளை மறுநாள் காலை அனுப்புங்கள்"),
        (2, "நாளை மறுநாள் மாலை", "நாளை மறுநாள் மாலை அனுப்புங்கள்"),
    ],
}
PAY_ONLINE = {
    "en": ("Pay online", "Can I pay online instead?"),
    "hinglish": ("Online pay karna hai", "Online pay kar sakta hoon kya?"),
    "hi": ("ऑनलाइन भुगतान", "क्या मैं ऑनलाइन भुगतान कर सकता हूँ?"),
    "ta": ("ஆன்லைனில் செலுத்த", "ஆன்லைனில் செலுத்தலாமா?"),
}
RETURN_IT = {
    "en": ("Return it", "I don't want it anymore, return it"),
    "hinglish": ("Wapas le jao", "Nahi chahiye ab, wapas le jao"),
    "hi": ("वापस ले जाइए", "अब नहीं चाहिए, वापस ले जाइए।"),
    "ta": ("திருப்பி அனுப்புங்கள்", "இனி வேண்டாம், திருப்பி அனுப்புங்கள்."),
}
NOT_MINE = {
    "en": ("I never ordered this", "I never ordered this. Cancel it."),
    "hinglish": ("Maine order nahi kiya", "Maine order hi nahi kiya. Cancel karo"),
    "hi": ("मैंने ऑर्डर नहीं किया", "मैंने यह ऑर्डर नहीं किया"),
    "ta": ("நான் ஆர்டர் செய்யவில்லை", "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்."),
}
PERSON = {
    "en": ("Talk to a person", "I want to talk to a person"),
    "hinglish": ("Kisi insaan se baat", "Mujhe kisi insaan se baat karni hai"),
    "hi": ("किसी व्यक्ति से बात", "मुझे किसी इंसान से बात करनी है"),
    "ta": ("ஒரு நபரிடம் பேச", "யாரிடமாவது பேச வேண்டும்"),
}


def _stage(c: Conversation) -> str:
    return (c.state or {}).get("stage", "open")


def quick_replies(c: Conversation, allowed_actions: list[str] | None = None) -> list[tuple]:
    """(label, message) buttons that fit this conversation right now."""
    if c.taken_over_by or c.status not in ("waiting", "active"):
        return []
    lang = c.language if c.language in UI else "en"
    if _stage(c) == "confirming":
        return CONFIRM[lang]
    if _stage(c) != "open":
        return []
    today = clock.today_ist()
    slots = [
        (label, message)
        for days, label, message in SLOTS[lang]
        if (today + timedelta(days=days)).weekday() != 6  # couriers don't run on Sundays
    ]
    reason = c.shipment.reason_code
    if reason == "ADDRESS_ISSUE":
        return [PERSON[lang]]
    if reason == "COD_NOT_READY":
        can_prepay = not allowed_actions or "prepaid" in allowed_actions
        return ([PAY_ONLINE[lang]] if can_prepay else []) + slots
    if reason == "CUSTOMER_REFUSED":
        return [*slots[:2], RETURN_IT[lang], NOT_MINE[lang]]
    return slots


def _find(s, token: str) -> Conversation:
    conversation = queries.conversation_by_token(s, token)
    if conversation is None:
        raise HTTPException(404, "This chat link does not work.")
    return conversation


def _view(s, c: Conversation) -> dict:
    """Everything the templates need besides the messages."""
    brand = s.get(BrandSetting, c.shipment.brand)
    return {
        "c": c,
        "ui": UI.get(c.language, UI["en"]),
        "quick": quick_replies(c, brand.allowed_actions if brand else None),
        "version": f"{c.status}-{_stage(c)}-{c.language}-{int(bool(c.taken_over_by))}"
        f"-{int(service.should_ring(c))}",
        "ring": service.should_ring(c),
        "max_chars": MAX_CHARS,
    }


@router.get("/{token}")
def chat_page(request: Request, token: str) -> Response:
    with db.session() as s:
        c = queries.conversation_by_token(s, token)
        if c is None:
            return render(request, "not_found.html", 404)
        history = queries.messages(s, c.id)
        view = _view(s, c)
    return render(
        request,
        "chat.html",
        **view,
        messages=history,
        last_id=history[-1].id if history else 0,
        desk_contact=get_settings().desk_contact,
    )


@router.post("/{token}/messages")
def send_message(request: Request, token: str, form: FormBody) -> Response:
    text = form.get("text", [""])[-1].strip()
    after = form.get("after", ["0"])[0]
    after = int(after) if after.isdecimal() else 0
    if not text or len(text) > MAX_CHARS:
        raise HTTPException(422, f"Write between 1 and {MAX_CHARS} characters.")
    with db.session() as s:
        c = _find(s, token)

    # Opted out means silence, so there is nothing to send. The service books with the TMS
    # here, which can take seconds; no database connection is held meanwhile.
    try:
        replies = service.handle_customer_message(c.id, text) if c.status != "opted_out" else []
    except service.Busy as e:  # the page shows its own "please send it again"
        raise HTTPException(409, "Still working on the previous message") from e

    if not request.headers.get("HX-Request"):  # JavaScript is off: show the whole page again
        return RedirectResponse(f"/c/{token}", 303)
    with db.session() as s:
        c = _find(s, token)
        saved = [] if c.status == "opted_out" else queries.messages(s, c.id, after)
        view = _view(s, c)
    # `replies` are the newest agent messages, in full. Anything else saved since the last
    # update (say, a staff message) is shown first, so nothing is skipped or shown twice.
    ours = [m for m in saved if m.sender == "agent"]
    ours = {m.id for m in ours[max(0, len(ours) - len(replies)) :]}
    others = [m for m in saved if m.sender != "customer" and m.id not in ours]
    return render(
        request,
        "_chat_updates.html",
        **view,
        messages=others,
        replies=replies,
        now=clock.now(),
        last_id=max([after, *(m.id for m in saved)]),
    )


@router.post("/{token}/call")
def call(token: str, form: FormBody) -> Response:
    """The page asks before it rings, then says how the call ended."""
    event = form.get("event", [""])[-1]
    if event not in ("ringing", "answered", "declined", "missed"):
        raise HTTPException(422, "Unknown call event")
    with db.session() as s:
        c = _find(s, token)
    if event != "ringing":
        service.call_ended(c.id, event)
    elif not service.ring(c.id):
        raise HTTPException(409, "No call is due")
    return Response(status_code=204, headers=SECURITY_HEADERS)


@router.get("/{token}/updates")
def updates(request: Request, token: str, after: int = 0, v: str = "") -> Response:
    with db.session() as s:
        c = _find(s, token)
        saved = [] if c.status == "opted_out" else queries.messages(s, c.id, after)
        view = _view(s, c)
    # The customer's own messages are already on their screen.
    new = [m for m in saved if m.sender != "customer"]
    stop = c.status == "opted_out"
    if not new and v == view["version"] and not stop:
        return Response(status_code=204, headers=SECURITY_HEADERS)
    return render(
        request,
        "_chat_updates.html",
        HTMX_STOP_POLLING if stop else 200,
        **view,
        messages=new,
        replies=[],
        now=clock.now(),
        last_id=max([after, *(m.id for m in saved)]),
    )
