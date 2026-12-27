"""Desk login: wrong tries, locks, idle log-out and the settings page."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import clock, config, db
from app.ledger.models import LoginGuard, StaffSession
from app.main import app
from app.web import auth, sessions

GOOD, BAD = "test-password", "nope"


@pytest.fixture
def web(env):
    return TestClient(app, follow_redirects=False)


@pytest.fixture(autouse=True)
def lock_on(env):
    """The lock is switched off for now, but it must still work when it comes back."""
    env.setattr(sessions, "LOCK_ON", True)


@pytest.fixture
def later(env):
    """Move the clock forward."""
    real, moved = clock.now, {"by": timedelta()}
    env.setattr(clock, "now", lambda: real() + moved["by"])

    def move(**time):
        moved["by"] += timedelta(**time)

    return move


def attempt(web, password, name="Priya", **kw):
    return web.post("/login", data={"name": name, "password": password}, **kw)


def csrf(web) -> dict:
    return {"X-CSRF-Token": sessions.read(web.cookies[auth.COOKIE], active=False).csrf}


def is_in(web, path="/console") -> bool:
    return web.get(path).status_code in (200, 204)


# --- Wrong tries --------------------------------------------------------------


def test_tries_count_down_then_lock_then_open_again(web, later):
    for left in ("4 tries", "3 tries", "2 tries", "1 try"):
        answer = attempt(web, BAD)
        assert answer.status_code == 401
        assert f"{left} left" in answer.text
    answer = attempt(web, BAD)
    assert answer.status_code == 429
    assert "Try again in 15 minutes" in answer.text

    later(minutes=10)
    answer = attempt(web, GOOD)  # even the right password waits, and waiting is not extended
    assert answer.status_code == 429
    assert "Try again in 5 minutes" in answer.text

    later(minutes=5, seconds=1)
    assert attempt(web, GOOD).status_code == 303


def test_with_the_lock_off_nobody_waits_but_a_wrong_password_still_fails(web, env):
    for _ in range(5):
        attempt(web, BAD)
    assert attempt(web, GOOD).status_code == 429  # locked out
    env.setattr(sessions, "LOCK_ON", False)
    for _ in range(12):
        answer = attempt(web, BAD)
        assert answer.status_code == 401
        assert "left" not in answer.text
    assert attempt(web, GOOD).status_code == 303


def test_demo_access_opens_the_console_without_a_password(web):
    assert "Demo access" in web.get("/login").text
    answer = web.post("/login/demo", data={"next": "https://evil.example"})
    assert answer.status_code == 303
    assert answer.headers["location"] == "/console"
    assert is_in(web)


def test_two_demo_visitors_get_different_names(web, env):
    numbers = iter((1, 2))
    env.setattr(auth.secrets, "randbelow", lambda _: next(numbers))
    web.post("/login/demo")
    TestClient(app, follow_redirects=False).post("/login/demo")
    with db.session() as s:
        assert set(s.scalars(select(StaffSession.name))) == {"Demo user 1001", "Demo user 1002"}


@pytest.mark.parametrize("off", ["DEMO_ACCESS", "EVAL_HOOKS_ENABLED"])
def test_demo_access_can_be_switched_off(web, env, off):
    env.setenv(off, "false")
    config.get_settings.cache_clear()
    assert "Demo access" not in web.get("/login").text
    assert web.post("/login/demo").status_code == 404
    assert not is_in(web)


def test_the_lock_is_in_the_database_not_in_memory(web):
    for _ in range(5):
        attempt(web, BAD)
    db.get_engine().dispose()
    assert attempt(TestClient(app, follow_redirects=False), GOOD).status_code == 429


def test_a_right_password_clears_the_count(web):
    for _ in range(4):
        attempt(web, BAD)
    assert attempt(web, GOOD).status_code == 303
    assert "4 tries left" in attempt(web, BAD).text


def test_the_last_allowed_try_can_still_be_right(web):
    for _ in range(4):
        attempt(web, BAD)
    assert attempt(web, GOOD).status_code == 303
    assert is_in(web)


def test_old_wrong_tries_are_forgotten(web, later):
    for _ in range(4):
        attempt(web, BAD)
    later(minutes=16)
    assert "4 tries left" in attempt(web, BAD).text


def test_guesses_sent_together_cannot_pass_the_limit(env):
    with ThreadPoolExecutor(12) as pool:
        results = list(pool.map(lambda _: sessions.count_try("1.2.3.4"), range(12)))
    assert sum(r.allowed for r in results) <= 5


def test_a_missing_name_does_not_use_up_a_try(web):
    assert attempt(web, BAD, name="").status_code == 400
    assert "4 tries left" in attempt(web, BAD).text


def test_the_address_is_stored_scrambled(web):
    attempt(web, BAD)
    with db.session() as s:
        row = s.scalar(select(LoginGuard))
    assert "testclient" not in row.client_hash
    assert len(row.client_hash) == 64


def test_a_faked_address_header_only_counts_on_vercel(web, env):
    for n in range(5):
        attempt(web, BAD, headers={"X-Forwarded-For": f"9.9.9.{n}"})
    assert attempt(web, GOOD, headers={"X-Forwarded-For": "9.9.9.99"}).status_code == 429
    env.setenv("VERCEL", "1")
    assert attempt(web, GOOD, headers={"X-Forwarded-For": "9.9.9.99"}).status_code == 303


# --- Logging out --------------------------------------------------------------


def test_only_real_use_keeps_you_logged_in(web, later):
    attempt(web, GOOD)
    later(minutes=20)
    assert is_in(web)  # opening a page is use
    later(minutes=20)
    assert is_in(web, "/console/live")  # the page refreshing itself is not
    later(minutes=12)
    assert not is_in(web, "/console/live")
    assert not is_in(web)


def test_typing_counts_as_use(web, later):
    attempt(web, GOOD)
    headers = csrf(web)
    later(minutes=25)
    assert web.post("/console/stay").status_code == 403
    assert web.post("/console/stay", headers=headers).status_code == 204
    later(minutes=25)
    assert is_in(web)


def test_every_login_ends_after_12_hours(web, later):
    attempt(web, GOOD)
    for _ in range(47):
        later(minutes=15)
        assert is_in(web)
    later(minutes=16)
    assert not is_in(web)


def test_a_copied_cookie_stops_working_after_log_out(web):
    attempt(web, GOOD)
    cookie = web.cookies[auth.COOKIE]
    assert web.post("/logout", headers=csrf(web)).status_code == 303
    assert sessions.read(cookie) is None


def test_a_new_password_logs_everyone_out(web, env):
    attempt(web, GOOD)
    assert is_in(web)
    env.setenv("CONSOLE_PASSWORD", "a-new-one")
    config.get_settings.cache_clear()
    assert not is_in(web)


def test_made_up_cookies_are_refused(web):
    attempt(web, GOOD)
    cookie = web.cookies[auth.COOKIE]
    for bad in (cookie + "0", "x" + cookie, "nonsense", "é.é", "", None):
        assert sessions.read(bad) is None
    with db.session() as s:
        assert cookie not in s.scalar(select(StaffSession.token_hash))


# --- Settings page ------------------------------------------------------------


def test_new_limits_apply_at_once_and_are_recorded(web, later):
    attempt(web, GOOD)
    form = {"max_tries": "3", "lock_minutes": "60", "idle_minutes": "10"}
    assert web.post("/console/settings", data=form).status_code == 403
    answer = web.post("/console/settings", data=form, headers=csrf(web))
    assert answer.status_code == 303
    page = web.get(answer.headers["location"]).text
    assert "Settings saved" in page
    assert "Max tries: 5 to 3" in page
    assert "Priya" in page
    assert 'data-idle-minutes="10"' in page
    later(minutes=12)
    assert not is_in(web)
    attempt(web, BAD)
    attempt(web, BAD)
    assert "Try again in 60 minutes" in attempt(web, BAD).text


@pytest.mark.parametrize(
    ("name", "value"),
    [("max_tries", "99"), ("max_tries", "0"), ("lock_minutes", "1"), ("idle_minutes", "abc")]
    + [("idle_minutes", ""), ("max_tries", "-5"), ("lock_minutes", "15.5"), ("max_tries", "٥")],
)
def test_unsafe_limits_are_refused(web, name, value):
    attempt(web, GOOD)
    form = {"max_tries": "5", "lock_minutes": "15", "idle_minutes": "30"} | {name: value}
    answer = web.post("/console/settings", data=form, headers=csrf(web))
    assert answer.status_code == 400
    assert "must be from" in answer.text
    with db.session() as s:
        assert sessions.limits(s) == sessions.Limits()


def test_settings_need_a_login(web):
    assert web.get("/console/settings").status_code == 303
    assert web.post("/console/settings", data={"max_tries": "3"}).status_code == 303


def test_the_list_of_app_addresses_is_not_public(web):
    assert {web.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")} == {404}


def test_logins_do_not_pile_up(web, later):
    attempt(web, GOOD)
    later(hours=13)
    attempt(web, GOOD)
    with db.session() as s:
        assert s.scalar(select(func.count()).select_from(StaffSession)) == 1
