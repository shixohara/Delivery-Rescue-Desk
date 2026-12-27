"""Staff logins kept in the database: who is logged in, wrong tries, and the limits."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock, db
from app.config import get_settings
from app.ledger.models import LoginGuard, LoginSettings, SettingChange, StaffSession

LONGEST = timedelta(hours=12)
TOUCH_EVERY = timedelta(seconds=10)
# The page logs itself out on time. The server waits a little longer, so it never cuts someone
# off while the page still says they have a minute left.
GRACE = timedelta(seconds=60)


@dataclass(frozen=True)
class Limits:
    max_tries: int = 5
    lock_minutes: int = 15
    idle_minutes: int = 30


# Anyone logged in can change these, so the ranges keep out unsafe values.
RANGES = {"max_tries": (3, 10), "lock_minutes": (5, 60), "idle_minutes": (10, 120)}


def keyed_hash(purpose: str, value: str, *, with_password: bool = False) -> str:
    settings = get_settings()
    key = settings.session_secret
    if with_password:  # a new password ends every login
        key += "\0" + settings.console_password
    return hmac.new(key.encode(), f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


# --- Limits -------------------------------------------------------------------


def limits(s: Session) -> Limits:
    row = s.get(LoginSettings, 1)
    return Limits(row.max_tries, row.lock_minutes, row.idle_minutes) if row else Limits()


def save_limits(s: Session, new: Limits, staff: str) -> None:
    old = limits(s)
    changed = [
        f"{name.replace('_', ' ').capitalize()}: {getattr(old, name)} to {getattr(new, name)}"
        for name in RANGES
        if getattr(old, name) != getattr(new, name)
    ]
    if not changed:
        return
    s.merge(LoginSettings(id=1, **{name: getattr(new, name) for name in RANGES}))
    s.add(SettingChange(changed_by=staff[:40], summary=". ".join(changed)))


def recent_changes(s: Session) -> list[SettingChange]:
    return list(s.scalars(select(SettingChange).order_by(SettingChange.id.desc()).limit(10)))


# --- Wrong tries --------------------------------------------------------------

# TEMPORARY, 27 Dec 2026: Oviya turned the lock off to log in. Set to True to bring it back.
LOCK_ON = False


@dataclass(frozen=True)
class Try:
    allowed: bool
    left: int
    locked_until: datetime | None


def count_try(client: str) -> Try:
    """Counts a try BEFORE the password is checked, so guesses sent together can't slip past."""
    if not LOCK_ON:
        return Try(True, 0, None)
    who = keyed_hash("login-client", client)
    for _ in range(3):
        try:
            with db.session() as s:
                return _count(s, who)
        except IntegrityError:  # two first tries at the same moment
            continue
    return Try(False, 0, clock.now() + timedelta(minutes=1))


def _count(s: Session, who: str) -> Try:
    now, limit = clock.now(), limits(s)
    lock = timedelta(minutes=limit.lock_minutes)
    mine = LoginGuard.client_hash == who
    s.execute(
        update(LoginGuard)
        .where(
            mine,
            or_(
                LoginGuard.locked_until <= now,
                LoginGuard.locked_until.is_(None) & (LoginGuard.last_try_at <= now - lock),
            ),
        )
        .values(tries=0, locked_until=None)
    )
    counted = s.execute(
        update(LoginGuard)
        .where(mine, LoginGuard.locked_until.is_(None))
        .values(tries=LoginGuard.tries + 1, last_try_at=now)
    ).rowcount
    row = s.scalar(select(LoginGuard).where(mine).execution_options(populate_existing=True))
    if row and not counted:
        return Try(False, 0, row.locked_until)
    if row is None:
        row = LoginGuard(client_hash=who, tries=1, last_try_at=now)
        s.add(row)
    if row.tries >= limit.max_tries:
        row.locked_until = now + lock
    s.flush()
    return Try(True, max(limit.max_tries - row.tries, 0), row.locked_until)


# --- Logins -------------------------------------------------------------------


@dataclass(frozen=True)
class Staff:
    name: str
    csrf: str
    idle_minutes: int


def _token_hash(token: str) -> str:
    return keyed_hash("session", token, with_password=True)


def start(name: str, client: str) -> str:
    """The password was right: forget the wrong tries and return the new cookie value."""
    token, now = secrets.token_urlsafe(32), clock.now()
    with db.session() as s:
        who = keyed_hash("login-client", client)
        s.execute(delete(LoginGuard).where(LoginGuard.client_hash == who))
        s.execute(delete(LoginGuard).where(LoginGuard.last_try_at < now - timedelta(days=1)))
        s.execute(delete(StaffSession).where(StaffSession.created_at < now - LONGEST))
        s.add(
            StaffSession(
                token_hash=_token_hash(token), name=name[:40], created_at=now, last_seen_at=now
            )
        )
    return token


def is_here(s: Session, name: str) -> bool:
    """Is anyone logged in under this name and not idle? Capitals don't matter."""
    now = clock.now()
    idle = timedelta(minutes=limits(s).idle_minutes) + GRACE
    names = s.scalars(
        select(StaffSession.name).where(
            StaffSession.last_seen_at > now - idle, StaffSession.created_at > now - LONGEST
        )
    )
    return any(same_person(name, other) for other in names)


def same_person(a: str | None, b: str | None) -> bool:
    return bool(a and b) and a.strip().casefold() == b.strip().casefold()


def read(token: str | None, *, active: bool = True) -> Staff | None:
    """`active=False` for the page's own refresh: it obeys the idle limit but never extends it."""
    if not token:
        return None
    now = clock.now()
    with db.session() as s:
        row = s.get(StaffSession, _token_hash(token))
        if row is None:
            return None
        limit = limits(s)
        idle_since = row.last_seen_at + timedelta(minutes=limit.idle_minutes) + GRACE
        if row.created_at + LONGEST <= now or idle_since <= now:
            s.execute(delete(StaffSession).where(StaffSession.token_hash == row.token_hash))
            return None
        if active and now - row.last_seen_at >= TOUCH_EVERY:
            # A plain UPDATE: if someone logged out meanwhile, it changes nothing.
            s.execute(
                update(StaffSession)
                .where(StaffSession.token_hash == row.token_hash)
                .values(last_seen_at=now)
                .execution_options(synchronize_session=False)
            )
        return Staff(row.name, keyed_hash("csrf", token), limit.idle_minutes)


def end(token: str | None) -> None:
    if token:
        with db.session() as s:
            s.execute(delete(StaffSession).where(StaffSession.token_hash == _token_hash(token)))
