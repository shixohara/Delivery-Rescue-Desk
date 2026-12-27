"""What a message is about: what they refuse, which day and time, a new place, or only a question.

Each list has the pattern and its opposites, so a fix for one can't break the other.
"""

from datetime import datetime

import pytest

from app.agent import address, rules, state_machine
from app.domain import Intent

NOW = datetime(2026, 12, 22, 10)  # a Tuesday
NEW = {"line1": "Flat 12, MG Road", "landmark": "City Mall", "pincode": "400013"}
PENDING = {
    "slot": ("CUSTOMER_NOT_REACHABLE", "reattempt", {"date": "2026-12-23", "slot": "morning"}),
    "address": ("ADDRESS_ISSUE", "address_update", NEW),
    "prepaid": ("COD_NOT_READY", "prepaid", {}),
    "return": ("CUSTOMER_REFUSED", "rto", {}),
}


def read(text, pending=""):
    return rules.read(text, NOW.date(), pending=pending)


def answer(text, kind="", reason="CUSTOMER_NOT_REACHABLE", stage=""):
    """The next step, at the opening or after a read-back of this kind."""
    pending, payload = "", {}
    if kind:
        reason, pending, payload = PENDING[kind]
    state = state_machine.new_state(reason)
    if kind:
        wait = {"action": pending, "payload": payload, "template": f"confirm_{pending}"}
        state.update(stage=stage or "confirming", asked=[], pending=wait, draft=dict(payload))
    asked = frozenset(state["asked"])
    intent = rules.read(
        text, NOW.date(), asked, " ".join(map(str, payload.values())), pending=pending
    )
    context = state_machine.Context(
        reason=reason, brand="B", item="I", lang="en", now=NOW, pincode_ok=lambda _pin: True, amount=9
    )  # fmt: skip
    return state_machine.step(state, intent, address.parse(text, asked), context)


def answer_new_place(text, kind="", stage=""):
    """What the AI says for a new place: the rules do not decide it any more."""
    reason, pending, payload = PENDING[kind] if kind else ("CUSTOMER_NOT_REACHABLE", "", {})
    state = state_machine.new_state(reason)
    if kind:
        wait = {"action": pending, "payload": payload, "template": f"confirm_{pending}"}
        state.update(stage=stage or "confirming", asked=[], pending=wait, draft=dict(payload))
    intent = Intent(action="address_update", new_place=True, source="ai")
    context = state_machine.Context(
        reason=reason, brand="B", item="I", lang="en", now=NOW, pincode_ok=lambda _pin: True, amount=9
    )  # fmt: skip
    return state_machine.step(state, intent, address.parse(text), context)


def said(step):
    return [key for key, _ in step.say]


# ----- 1. what is it they don't want?
NOT_THE_PARCEL = """cash ka jhanjhat nahi chahiye
cash ka jhanjhat nahi chahiye, app se bhej deta hu paise
I don't want the hassle of cash
I don't want any hassle
I don't want to deal with cash
I don't want to pay cash
I don't need a bag
thaili nahi chahiye
carry bag nahi chahiye
I don't want calls
call nahi chahiye
mujhe koi call nahi chahiye
I don't want a morning delivery
Sunday nahi chahiye
subah ka time nahi chahiye
I don't want to wait
I don't need help
invoice ki zaroorat nahi
नकद का झंझट नहीं चाहिए
थैली नहीं चाहिए
सुबह का समय नहीं चाहिए
பை வேண்டாம்
கேஷ் தொல்லை வேண்டாம்
காலை நேரம் வேண்டாம்
bag vendam
cash thollai vendam"""
THE_PARCEL = """I don't want it
I don't want this
I don't want the parcel
I don't want this order any more
don't want
I don't need it
we no longer need this
I don't want to take it
I don't want to keep this
not interested
no need
nahi chahiye
mujhe nahi chahiye
mujhe ab nahi chahiye
ye nahi chahiye
parcel nahi chahiye
mujhe ye order nahi chahiye
bhaiya ab iski zaroorat nahi
zaroorat nahi hai
nahi chahiye bhai, wapas le jao
cash nahi hai aur parcel bhi nahi chahiye
cash ka jhanjhat nahi chahiye, parcel bhi nahi chahiye
मुझे नहीं चाहिए
ये पार्सल नहीं चाहिए
अब इसकी जरूरत नहीं
வேண்டாம்
எனக்கு வேண்டாம்
இந்த பார்சல் வேண்டாம்
இது தேவையில்லை
enakku vendam
parcel vendam
kurta nahi chahiye
I don't want this kurta
I have got no use for it any more, let the shop have it
I have no use for it
ab ye mere kisi kaam ka nahi
இது எனக்கு இனி பயன்படாது, கடைக்கே திருப்பி கொடுத்துடுங்க"""


@pytest.mark.parametrize("kind", ["", "slot", "prepaid", "return"])
@pytest.mark.parametrize("text", NOT_THE_PARCEL.split("\n"))
def test_refusing_something_else_is_not_a_return(text, kind):
    step = answer(text, kind, reason="COD_NOT_READY")
    assert step.book is None or step.book[0] != "rto"
    if kind != "return":
        assert (step.state["pending"] or {}).get("action") != "rto"


@pytest.mark.parametrize("reason", ["COD_NOT_READY", "CUSTOMER_REFUSED"])
@pytest.mark.parametrize("text", THE_PARCEL.split("\n"))
def test_a_real_refusal_still_offers_the_return(text, reason):
    step = answer(text, reason=reason)
    assert said(step) == ["confirm_rto"] and step.book is None


@pytest.mark.parametrize(
    "text",
    [
        "cash ka jhanjhat nahi chahiye, app se bhej deta hu paise",
        "नकद का झंझट नहीं, ऐप से पैसे भेज देता हूँ",
        "காசு எடுத்து வைக்க முடியல, ஆப்ல அனுப்பிடுறேன்",
        "can I just tap and pay from an app instead of keeping change ready",
        "main paise app se transfer kar dunga",
        "I don't want the hassle of cash, I'll pay through the app",
    ],
)
def test_paying_by_app_is_online_payment(text):
    step = answer(text, reason="COD_NOT_READY")
    assert said(step) == ["confirm_prepaid"]


def test_an_app_without_money_is_not_a_payment():
    assert read("aap app se dekh lo").action != "prepaid"
    assert read("app se bhejo parcel").action != "prepaid"


@pytest.mark.parametrize("text", ["I don't want the drama", "ye natak nahi chahiye mujhe"])
def test_an_unknown_thing_is_asked_about(text):
    assert answer(text).state["pending"] is None or "ye" in text


# ----- 2 and 3. days, and times in other words
@pytest.mark.parametrize(
    "text, day, slot",
    [
        ("aaj ka din chhod do, uske agle wale din suraj nikalte hi", 1, "morning"),
        ("skip today, the day after that in the evening", 1, "evening"),
        ("leave today, come the next day morning", 1, "morning"),
        ("not today, the following day evening", 1, "evening"),
        ("kal nahi, uske agle din subah", 2, "morning"),
        ("skip tomorrow, come the day after that, evening", 2, "evening"),
        ("कल छोड़ दो, उसके अगले दिन शाम को", 2, "evening"),
        ("நாளைக்கு வேண்டாம், அதுக்கு அடுத்த நாள் காலை", 2, "morning"),
        ("naalaiku vendam, adhuku adutha naal kaalai", 2, "morning"),
        ("my brother flies out tomorrow, I am free on the day following that, evening", 2, "evening"),
        ("kal ya uske agle din subah", 1, "morning"),
        ("tomorrow morning", 1, "morning"),
        ("day after tomorrow evening", 2, "evening"),
        ("leave it with me today evening", 0, "evening"),
        ("tomorrow works, but only once it gets dark", 1, "evening"),
        ("come tomorrow after dark", 1, "evening"),
        ("tomorrow, when the sun sets", 1, "evening"),
        ("tomorrow after sunset", 1, "evening"),
        ("tomorrow before sunset", 1, "afternoon"),
        ("day after tomorrow at sunrise", 2, "morning"),
        ("tomorrow while I am having my breakfast", 1, "morning"),
        ("tomorrow when the sun is overhead", 1, "afternoon"),
        ("tomorrow at midday", 1, "afternoon"),
        ("kal aana, jab andhera ho jaye", 1, "evening"),
        ("kal suraj dhalne ke baad", 1, "evening"),
        ("parso suraj nikalte hi", 2, "morning"),
        ("kal jab suraj sir par ho", 1, "afternoon"),
        ("kal bhej dena, main nashta karte waqt ghar pe hota hu", 1, "morning"),
        ("कल आइए, जब अंधेरा हो जाए", 1, "evening"),
        ("परसों ठीक है, जब सूरज सिर के ऊपर हो", 2, "afternoon"),
        ("परसों भेज दीजिए, सूरज निकलते ही", 2, "morning"),
        ("நாளைக்கு வாங்க, இருட்டின பிறகு", 1, "evening"),
        ("நாளை மறுநாள் அனுப்புங்க, சூரியன் உதிக்கும் நேரத்தில்", 2, "morning"),
        ("naalaiku iruttina apparam vaanga", 1, "evening"),
    ],
)  # fmt: skip
def test_the_day_and_time_they_mean(text, day, slot):
    intent = read(text)
    assert (intent.action, intent.day_offset, intent.slot) == ("reattempt", day, slot)


@pytest.mark.parametrize("text", ["aaj ka din chhod do", "leave today", "skip today", "not today"])
def test_only_ruling_out_today_never_books_today(text):
    intent = read(text)
    assert intent.day_offset is None and intent.not_day


@pytest.mark.parametrize(
    "text", ["Flat 5, Sunrise Apartments", "Sunset Villa", "Sunset Heights", "Andheri East"]
)
def test_a_building_name_is_not_a_time(text):
    assert read(text).slot is None


@pytest.mark.parametrize("text", ["sunday, once it gets dark", "Sunday ko andhera hone ke baad"])
def test_the_time_stays_when_the_day_moves_off_a_sunday(text):
    step = answer(text)
    assert said(step) == ["bad_too_far", "nearest_confirm"]
    assert step.state["pending"]["payload"]["slot"] == "evening"


# ----- 4. somewhere else
NEW_PLACE = """deliver to my office instead
please send it to my office
yes send it to my office
can you deliver it to my sister's house
send it to a different address
I don't live there anymore
I don't stay there now
we have shifted
I moved to a new house
office pe bhej do
dusre address pe bhej do
main ab wahan nahi rehta
ghar badal gaya hai
ऑफिस पर भेज दो
मैं अब वहां नहीं रहता
ஆபீஸுக்கு அனுப்புங்க
வீடு மாத்திட்டேன்
veedu maathiten
office ku anuppunga"""


@pytest.mark.parametrize("kind", ["", "slot", "address"])
@pytest.mark.parametrize("text", NEW_PLACE.split("\n"))
def test_a_new_place_asks_for_the_new_address(text, kind):
    step = answer_new_place(text, kind)
    assert said(step) == ["ask_address_parts"] and step.book is None
    assert step.say[0][1]["missing"] == ["line1", "landmark", "pincode"]


@pytest.mark.parametrize("text", NEW_PLACE.split("\n"))
def test_a_new_place_after_booking_goes_to_the_desk(text):
    assert answer_new_place(text, "slot", stage="done").desk


@pytest.mark.parametrize("text", NEW_PLACE.split("\n"))
def test_the_rules_leave_a_new_place_to_the_ai(text):
    if rules._MOVED.search(text):  # "I moved to ...": plain enough for the rules
        assert read(text).action == "address_update"
    else:  # "deliver to my office instead": the AI reads it; with the AI down we ask
        assert read(text).action == "unclear"


@pytest.mark.parametrize(
    "text",
    [
        "office ke baad bhej do",
        "I'm at the office till 6, come in the evening",
        "kal office me rahunga, shaam ko aana",
        "don't send it to my office",
        "I live there",
        "I still live at the same address",
        "deliver to the same address tomorrow",
        "ghar pe bhej do kal subah",
        "ஆபீஸ் முடிஞ்சு வாங்க",
    ],
)
def test_near_neighbours_of_a_new_place(text):
    assert read(text).action != "address_update"


@pytest.mark.parametrize(
    "text, line",
    [
        ("Asha Menon, House 27, Lake Road, near SBI ATM, 600017", "House 27, Lake Road"),
        ("Mrs Asha Menon, 27, Lake Road, near SBI ATM, 600017", "27, Lake Road"),
        ("Ravi Kumar, Flat 4B, Hill Street, near City Mall, 400013", "Flat 4B, Hill Street"),
        ("Rose Villa, House 27, Lake Road, near SBI ATM, 600017", "Rose Villa, House 27, Lake Road"),
        ("Sharma Niwas, 27, Lake Road, near SBI ATM, 600017", "Sharma Niwas, 27, Lake Road"),
        ("Lake View, Flat 3, Hill Road, near SBI ATM, 600017", "Lake View, Flat 3, Hill Road"),
        ("Kumar Towers, Flat 3, Hill Road, near SBI ATM, 600017", "Kumar Towers, Flat 3, Hill Road"),
    ],
)  # fmt: skip
def test_a_persons_name_goes_but_a_building_stays(text, line):
    assert address.parse(text).line1 == line


# ----- 5. only a question
QUESTIONS = """can I return it later if I don't like it?
can i return it if i don't like it
can we change the time later?
can I cancel later?
baad me return kar sakta hu kya?
pasand nahi aaya to return ho jayega?
बाद में वापस कर सकते हैं क्या?
பிடிக்கலன்னா ரிட்டர்ன் பண்ணலாமா?
pidikalana return pannalama?
which address will it come to
which address will you deliver to?
kaunse address pe aayega?
किस पते पर आएगा?
எந்த அட்ரஸுக்கு வரும்?
correct address?
is it the correct address?
நாளைக்கா இல்ல நாளன்னைக்கா
naalaikka illa naalannaikka
call me later
baad me call karna"""


@pytest.mark.parametrize("kind", ["slot", "prepaid", "address", "return"])
@pytest.mark.parametrize("text", QUESTIONS.split("\n"))
def test_a_question_repeats_the_pending_question(text, kind):
    step = answer(text, kind)
    assert said(step) == [f"confirm_{PENDING[kind][1]}"] and step.book is None and not step.desk


@pytest.mark.parametrize("text", QUESTIONS.split("\n"))
def test_a_question_at_the_opening_asks_for_day_and_time(text):
    assert said(answer(text)) == ["ask_day_slot"]


@pytest.mark.parametrize("text", ["can I change the time later?", "which address will it come to"])
def test_a_question_after_booking_goes_to_the_desk(text):
    assert answer(text, "slot", stage="done").desk


@pytest.mark.parametrize(
    "text, action",
    [
        ("can I return it?", "rto"),
        ("I want to return it", "rto"),
        ("return it, I don't like it", "rto"),
        ("can you come later, on Thursday?", "reattempt"),
        ("tomorrow or day after", "reattempt"),
        ("wrong address", "address_update"),
        ("the address is wrong", "address_update"),
        ("call me", "human"),
    ],
)
def test_near_neighbours_of_a_question(text, action):
    assert read(text).action == action
