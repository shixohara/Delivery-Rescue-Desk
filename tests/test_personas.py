"""What four pretend-customer testers found (Hindi, Tamil, English, addresses), rule by rule.

Every list has its opposite: a brake that stops wrong actions must not stop the right ones.
"""

import pytest

from tests.test_meaning import answer, read, said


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
