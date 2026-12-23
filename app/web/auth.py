"""Login for the desk console, plus small helpers every web page shares."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app import clock
from app.config import get_settings

HERE = Path(__file__).parent
COOKIE = "desk_session"
SESSION_SECONDS = 12 * 60 * 60
MAX_BODY_BYTES = 20_000  # 1,000 Tamil letters take about 9,000 bytes in a form

router = APIRouter()


# --- Pages -----------------------------------------------------------------


def format_ist(value: datetime | None, pattern: str = "%d %b, %H:%M") -> str:
    return value.astimezone(clock.IST).strftime(pattern) if value else "-"


def text_lang(text: str) -> str:
    """The HTML lang of a piece of text, judged by its script."""
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    return "en-IN"


def humanize(code: str | None) -> str:
    return (code or "").replace("_", " ").replace(".", " ").strip().capitalize()


def asset(name: str) -> str:
    """Static file URL that changes when the file changes, so browsers never use an old copy."""
    digest = hashlib.sha256((HERE / "static" / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters.update(ist=format_ist, text_lang=text_lang, humanize=humanize)
templates.env.globals["asset"] = asset

SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
}


def render(request: Request, template: str, status: int = 200, /, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request, template, context, status_code=status, headers=SECURITY_HEADERS
    )


Form = dict[str, list[str]]


async def form_data(request: Request) -> Form:
    """Reads a normal HTML form body. Endpoints stay `def`, so slow work runs in a thread."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "That is too long to send.")
    return parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True)


FormBody = Annotated[Form, Depends(form_data)]


def first(form: Form, name: str) -> str:
    return form.get(name, [""])[0].strip()


# --- Signed session cookie -------------------------------------------------


@dataclass(frozen=True)
class Staff:
    name: str
    csrf: str


def console_ready() -> bool:
    settings = get_settings()
    return bool(settings.console_password and settings.session_secret)


def _sign(purpose: str, value: str) -> str:
    key = get_settings().session_secret.encode()
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def make_session(name: str) -> str:
    data = {
        "name": name,
        "exp": int(time.time()) + SESSION_SECONDS,
        "id": secrets.token_hex(8),
    }
    payload = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{payload}.{_sign('session', payload)}"


def read_session(cookie: str | None) -> Staff | None:
    if not cookie or not console_ready():
        return None
    payload, _, signature = cookie.partition(".")
    if not _same(signature, _sign("session", payload)):
        return None
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if data["exp"] < time.time():
        return None
    return Staff(name=data["name"], csrf=_sign("csrf", payload))


def require_staff(request: Request) -> Staff:
    staff = read_session(request.cookies.get(COOKIE))
    if staff:
        return staff
    if request.headers.get("HX-Request"):  # HTMX follows this header by itself
        raise HTTPException(401, "Please log in.", headers={"HX-Redirect": "/login"})
    target = "/login"
    if request.method == "GET":
        target += "?next=" + quote(request.url.path)
    raise HTTPException(303, "Please log in.", headers={"Location": target})


LoggedIn = Annotated[Staff, Depends(require_staff)]


def require_staff_post(
    request: Request,
    staff: LoggedIn,
    form: FormBody,
) -> Staff:
    """Use on every console POST: another website can't know this token."""
    sent = request.headers.get("X-CSRF-Token") or first(form, "csrf")
    if not _same(sent, staff.csrf):
        raise HTTPException(403, "This page is out of date. Reload it and try again.")
    return staff


StaffPost = Annotated[Staff, Depends(require_staff_post)]


# --- Slow down password guessing (per server process, so best effort) -------

MAX_FAILURES = 5
FAILURE_WINDOW_S = 300
_failures: dict[str, list[float]] = {}


def _client(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def _recent_failures(client: str) -> list[float]:
    cutoff = time.time() - FAILURE_WINDOW_S
    return [t for t in _failures.get(client, []) if t > cutoff]


def _record_failure(client: str) -> None:
    if len(_failures) > 1000:
        _failures.clear()
    _failures[client] = [*_recent_failures(client), time.time()]


# --- Routes ----------------------------------------------------------------


def _safe_next(path: str) -> str:
    """Only ever send people back to our own console pages."""
    return path if re.fullmatch(r"/console(/[\w/-]*)?", path) else "/console"


def _login_page(request: Request, next_path: str, error: str = "", status: int = 200, name=""):
    if not console_ready():
        status = 503
    return render(
        request,
        "login.html",
        status,
        ready=console_ready(),
        error=error,
        next_path=_safe_next(next_path),
        name=name,
    )


@router.get("/")
def landing(request: Request) -> Response:
    return render(request, "landing.html")


@router.get("/login")
def login_form(request: Request, next: str = "/console") -> Response:
    if read_session(request.cookies.get(COOKIE)):
        return RedirectResponse(_safe_next(next), 303)
    return _login_page(request, next)


@router.post("/login")
def login(request: Request, form: FormBody) -> Response:
    next_path, name = first(form, "next"), first(form, "name")[:40]
    if not console_ready():
        return _login_page(request, next_path)
    client = _client(request)
    if len(_recent_failures(client)) >= MAX_FAILURES:
        error = "Too many wrong passwords. Wait 5 minutes, then try again."
        return _login_page(request, next_path, error, 429, name)
    if not name:
        return _login_page(request, next_path, "Enter your name.", 400)
    password = form.get("password", [""])[0]
    if not _same(password, get_settings().console_password):
        _record_failure(client)
        return _login_page(request, next_path, "That password is not right.", 401, name)
    _failures.pop(client, None)
    response = RedirectResponse(_safe_next(next_path), 303)
    response.set_cookie(
        COOKIE,
        make_session(name),
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=get_settings().secure_cookies,
    )
    return response


@router.post("/logout")
def logout(staff: StaffPost) -> Response:
    response = RedirectResponse("/login", 303)
    response.delete_cookie(COOKIE)
    return response
