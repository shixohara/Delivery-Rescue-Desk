"""The web screens: login, console, customer chat."""

from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import clock, config, db, service
from app.agent import rules
from app.ledger.models import (
    Base,
    Booking,
    BrandSetting,
    Conversation,
    Message,
    Shipment,
    Tenant,
    TimelineEvent,
    Usage,
)
from app.web import auth, chat, console, queries

START = clock.now() - timedelta(hours=5)


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'web.db').as_posix()}")
    monkeypatch.setenv("CONSOLE_PASSWORD", "test-password")
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SECURE_COOKIES", "false")
    config.get_settings.cache_clear()
    db.get_engine.cache_clear()
    auth._failures.clear()
    Base.metadata.create_all(db.get_engine())
    app = FastAPI()
    for module in (auth, chat, console):
        app.include_router(module.router)
    with db.session() as s:
        s.add(Tenant(id=1, key_hash="pilot", api_key="x", is_pilot=True))
        s.add(Tenant(id=2, key_hash="grader", api_key="y", is_pilot=False))
    yield TestClient(app, follow_redirects=False)
    db.get_engine().dispose()
    config.get_settings.cache_clear()
    db.get_engine.cache_clear()


def add(n, *, tenant=1, says=("agent",), minutes=None, heard_after=600, **over):
    """One shipment with its conversation. Returns the conversation id."""
    ship = {"reason_code": "CUSTOMER_NOT_REACHABLE", "brand": "Plum", "city": "Pune"}
    ship |= {k: over.pop(k) for k in list(over) if k in ("reason_code", "brand", "city")}
    talk = {"language": "en", "status": "active"} | over
    if minutes is not None:
        talk["resolved_at"] = START + timedelta(minutes=minutes)
    with db.session() as s:
        shipment = Shipment(
            tenant_id=tenant,
            ndr_id=f"NDR{n}",
            awb=f"AWB{n:03}",
            customer_hash=f"h{n}",
            phone_masked="98******21",
            customer_name="Kavya Sharma",
            address_line="108, Civil Lines",
            attempted_at=START - timedelta(minutes=heard_after),
            created_at=START,
            **ship,
        )
        s.add(shipment)
        s.flush()
        s.add(
            Conversation(
                id=f"c{n}",
                token=f"token{n}",
                shipment_id=shipment.id,
                started_at=START,
                **talk,
            )
        )
        s.flush()
        for sender in says:
            s.add(
                Message(
                    conversation_id=f"c{n}",
                    sender=sender,
                    text_masked=f"{sender} says {n}",
                    created_at=START + timedelta(minutes=1),
                )
            )
    return f"c{n}"


def login(web) -> dict:
    """Logs in and returns the header every console POST needs."""
    answer = web.post("/login", data={"name": "Priya", "password": "test-password"})
    assert (answer.status_code, answer.headers["location"]) == (303, "/console")
    return {"X-CSRF-Token": auth.read_session(web.cookies[auth.COOKIE]).csrf}


# --- Login ----------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/console", "/console/live", "/console/brands", "/console/c/c1"])
def test_console_needs_login(web, path):
    answer = web.get(path)
    assert answer.status_code == 303
    assert answer.headers["location"].startswith("/login")
    assert web.get(path, headers={"HX-Request": "true"}).headers["HX-Redirect"] == "/login"


def test_wrong_password_then_throttle(web):
    for _ in range(auth.MAX_FAILURES):
        answer = web.post("/login", data={"name": "Priya", "password": "nope"})
        assert answer.status_code == 401
        assert auth.COOKIE not in answer.cookies
    answer = web.post("/login", data={"name": "Priya", "password": "test-password"})
    assert answer.status_code == 429


@pytest.mark.parametrize("missing", ["CONSOLE_PASSWORD", "SESSION_SECRET"])
def test_console_stays_locked_without_settings(web, monkeypatch, missing):
    monkeypatch.setenv(missing, "")
    config.get_settings.cache_clear()
    answer = web.post("/login", data={"name": "Priya", "password": ""})
    assert answer.status_code == 503
    assert missing in answer.text
    assert web.get("/console").status_code == 303


def test_forged_and_expired_sessions_are_refused(web, monkeypatch):
    cookie = auth.make_session("Priya")
    assert auth.read_session(cookie).name == "Priya"
    for bad in (cookie + "0", "x" + cookie, "nonsense", "é.é", ""):
        assert auth.read_session(bad) is None
    monkeypatch.setattr(auth.time, "time", lambda: clock.now().timestamp() + 13 * 3600)
    assert auth.read_session(cookie) is None


def test_login_only_returns_to_our_own_pages(web):
    form = {"name": "P", "password": "test-password", "next": "//evil.example"}
    assert web.post("/login", data=form).headers["location"] == "/console"


def test_posts_need_the_csrf_token(web, monkeypatch):
    add(1)
    called = []
    monkeypatch.setattr(service, "take_over", lambda *a: called.append(a))
    csrf = login(web)
    assert web.post("/console/c/c1/take-over").status_code == 403
    assert web.post("/logout").status_code == 403
    assert not called
    assert (
        web.post("/console/c/c1/take-over", headers=csrf, data={"confirm": "yes"}).status_code
        == 200
    )
    assert called == [("c1", "Priya")]
    assert web.post("/logout", data={"csrf": csrf["X-CSRF-Token"]}).status_code == 303
    assert web.get("/console").status_code == 303


# --- Console --------------------------------------------------------------------------


def test_personal_data_never_reaches_the_console(web):
    add(1, status="desk", desk_reason="human_requested")
    with db.session() as s:
        payload = {"line1": "108, Civil Lines", "pincode": "400013"}
        s.add(
            Booking(
                idempotency_key="k", tenant_id=1, conversation_id="c1", ndr_id="NDR1",
                awb="AWB001", action="address_update", payload=payload, status="sent", attempts=2,
            )
        )  # fmt: skip
        s.add(TimelineEvent(tenant_id=1, awb="AWB001", type="tms_retry", detail=payload))
        s.add(TimelineEvent(tenant_id=2, awb="AWB001", type="other_tenant", detail={}))
    login(web)
    for path in ("/console", "/console/c/c1"):
        page = web.get(path).text
        assert "98******21" in page
        for secret in ("Kavya", "Civil Lines", "400013"):
            assert secret not in page
    assert "Tms retry" in page
    assert "Address correction" in page
    assert "Other tenant" not in page


def test_filters_and_test_runs(web):
    add(1, brand="Plum", city="Pune", language="ta", status="booked")
    add(2, brand="Wakefit", city="Delhi", reason_code="ADDRESS_ISSUE")
    add(3, tenant=2)
    login(web)

    def shown(query):
        page = web.get(f"/console?{query}").text
        return {n for n in (1, 2, 3) if f'id="r-c{n}"' in page}

    assert shown("") == {1, 2}
    assert shown("status=booked") == {1}
    assert shown("reason=ADDRESS_ISSUE") == {2}
    assert shown("brand=Plum") == shown("city=Pune") == shown("language=ta") == {1}
    assert shown("awb=wb002") == {2}
    assert shown("awb=%25") == set()
    assert shown("brand=Plum&city=Delhi") == set()
    assert shown("runs=test") == {3}
    assert shown("page=junk") == {1, 2}


def test_paging(web):
    for n in range(1, 53):
        add(n)
    login(web)
    assert web.get("/console").text.count('id="r-c') == 50
    second = web.get("/console?page=2").text
    assert second.count('id="r-c') == 2
    assert "Page 2 of 2" in second


def test_live_list_is_silent_until_something_changes(web):
    add(1)
    login(web)
    with db.session() as s:
        version = queries.list_version(s)
    assert web.get(f"/console/live?v={version}").status_code == 204
    add(2, status="desk", desk_reason="no_reply")
    answer = web.get(f"/console/live?v={version}")
    assert answer.status_code == 200
    assert "No reply" in answer.text


def test_takeover_opens_the_message_box(web, monkeypatch):
    add(1)

    def take_over(conversation_id, staff):
        with db.session() as s:
            s.get(Conversation, conversation_id).taken_over_by = staff

    monkeypatch.setattr(service, "take_over", take_over)
    csrf = login(web)
    page = web.get("/console/c/c1").text
    assert "Take over" in page and 'id="staff-text"' not in page
    answer = web.post("/console/c/c1/take-over", headers=csrf, data={"confirm": "yes"})
    assert 'id="staff-text"' in answer.text and "Hand back" in answer.text


def test_takeover_needs_a_confirmation_first(web, monkeypatch):
    add(1)
    called = []
    monkeypatch.setattr(service, "take_over", lambda *a: called.append(a))
    csrf = login(web)
    answer = web.post("/console/c/c1/take-over", headers=csrf)
    assert not called
    assert "Tick the box" in answer.text
    page = web.get("/console/c/c1").text
    assert 'name="confirm"' in page and "may be typing" in page


def test_console_has_no_way_to_type_as_the_customer(web):
    add(1)
    login(web)
    page = web.get("/console/c/c1").text
    assert "Open the customer" not in page and "copy-link" not in page
    assert 'href="/c/' not in page  # no link to the customer's own chat page


def test_blocked_staff_message_shows_why_and_keeps_the_text(web, monkeypatch):
    add(1, taken_over_by="Priya")

    def refuse(*args):
        raise service.Blocked("Refund promises are not allowed.")

    monkeypatch.setattr(service, "send_staff_message", refuse)
    answer = web.post(
        "/console/c/c1/messages",
        data={"text": "You get a <b>refund</b>"},
        headers=login(web),
    )
    assert "Refund promises are not allowed." in answer.text
    assert "You get a &lt;b&gt;refund&lt;/b&gt;" in answer.text


def test_metrics(web):
    add(1, status="booked", outcome="reattempt", minutes=10, heard_after=5)
    add(2, status="booked", outcome="prepaid", minutes=20, heard_after=29)
    add(3, status="booked", outcome="rto", minutes=30)
    add(4, status="opted_out", outcome="opt_out", minutes=40)
    add(5, status="desk", outcome="no_reply")
    add(6, status="desk", outcome="disputed", disputed=True, says=("agent", "staff"))
    add(7, status="waiting", says=())
    add(8, tenant=2, status="booked", outcome="reattempt", minutes=1)
    with db.session() as s:
        s.add(Usage(conversation_id="c1", model="m", cost_inr=0.5))
        s.add(Usage(conversation_id="c5", model="m", cost_inr=0.25))
        s.add(Usage(conversation_id="c8", model="m", cost_inr=9))
        m = queries.metrics(s, test_runs=False)
    assert (m.contacted, m.resolved, m.rescued) == (6, 4, 2)
    assert m.rescued_pct == pytest.approx(100 / 3)
    assert (m.median_s, m.p90_s) == (25 * 60, 40 * 60)
    assert m.first_message_pct == 100  # c1 after 6 minutes, c2 after exactly 30
    assert (m.rto, m.no_reply, m.opted_out, m.disputed, m.desk_takeovers) == (
        1,
        1,
        1,
        1,
        1,
    )
    assert m.inr_per_rescue == pytest.approx(0.375)
    assert m.double_bookings == 0


def test_metrics_with_no_data(web):
    login(web)
    page = web.get("/console").text
    assert "No conversations yet" in page
    assert "Messaged within 30 min" not in page


def test_brand_settings(web):
    add(1, brand="Plum")
    csrf = login(web)
    assert "Plum" in web.get("/console/brands").text
    form = {
        "brand": "Plum",
        "tone": "formal",
        "actions": ["rto", "hack"],
        "languages": ["ta"],
    }
    assert "Changes saved" in web.post("/console/brands", data=form, headers=csrf).text
    with db.session() as s:
        saved = s.get(BrandSetting, "Plum")
    assert (saved.tone, saved.allowed_actions, saved.languages) == (
        "formal",
        ["rto"],
        ["ta"],
    )
    del form["languages"]
    assert "at least one" in web.post("/console/brands", data=form, headers=csrf).text
    form["brand"] = "Nobody"
    assert web.post("/console/brands", data=form, headers=csrf).status_code == 404


# --- Customer chat -----------------------------------------------------------------------


def test_unknown_token(web):
    add(1)
    assert web.get("/c/wrong").status_code == 404
    assert web.get("/c/c1").status_code == 404  # the id is not a key
    assert web.get("/c/wrong/updates").status_code == 404
    assert web.post("/c/wrong/messages", data={"text": "hi"}).status_code == 404


def test_reply_is_shown_once_and_staff_messages_are_not_lost(web, monkeypatch):
    add(1)

    def answer(conversation_id, text):
        with db.session() as s:
            for sender, masked in (
                ("staff", "Desk here"),
                ("customer", "masked"),
                ("agent", "[x]"),
            ):
                s.add(
                    Message(
                        conversation_id=conversation_id,
                        sender=sender,
                        text_masked=masked,
                    )
                )
        return ["Is <12 MG Road> right?"]

    monkeypatch.setattr(service, "handle_customer_message", answer)
    htmx = {"HX-Request": "true"}
    reply = web.post("/c/token1/messages", data={"text": "hello", "after": "1"}, headers=htmx).text
    assert "Is &lt;12 MG Road&gt; right?" in reply
    assert "Desk here" in reply
    assert "[x]" not in reply and "masked" not in reply
    assert 'name="after" value="4"' in reply
    version = reply.split('name="v" value="')[1].split('"')[0]
    assert web.get(f"/c/token1/updates?after=4&v={version}").status_code == 204
    assert "Desk here" in web.get(f"/c/token1/updates?after=1&v={version}").text


@pytest.mark.parametrize("text", ["", "   ", "x" * 1001])
def test_message_length(web, monkeypatch, text):
    add(1)
    monkeypatch.setattr(service, "handle_customer_message", lambda *a: pytest.fail("sent"))
    assert web.post("/c/token1/messages", data={"text": text}).status_code == 422


def test_opt_out_hides_the_input(web, monkeypatch):
    add(1, status="opted_out", says=("agent", "customer"))
    monkeypatch.setattr(service, "handle_customer_message", lambda *a: pytest.fail("sent"))
    page = web.get("/c/token1").text
    assert "<textarea" not in page and "data-say" not in page and "data-poll" not in page
    update = web.get("/c/token1/updates?after=0&v=old")
    assert update.status_code == 286  # tells HTMX to stop polling
    assert "bubble" not in update.text
    version = update.text.split('name="v" value="')[1].split('"')[0]
    assert web.get(f"/c/token1/updates?after=0&v={version}").status_code == 286
    reply = web.post("/c/token1/messages", data={"text": "hi"}, headers={"HX-Request": "true"})
    assert "bubble" not in reply.text


@pytest.mark.parametrize(
    ("language", "words"),
    [
        ("en", ("Yes, correct", "Change")),
        ("hinglish", ("Haan sahi hai", "Badlo")),
        ("hi", ("हाँ, सही है", "बदलें")),
        ("ta", ("ஆம், சரி", "மாற்று")),
    ],
)
def test_confirm_buttons(web, language, words):
    add(1, language=language, state={"stage": "confirming"})
    page = web.get("/c/token1").text
    assert page.count("data-say") == 2
    assert all(word in page for word in words)


def test_quick_replies_skip_sunday_and_respect_the_brand(web, monkeypatch):
    add(1, reason_code="COD_NOT_READY")
    saturday = clock.now_ist().date()
    saturday += timedelta(days=(5 - saturday.weekday()) % 7)
    monkeypatch.setattr(clock, "today_ist", lambda: saturday)
    page = web.get("/c/token1").text
    assert "Tomorrow evening" not in page
    assert "Day after, evening" in page and "Pay online" in page
    with db.session() as s:
        queries.save_brand(s, "Plum", "formal", ["reattempt"], ["en"])
    assert "Pay online" not in web.get("/c/token1").text


@pytest.mark.parametrize("lang", list(chat.UI))
def test_every_button_is_understood_without_ai(lang):
    """A button must never end in "I did not understand"."""

    def read(message):
        return rules.read(message, clock.today_ist())

    yes, change = (read(message).action for _, message in chat.CONFIRM[lang])
    assert (yes, change) == ("confirm", "deny")
    for days, _, message in chat.SLOTS[lang]:
        assert (read(message).action, read(message).day_offset) == ("reattempt", days)
    assert read(chat.PAY_ONLINE[lang][1]).action == "prepaid"
    assert read(chat.RETURN_IT[lang][1]).action == "rto"
    assert read(chat.NOT_MINE[lang][1]).never_ordered
    assert read(chat.PERSON[lang][1]).action == "human"
