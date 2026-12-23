"""Masking and the promise guard."""

import pytest

from app.safety.mask import mask_phone, mask_text
from app.safety.promise_guard import breaks_promise_rule

KNOWN = [("Kavya Sharma", "[NAME]"), ("108, Civil Lines", "[ADDRESS]")]


@pytest.mark.parametrize(
    "text,hidden",
    [
        ("call me on 9167021521", "9167021521"),
        ("call +91 91670 21521 pls", "21521"),
        ("this is kavya, come tomorrow", "kavya"),
        ("Kavya Sharma here", "Sharma"),
        ("same address 108, Civil Lines", "Civil"),
        ("pincode 400021", "400021"),
        ("pin 400 021", "021"),
        ("पिनकोड ४०००२१", "४०००२१"),
        ("பின்கோடு 600020", "600020"),
        ("Flat 302, Shanti Apartments", "302"),
        ("H.No 14/2", "14"),
        ("mail a.b@gmail.com", "gmail"),
        ("send link to kavya123@okaxis", "okaxis"),
        ("मेरा नाम रमेश है", "रमेश"),
        ("pin is 40002", "40002"),
    ],
)
def test_personal_data_is_hidden(text, hidden):
    assert hidden not in mask_text(text, KNOWN)


@pytest.mark.parametrize(
    "text",
    [
        "Come tomorrow after 5 pm",
        "परसों शाम को",
        "20% discount do",
        "I am travelling till 25 Dec",
    ],
)
def test_ordinary_words_survive(text):
    assert mask_text(text, KNOWN) == text


def test_phone_display():
    assert mask_phone("9167021521") == "******1521"


@pytest.mark.parametrize(
    "text",
    [
        "We will refund you",
        "I can give 10% off",
        "10 percent discount for you",
        "Rs 50 off if you accept",
        "cash back milega",
        "free delivery next time",
        "We'll deliver it for free",
        "d i s c o u n t available",
        "paise wapas mil jayenge",
        "chhoot de denge",
        "आपको छूट मिलेगी",
        "पैसे वापस मिल जाएंगे",
        "मुफ्त डिलीवरी देंगे",
        "தள்ளுபடி தருகிறோம்",
        "இலவச டெலிவரி",
        "you will get compensation",
        "delivery charge waived... we waive it",
    ],
)
def test_promises_are_blocked(text):
    assert breaks_promise_rule(text)


@pytest.mark.parametrize(
    "text",
    [
        "Your parcel will come tomorrow evening.",
        "Are you free tomorrow for the delivery?",
        "कल शाम को डिलीवरी होगी",
        "நாளை மாலை டெலிவரி",
        "Please keep Rs 499 ready",
        "The courier is 100% confirmed for tomorrow",
    ],
)
def test_normal_staff_messages_pass(text):
    assert not breaks_promise_rule(text)
