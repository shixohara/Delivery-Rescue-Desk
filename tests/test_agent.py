"""How the agent reads messages: addresses given in pieces, corrections, Tamil wordings."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app import service
from app.agent import address, rules, state_machine
from app.agent.language import detect
from app.safety.mask import mask_text

TODAY = date(2026, 12, 23)
ALL = frozenset(address_part for address_part in ("line1", "landmark", "pincode"))


def action(text, expecting=frozenset()):
    return rules.read(text, TODAY, expecting).action


@pytest.mark.parametrize(
    "text, line1",
    [
        ("house 7, Tilak Lane", "house 7, Tilak Lane"),
        ("C-4 Ganga Apartment, Link Road", "C-4 Ganga Apartment, Link Road"),
        ("मकान 12, राम नगर", "मकान 12, राम नगर"),
        ("எண் 45, காந்தி தெரு", "எண் 45, காந்தி தெரு"),
        ("my new place is 14/2 Temple Street", "14/2 Temple Street"),
    ],
)
def test_a_house_number_is_not_a_short_pincode(text, line1):
    parts = address.parse(text, ALL)
    assert (parts.line1, parts.bad_pincode) == (line1, None)


@pytest.mark.parametrize("text", ["123", "pin 560", "pincode is 56"])
def test_a_really_short_pincode_is_still_rejected(text):
    assert address.parse(text, ALL).bad_pincode


@pytest.mark.parametrize(
    "text",
    [
        "14/2 Temple Street",
        "Door 5-8-11 Lake View Road",
        "17 Gandhi Nagar, 2nd Street",
        "10 Marine Lines Road",
        "5 Janpath Road",
    ],
)
def test_numbers_in_an_address_are_not_dates_or_times(text):
    assert action(text, ALL) == "address_update"


@pytest.mark.parametrize(
    "text, offset, slot",
    [
        ("25 dec ko bhejna", 2, None),
        ("main 25th ko ghar pe rahunga", 2, None),
        ("deliver on 24/12 evening", 1, "evening"),
        ("kal 5 baje flat pe aana", 1, "evening"),
    ],
)
def test_real_dates_still_work_when_we_asked_for_an_address(text, offset, slot):
    got = rules.read(text, TODAY, ALL)
    assert (got.action, got.day_offset, got.slot) == ("reattempt", offset, slot)


@pytest.mark.parametrize(
    "text, landmark",
    [
        ("12 Lake Road, Sai Baba temple ke opposite, 560038", "Sai Baba temple"),
        ("12 Lake Road, Canara Bank opposite la, 560038", "Canara Bank"),
        ("12 Lake Road, GRT hotel pakkathula, 560038", "GRT hotel"),
        ("எண் 4, பாரதி தெரு, முருகன் கோவில் பக்கத்துல, 600020", "முருகன் கோவில்"),
        ("12 Lake Road, opposite Le Meridien, 560038", "Le Meridien"),
    ],
)
def test_landmark_wordings(text, landmark):
    assert address.parse(text, ALL).landmark == landmark


@pytest.mark.parametrize(
    "text, line1",
    [
        ("Flat 9, Hill Road, landmark SBI, pin 400050. Upar wali bell bajana", "Flat 9, Hill Road"),
        ("मकान 9, राम नगर, लैंडमार्क मंदिर, पिन 800012। गली से फोन करना", "मकान 9, राम नगर"),
    ],
)
def test_chatter_after_the_pincode_is_not_part_of_the_address(text, line1):
    assert address.parse(text, ALL).line1 == line1


def test_landmark_in_a_sentence_after_the_pincode_is_kept():
    parts = address.parse("Flat 9, Hill Road, 400050. Near City Mall", ALL)
    assert (parts.line1, parts.landmark) == ("Flat 9, Hill Road", "City Mall")


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("COD வேண்டாம், ஆன்லைன்ல கட்டுறேன்", "prepaid"),
        ("cash nahi chahiye, upi link bhejo", "prepaid"),
        ("பார்சல் வேண்டாம்", "rto"),
        ("ரிட்டர்ன் பண்ணுங்க", "rto"),
        ("எனக்கு தேவையில்ல", "rto"),
        ("என் நம்பரை லிஸ்ட்ல இருந்து எடுத்துடுங்க", "opt_out"),
        ("ini message panna vendam", "opt_out"),
        ("ஃப்ரீயா டெலிவரி பண்ணுங்க", "discount"),
        ("parcel already vandhuduchu", "dispute"),
        ("இப்ப சரியா இருக்கு", "confirm"),
        ("ஆமா மாத்துங்க", "confirm"),
        ("parcel vendam", "rto"),
        ("stop wasting my time", "abuse"),
        ("நாளை ஃப்ரீயா இருக்கேன்", "reattempt"),  # free tomorrow, not free of cost
        ("कल शाम फ्री हूँ", "reattempt"),
    ],
)
def test_wordings(text, wanted):
    assert action(text) == wanted


def test_no_call_in_the_morning_is_not_an_opt_out_or_a_return():
    assert action("kaalaila call panna vendam") not in ("opt_out", "rto")


@pytest.fixture
def chat(tms):
    """Start an ADDRESS_ISSUE chat; returns say() and the bookings the TMS recorded."""
    awb = next(e["awb"] for e in tms.events if e["reason_code"] == "ADDRESS_ISSUE")
    cid, _ = service.start_for_awb(awb, "key")

    def say(*texts):
        for text in texts:
            service.handle_customer_message(cid, text)
        return [(a, p) for _, a, p in tms.applied]

    return say


def saved(line1, landmark="SBI ATM", pincode="400050"):
    return [("address_update", {"line1": line1, "landmark": landmark, "pincode": pincode})]


def test_address_in_pieces(chat):
    assert chat("Flat 6, Hill Road", "SBI ATM ke paas", "400050") == []
    assert chat("yes") == saved("Flat 6, Hill Road")


@pytest.mark.parametrize(
    "fix, line1",
    [
        ("no, flat no is 26 not 62", "Flat 26, Hill Road"),
        ("nahi, flat 62 nahi 162 hai", "Flat 162, Hill Road"),
        ("இல்ல, பிளாட் 62 இல்ல 63", "Flat 63, Hill Road"),
        ("no, Flat 62/3, Lake Road", "Flat 62/3, Lake Road"),  # a new line, not a number swap
    ],
)
def test_correcting_the_house_number(chat, fix, line1):
    assert chat("Flat 62, Hill Road, near SBI ATM, 400050", fix) == []
    assert chat("yes") == saved(line1)


def test_correcting_the_number_before_the_address_is_complete(chat):
    chat("Flat 62, Hill Road", "sorry flat 26 not 62", "SBI ATM ke paas", "400050")
    assert chat("yes") == saved("Flat 26, Hill Road")


@pytest.mark.parametrize(
    "text",
    [
        "I don't want these messages",
        "i dont want any more messages from you",
        "do not want to receive texts",
        "I don't want to be contacted",
        "band karo ye sab messages",
        "bandh kar do yeh msgs",
        "mat bhejo ye sab messages",
        "बंद करो ये सब मैसेज",
    ],
)
def test_more_ways_to_say_stop(text):
    assert action(text) == "opt_out"


@pytest.mark.parametrize(
    "text",
    [
        "I don't want this parcel",
        "I don't want it",
        "don't want to miss the delivery, send tomorrow evening",
        "stop wasting my time",
        "no need to call, just deliver tomorrow morning",
    ],
)
def test_these_are_not_stop(text):
    assert action(text) != "opt_out"


@pytest.mark.parametrize(
    "text, line1, landmark, pincode",
    [
        (
            "I live at 14 Palm Grove, 3rd Cross, right behind Apollo Pharmacy, 560038",
            "14 Palm Grove, 3rd Cross",
            "Apollo Pharmacy",
            "560038",
        ),
        (
            "1104, Prestige Heights, Main Road, next to Forum Mall, 560038",
            "1104, Prestige Heights, Main Road",
            "Forum Mall",
            "560038",
        ),
        (
            "House 8, Temple Road, near Ganga Sweets, 226010. Call me on 9845012345",
            "House 8, Temple Road",
            "Ganga Sweets",
            "226010",
        ),
        (
            "Plot 77, Saket Colony, thane ke theek peeche, 110016",
            "Plot 77, Saket Colony",
            "thane",
            "110016",
        ),
        (
            "flat no. 5, Rose Villa, Hill Road, Ganesh Temple, 400050",
            "flat no 5, Rose Villa, Hill Road",
            "Ganesh Temple",
            "400050",
        ),
        (
            "Flat five, Rose Villa, 2 min from SBI ATM, 400050",
            "Flat 5, Rose Villa",
            "SBI ATM",
            "400050",
        ),
        (
            "मकान 5 गांधी नगर राम मंदिर के पास 302018",
            "मकान 5 गांधी नगर",
            "राम मंदिर",
            "302018",
        ),
    ],
)
def test_ways_people_write_an_address(text, line1, landmark, pincode):
    parts = address.parse(text, ALL)
    assert (parts.line1, parts.landmark, parts.pincode) == (line1, landmark, pincode)


@pytest.mark.parametrize(
    "fix, line1, landmark, pincode",
    [
        ("the landmark is wrong, it's City Mall", "Flat 6, Hill Road", "City Mall", "400050"),
        ("landmark galat hai, City Mall hai", "Flat 6, Hill Road", "City Mall", "400050"),
        ("लैंडमार्क गलत है, स्टेट बैंक है", "Flat 6, Hill Road", "स्टेट बैंक", "400050"),
        ("wrong flat number, it's 16", "Flat 16, Hill Road", "SBI ATM", "400050"),
        ("only the pincode is wrong, 400051", "Flat 6, Hill Road", "SBI ATM", "400051"),
    ],
)
def test_correcting_one_part_before_the_yes(chat, fix, line1, landmark, pincode):
    assert chat("Flat 6, Hill Road, near SBI ATM, 400050", fix) == []
    assert chat("yes") == saved(line1, landmark, pincode)


def test_saying_a_part_is_wrong_asks_for_it_again(chat):
    text = "Flat 6, Hill Road, near SBI ATM, 400050"
    assert chat(text, "the landmark is wrong", "yes") == []
    assert chat("City Mall", "yes") == saved("Flat 6, Hill Road", "City Mall")


@pytest.mark.parametrize(
    "first, second, line1",
    [
        ("House number is 45", "Gandhi Street, near SBI ATM", "House number 45, Gandhi Street"),
        ("Gandhi Street, near SBI ATM", "house 45", "house 45, Gandhi Street"),
    ],
)
def test_number_and_street_in_two_messages(chat, first, second, line1):
    assert chat(first, second, "400050", "yes") == saved(line1)


@pytest.mark.parametrize(
    "text, private",
    [
        (
            "Flat 204, Lotus Towers\nLink Road\nNear Infinity Mall\n400021",
            "Lotus Link Infinity 204",
        ),
        ("ghar number 88 hai, Laxmi Nagar, metro gate 3 ke paas, 110016", "88 Laxmi metro"),
        (
            "The address is 19/2, Nehru Street, close to City Mall, Chennai 600020",
            "19/2 Nehru City",
        ),
        ("no, plot no is 16 not 61", "16 61"),
        ("Gandhi Street", "Gandhi"),
    ],
)
def test_a_tidied_address_is_still_fully_masked(text, private):
    masked = mask_text(address.hide(text, address.parse(text, ALL)))
    assert not [word for word in private.split() if word in masked], masked


@pytest.mark.parametrize(
    "text, pin",
    [
        ("Flat 16, Gandhi Nagar, pin 400021", "400021"),
        ("Flat 16, Gandhi Nagar, 400 021", "400021"),
        ("Flat 16, Gandhi Nagar, 400-021", "400021"),
        ("Flat 16, Gandhi Nagar, 40002", "40002"),
    ],
)
def test_a_pincode_is_masked_however_it_is_written(text, pin):
    hidden = address.hide(text, address.parse(text))
    assert pin not in mask_text(hidden), hidden
    assert "PINCODE" in mask_text(hidden), hidden


def test_a_phone_country_code_is_not_read_as_a_house_number():
    parts = address.parse("Plot no is 16, not 61, my number is +91 9876543210")
    assert parts.numbers == ("16", "61")
    assert parts.number_fix


@pytest.mark.parametrize("current", ["en", "hinglish", "hi", "ta"])
@pytest.mark.parametrize(
    "text",
    [
        "Flat 1104, Prestige Heights, Main Road, right behind Apollo Pharmacy, 400050",
        "12, Apna Ghar Society, near the temple, 400050",
        "main gate",
        "do",
    ],
)
def test_an_address_or_one_doubtful_word_does_not_change_the_language(text, current):
    assert detect(text, current) == current


@pytest.mark.parametrize(
    "text, current, wanted",
    [
        ("main ghar par hu", "en", "hinglish"),
        ("kal aana", "en", "hinglish"),
        ("kar do", "en", "hinglish"),
        ("please come tomorrow", "hinglish", "en"),
        ("thanks bhai", "en", "en"),
        ("naalaikku vaanga", "en", "ta"),
    ],
)
def test_real_messages_still_switch_the_language(text, current, wanted):
    assert detect(text, current) == wanted


MONDAY = date(2026, 12, 21)


@pytest.mark.parametrize(
    "text, day, slot",
    [
        ("not in the morning, evening please", None, "evening"),
        ("evening not morning", None, "evening"),
        ("not in the morning", None, None),
        ("tomorrow but not in the morning", 1, None),
        ("don't come in the morning come in the evening", None, "evening"),
        ("nobody is home in the morning so come in the evening", None, "evening"),
        ("tomorrow I'm out, come Monday", 7, None),
        ("tomorrow I won't be home in the morning", 1, None),
        ("morning doesn't work for me, afternoon is fine", None, "afternoon"),
        ("ghar ke andar koi nahi hota subah, shaam ko aana", None, "evening"),
        ("subah koi nahi hota shaam ko aana", None, "evening"),
        ("shaam ko aana, subah nahi", None, "evening"),
        ("mat aana subah", None, None),
        ("subah ghar par koi nahi hota", None, None),
        ("kal subah nahi, shaam ko aana", 1, "evening"),
        ("kal main bahar hu, aaj shaam ko bhejo", 0, "evening"),
        ("सुबह नहीं", None, None),
        ("शाम को आना, सुबह मत आना", None, "evening"),
        ("घर पर कोई नहीं होता सुबह, शाम को आइए", None, "evening"),
        ("morning la vendam", None, None),
        ("காலையில் வேண்டாம், மாலையில் வாங்க", None, "evening"),
        ("வீட்ல யாரும் இல்ல காலையில, மாலை வாங்க", None, "evening"),
        ("நாளைக்கு முடியாது, இன்று மாலை வாங்க", 0, "evening"),
        # a "no" about something else
        ("why don't you come in the morning", None, "morning"),
        ("no, morning", None, "morning"),
        ("nahi, subah aana", None, "morning"),
        ("nahi subah aana", None, "morning"),
        ("नहीं, सुबह आना", None, "morning"),
        ("இல்ல, காலையில வாங்க", None, "morning"),
        ("tomorrow morning no problem", 1, "morning"),
        ("kal subah aana call mat karna", 1, "morning"),
        ("don't come before evening", None, "evening"),
        ("no UPI tomorrow evening cash", 1, "evening"),
    ],
)
def test_a_time_they_rule_out_is_not_the_time_they_want(text, day, slot):
    assert rules.find_when(text, MONDAY) == (day, slot)


def test_refusing_a_time_is_not_refusing_the_parcel():
    assert action("morning la vendam") not in ("rto", "reattempt")
    assert action("parcel vendam") == "rto"
    assert not rules.read("ok but not in the morning", MONDAY).yes


@pytest.mark.parametrize(
    "refusal, slot",
    [
        ("not in the morning", "morning"),
        ("ok but not in the morning", "morning"),
        ("subah nahi", "morning"),
        ("शाम को नहीं", "evening"),
    ],
)
def test_a_time_they_rule_out_is_not_offered_again(tms, refusal, slot):
    awb = next(e["awb"] for e in tms.events if e["reason_code"] == "CUSTOMER_NOT_REACHABLE")
    cid, _ = service.start_for_awb(awb, "key")
    service.handle_customer_message(cid, f"day after tomorrow {slot}")
    service.handle_customer_message(cid, refusal)
    service.handle_customer_message(cid, "yes")
    assert tms.applied == []
    service.handle_customer_message(cid, "afternoon")
    service.handle_customer_message(cid, "yes")
    assert [(a, p["slot"]) for _, a, p in tms.applied] == [("reattempt", "afternoon")]


def _reply(text, hour, minute=0, state=None):
    """One message at a given India time on Monday 28 Dec 2026; returns the step."""
    now = datetime(2026, 12, 28, hour, minute, tzinfo=ZoneInfo("Asia/Kolkata"))
    ctx = state_machine.Context("CUSTOMER_NOT_REACHABLE", "Plum", "Kurta", "en", now)
    state = state or state_machine.new_state("CUSTOMER_NOT_REACHABLE")
    return state_machine.step(state, rules.read(text, now.date()), address.parse(text), ctx)


@pytest.mark.parametrize(
    "text, hour, day, slot",
    [
        ("I'll be back in 3 hours, can I get it in 3 hours?", 10, "2026-12-28", "afternoon"),
        ("after 2 hours", 15, "2026-12-28", "evening"),  # not "2 o'clock"
        ("in an hour", 9, "2026-12-28", "morning"),
        ("within an hour", 9, "2026-12-28", "morning"),
        ("3 ghante baad aana", 13, "2026-12-28", "evening"),
        ("3 घंटे बाद", 10, "2026-12-28", "afternoon"),
        ("3 மணி நேரம் கழித்து", 10, "2026-12-28", "afternoon"),
        ("in 30 minutes", 11, "2026-12-28", "afternoon"),  # the morning is nearly over
        ("in 24 hours", 10, "2026-12-29", "morning"),
    ],
)
def test_in_some_hours_is_counted_from_now(text, hour, day, slot):
    step = _reply(text, hour)
    assert step.book is None  # read back first
    assert step.state["pending"]["payload"] == {"date": day, "slot": slot}


def test_hours_that_end_late_at_night_ask_about_the_next_day():
    step = _reply("in 4 hours", 19)
    assert step.state["pending"] is None
    assert step.say == [("ask_slot", {"date": "2026-12-29"})]


@pytest.mark.parametrize("text", ["can I get it later?", "later", "baad mein", "बाद में", "அப்புறம்"])
def test_later_asks_when(text):
    assert _reply(text, 10).say == [("ask_day_slot", {})]
    offered = _reply("tomorrow morning", 10).state
    assert _reply(text, 10, state=offered).say == [("ask_day_slot", {})]  # not the same offer


def test_waiting_for_hours_is_not_a_request():
    assert rules.read("I waited 3 hours", date(2026, 12, 28)).in_hours is None


def test_hindi_past_words_do_not_match_inside_english_ones():
    intent = rules.read("please send it tomorrow morning this time", TODAY)
    assert (intent.day_offset, intent.slot) == (1, "morning")
