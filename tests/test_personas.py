"""What four pretend-customer testers found (Hindi, Tamil, English, addresses), rule by rule.

Every list has its opposite: a brake that stops wrong actions must not stop the right ones.
"""

import pytest

from tests.test_meaning import answer, read


def opposite(bad, good):
    return [(t, False) for t in bad.strip().split("\n")] + [
        (t, True) for t in good.strip().split("\n")
    ]


# ----- a return needs a clear yes
RETURN = opposite(
    """I don't want to return it
Yes, I don't want to return it
ok, I do not want to return
I don't want to send it back
yes, I don't want to cancel
No return please
Why would I return it?
why should I return it
I don't think I should return it
I won't return it
yes I will keep it, no return
ok I'll take it
bring it again
yes send it again
don't cancel
do not send it back
return mat karo
wapas mat bhejo
haan main rakh lunga
wapas kyun
haan dobara bhejo
रिटर्न मत करो
वापस क्यों
हाँ मैं रख लूंगा
ரிட்டர்ன் பண்ணாதீங்க
ரிட்டர்ன் செய்யாதீங்க
ரிட்டர்ன் எடுக்காதீங்க
ரிட்டர்ன் போடாதீங்க
திருப்பி எடுத்துட்டு போகாதீங்க
திருப்பி அனுப்ப வேண்டாம்
ஆமா நான் வாங்கிக்கிறேன்
சரி வாங்கிக்கறேன்
சரி நான் எடுத்துக்கிறேன்
சரி திரும்ப கொண்டு வாங்க
திரும்ப அனுப்புங்க எனக்கு
thirupi anuppa vendam
thiruppi anuppadheenga
cancel vendam
rto vendam
vendam return pannadheenga
sari eduthukiren
sari thirumba kondu vaanga
illa vendam, naane vechukuren""",
    """yes
yes, return it
yes return it please
return it
cancel it
take it back
I don't want it, return it
yes I don't want it
haan
haan wapas bhej do
haan return kar do
wapas le jao
nahi chahiye, wapas le jao
हाँ वापस भेज दो
वापस ले जाओ
ஆமா
ஆமா திருப்பி அனுப்புங்க
ரிட்டர்ன் பண்ணுங்க
எனக்கு வேண்டாம்
enakku vendam
aama return pannunga
thiruppi anuppunga
no, return it""",
)


@pytest.mark.parametrize("text, books", RETURN)
def test_a_return_needs_a_clear_yes(text, books):
    step = answer(text, "return")
    assert bool(step.book) == books


# ----- a STOP is about every message
STOPS = opposite(
    """Don't call my office number, call my mobile
Don't text my wife's number again, use mine
Don't call me after 9 pm. Tomorrow morning is ok
Deliver tomorrow evening and don't call my wife
Don't call when I'm in office. Deliver Friday evening
Don't contact the neighbour, bring it to me tomorrow evening
Don't call between 2 and 4, baby sleeps. Friday morning
Come tomorrow morning and stop calling me again and again
Stop calling at night, deliver tomorrow morning
Please stop spamming, bring it tomorrow morning
don't message me, call me
don't call me, message me
message mat karo call karo
msg mat karo, phone karo
call mat karo message karo
whatsapp mat karo call kar lo
message mat bhejo, kal shaam ko parcel bhejo
मैसेज मत करो, फोन करो
कॉल मत करो, मैसेज करो
கால் வேண்டாம், மெசேஜ் பண்ணுங்க
போன் வேண்டாம், மெசேஜ் அனுப்புங்க
கால் பண்ணாதீங்க, வாட்ஸ்அப் பண்ணுங்க
போன் பண்ண வேண்டாம், நாளைக்கு காலைல வாங்க
போன் பண்ணாதீங்க குழந்தை தூங்குது, நாளைக்கு மாலை வாங்க
call pannadheenga meeting la iruken""",
    """STOP
stop messaging me
don't message me
never message me again
stop sending me messages
Stop messaging and cancel the order
please don't text me again
no more messages please
No further messages please
No further texts from you please
I don't want any communication from Dellivery
I don't want any more contact from you
I don't want contact with your company
I don't wish to receive any further communication
Please take my number off your list
remove my number
Lose my number
Cease all communication
dnd
dont sned me mesages
stp msging me
unsubscribe
message mat karo
aapke message se tang aa gaya hu, band karo
mera number hata do
मुझे मैसेज मत करो
मैसेज बंद करो
மெசேஜ் அனுப்பாதீங்க
சும்மா மெசேஜ் அனுப்பிட்டே இருக்காதீங்க
இந்த நம்பருக்கு அனுப்பாதீங்க
inime contact pannadheenga
contact panna vendam
message panradha niruthunga
sms anuppadhe
en number eduthudunga
call um vendam message um vendam
call message edhuvum vendam""",
)


@pytest.mark.parametrize("kind", ["", "return"])
@pytest.mark.parametrize("text, stops", STOPS)
def test_a_stop_is_about_every_message(text, stops, kind):
    assert answer(text, kind).opt_out == stops


@pytest.mark.parametrize(
    "text, day, slot",
    [
        ("Don't call me after 9 pm. Tomorrow morning is ok", 1, "morning"),
        ("Deliver tomorrow evening and don't call my wife", 1, "evening"),
        ("Don't call when I'm in office. Deliver Friday evening", 3, "evening"),
        ("Don't call between 2 and 4, baby sleeps. Friday morning", 3, "morning"),
        ("போன் பண்ண வேண்டாம், நாளைக்கு காலைல வாங்க", 1, "morning"),
    ],
)
def test_the_day_beside_a_dont_call_is_read(text, day, slot):
    intent = read(text)
    assert (intent.action, intent.day_offset, intent.slot) == ("reattempt", day, slot)


# ----- "yes, but" is never a yes
YES_BUT = opposite(
    """yes but not tomorrow
yes but I can't
ok but I have a doubt
haan lekin main nahi hu
haan par ek problem hai
हाँ लेकिन मैं नहीं हूँ
ஆமா ஆனா முடியாது
aama aana mudiyathu
ama aana mudiyala
yes aana mudiyathu
aama aana venaam
aama aana doubt dhan
aama aana bayama iruku
aama aana veedu maariten
aama aana pakkathu veedu
aama aana bill venum
sari aana mudiyathu
aama aanaal mudiyathu""",
    """yes
haan
aama
haan aana
haan time pe aana
haan jaldi aana
aama sari""",
)


@pytest.mark.parametrize("kind", ["slot", "address", "prepaid", "return"])
@pytest.mark.parametrize("text, books", YES_BUT)
def test_yes_but_is_never_a_yes(text, books, kind):
    if books and "aana" in text and kind != "slot":
        pytest.skip("'yes, come' answers only the delivery question")
    assert bool(answer(text, kind).book) == books


# ----- two days or two times: the one they ask for, or else we ask. Never a guess.
@pytest.mark.parametrize(
    "text, day, slot",
    [
        ("main abhi Delhi me hu, shukravar raat ko lautunga, shanivar subah bhej do", 4, "morning"),
        ("maine bola tha friday, phir bhi aaj aa gaye! friday shaam ko hi aana", 3, "evening"),
        ("kal nikal raha hu gaon ke liye, aaj hi bhej do shaam se pehle", 0, "afternoon"),
        ("कल घर में शादी है, शुक्रवार सुबह भेजो", 3, "morning"),
        ("salary friday ko aayegi, saturday subah aana", 4, "morning"),
        ("parso shaadi me jana hai, kal subah hi bhej do", 1, "morning"),
        ("thursday ko exam hai, friday ko dopahar me bhejna", 3, "afternoon"),
        ("kal mat bhejna, shukravar subah bhej do", 3, "morning"),
        ("subah office jata hu, kal shaam ko bhejna", 1, "evening"),
        ("सुबह ऑफिस जाता हूँ, कल शाम को भेजना", 1, "evening"),
        ("dopahar me sota hu, kal shaam ko bhejna", 1, "evening"),
        ("subah ghar pe koi nahi hota, kal shaam ko bhejna", 1, "evening"),
        ("வெள்ளிக்கிழமை திரும்பி வருவேன், சனிக்கிழமை மாலை வாங்க", 4, "evening"),
        ("நாளைக்கு ஊருக்கு போறேன், வெள்ளிக்கிழமை மாலை வாங்க", 3, "evening"),
        ("வெள்ளிக்கிழமை வேலை இருக்கு, சனிக்கிழமை காலை வாங்க", 4, "morning"),
        ("naalaikku office iruku, friday kaalaila vaanga", 3, "morning"),
        ("tomorrow is difficult, friday evening vaanga", 3, "evening"),
        ("My exam is tomorrow, please deliver on Friday evening", 3, "evening"),
        ("Salary comes on Friday, please come Saturday evening", 4, "evening"),
        ("No cash today but I will have it Friday evening", 3, "evening"),
        ("Today my shop is closed, Friday morning please", 3, "morning"),
        ("He told me tomorrow morning. Please make it Friday evening", 3, "evening"),
        ("I'm travelling tomorrow. Friday afternoon works", 3, "afternoon"),
        ("Early evening tomorrow please", 1, "evening"),
        ("Reception was shut for lunch. Try tomorrow before noon", 1, "morning"),
        ("The kids nap in the afternoon, tomorrow morning is best", 1, "morning"),
        ("I finish my morning shift at 2, come tomorrow evening", 1, "evening"),
        ("I open the shop at 10 am. Tomorrow at 5 pm is good", 1, "evening"),
        ("tomorrow or Friday evening", 1, "evening"),
        ("day after tomorrow evening", 2, "evening"),
        ("tomorrow morning", 1, "morning"),
    ],
)
def test_the_day_they_ask_for(text, day, slot):
    intent = read(text)
    assert (intent.action, intent.day_offset, intent.slot) == ("reattempt", day, slot)


@pytest.mark.parametrize(
    "text",
    [
        "tomorrow my cousin lands, friday we rest",
        "friday evening tomorrow morning",
        "kal didi, friday bhaiya",
        "நாளைக்கு அக்கா, வெள்ளிக்கிழமை அண்ணா",
    ],
)
def test_two_days_and_no_telling_which_asks(text):
    assert read(text).day_offset is None and read(text).two_times
    step = answer(text, "slot")  # even over a day we had read back
    assert step.book is None and step.state["pending"] is None


@pytest.mark.parametrize(
    "text", ["yes, tomorrow or friday?", "yes friday evening tomorrow morning"]
)
def test_two_days_beside_a_yes_never_book(text):
    assert answer(text, "slot").book is None


# ----- days and times in Roman letters, short dates, typos; a floor is never a date
@pytest.mark.parametrize(
    "text, day, slot",
    [
        ("24 ko shaam", 2, "evening"),
        ("25 ko subah bhejna", 3, "morning"),
        ("velli kelamai kaalaila", 3, "morning"),
        ("sani kizhamai maalai", 4, "evening"),
        ("naalanaikku kaalaila anuppunga", 2, "morning"),
        ("naalaikku adutha naal kaalaila", 2, "morning"),
        ("நாளைக்கு அடுத்த நாள் காலை", 2, "morning"),
        ("naalaikku mathiyam", 1, "afternoon"),
        ("naalaikku saayndharam", 1, "evening"),
        ("Thrusday evening", 2, "evening"),
        ("frday evening", 3, "evening"),
        ("saterday morning", 4, "morning"),
        ("jumme ko subah", 3, "morning"),
        ("shanichar shaam", 4, "evening"),
        ("बृहस्पतिवार सुबह", 2, "morning"),
        ("2nd floor pe rehta hu, kal shaam bhejo", 1, "evening"),
    ],
)
def test_days_and_times_people_type(text, day, slot):
    intent = read(text)
    assert (intent.day_offset, intent.slot) == (day, slot)


@pytest.mark.parametrize(
    "text",
    [
        "mera ghar 2nd floor pe hai",
        "1st floor pe aana, lift nahi hai",
        "25th floor pe hu",
        "4th cross road pe hu",
        "it's on the 3rd floor",
        "add 3rd floor also",
        "sorry for the late reply",
    ],
)
def test_a_floor_or_a_late_reply_is_no_time(text):
    assert (read(text).day_offset, read(text).slot) == (None, None)


# ----- privacy: an address the parser did not read is still masked before the AI or the log
@pytest.mark.parametrize(
    "text, leaked",
    [
        ("the street is Nehru Street", "Nehru"),
        ("I'm on Gandhi Nagar, near the bank", "Gandhi"),
        ("Sunset Heights, block B", "Sunset"),
        ("ok it's the 3rd cross, Indiranagar", "Indiranagar"),
    ],
)
def test_an_address_the_parser_does_not_read_is_masked(text, leaked):
    from app.agent import address
    from app.safety.mask import mask_text

    masked = mask_text(address.hide(text, address.parse(text)))
    assert leaked not in masked and "[ADDRESS]" in masked
