"""Login for the desk console, plus small helpers every web page shares."""

import hashlib
import hmac
import ipaddress
import math
import os
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app import clock
from app.config import get_settings
from app.web import sessions
from app.web.sessions import Staff

HERE = Path(__file__).parent
COOKIE = "desk_session"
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


# The console may show its own chat windows in a frame. Every other page refuses to be framed.
WINDOW_HEADERS = {
    **SECURITY_HEADERS,
    "Content-Security-Policy": SECURITY_HEADERS["Content-Security-Policy"].replace(
        "frame-ancestors 'none'", "frame-ancestors 'self'"
    ),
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


# --- Who is logged in ------------------------------------------------------


def console_ready() -> bool:
    settings = get_settings()
    return bool(settings.console_password and settings.session_secret)


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# The page asks for news every few seconds. That must not count as someone using the desk.
AUTO_REFRESH = re.compile(r"/console(/c/[^/]+)?/live")


def current_staff(request: Request) -> Staff | None:
    if not console_ready():
        return None
    active = not AUTO_REFRESH.fullmatch(request.url.path)
    return sessions.read(request.cookies.get(COOKIE), active=active)


def require_staff(request: Request) -> Staff:
    staff = current_staff(request)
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


def client_address(request: Request) -> str:
    """Vercel sets X-Forwarded-For itself. Anywhere else a visitor could fake it."""
    address = request.client.host if request.client else "unknown"
    if os.getenv("VERCEL"):
        address = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or address
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    # One home or office owns a whole /64 of IPv6 addresses.
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else address


# --- Routes ----------------------------------------------------------------


def _safe_next(path: str) -> str:
    """Only ever send people back to our own console pages."""
    return path if re.fullmatch(r"/console(/[\w/-]*)?", path) else "/console"


def _login_page(
    request: Request, next_path: str, error: str = "", status: int = 200, name="", note=""
):
    if not console_ready():
        status = 503
    return render(
        request,
        "login.html",
        status,
        ready=console_ready(),
        demo=get_settings().demo_access,
        error=error,
        next_path=_safe_next(next_path),
        name=name,
        note=note,
    )


@router.get("/")
def landing(request: Request) -> Response:
    return render(request, "landing.html")


ENDED = {
    "idle": "You were logged out because nobody used the desk for a while.",
    "out": "You are logged out.",
}


@router.get("/login")
def login_form(request: Request, next: str = "/console", why: str = "") -> Response:
    if current_staff(request):
        return RedirectResponse(_safe_next(next), 303)
    return _login_page(request, next, note=ENDED.get(why, ""))


def _locked_message(until: datetime) -> str:
    minutes = max(1, math.ceil((until - clock.now()).total_seconds() / 60))
    unit = "minute" if minutes == 1 else "minutes"
    return f"Too many wrong passwords. Try again in {minutes} {unit}."


@router.post("/login")
def login(request: Request, form: FormBody) -> Response:
    next_path, name = first(form, "next"), first(form, "name")[:40]
    if not console_ready():
        return _login_page(request, next_path)
    if not name:
        return _login_page(request, next_path, "Enter your name.", 400)
    client = client_address(request)
    attempt = sessions.count_try(client)
    if not attempt.allowed:
        return _login_page(request, next_path, _locked_message(attempt.locked_until), 429, name)
    if not _same(form.get("password", [""])[0], get_settings().console_password):
        if attempt.locked_until:
            error, status = _locked_message(attempt.locked_until), 429
        elif not sessions.LOCK_ON:
            error, status = "That password is not right.", 401
        else:
            tries = "try" if attempt.left == 1 else "tries"
            error, status = f"That password is not right. {attempt.left} {tries} left.", 401
        return _login_page(request, next_path, error, status, name)
    return _let_in(name, client, next_path)


@router.post("/login/demo")
def demo_login(request: Request, form: FormBody) -> Response:
    """Demo access: no password, only while the setting is on."""
    if not get_settings().demo_access:
        raise HTTPException(404, "Not found.")
    if not console_ready():
        return _login_page(request, first(form, "next"))
    # Staff are told apart by name, so two visitors must not share one.
    name = f"Demo user {secrets.randbelow(9000) + 1000}"
    return _let_in(name, client_address(request), first(form, "next"))


def _let_in(name: str, client: str, next_path: str) -> Response:
    response = RedirectResponse(_safe_next(next_path), 303)
    response.set_cookie(
        COOKIE,
        sessions.start(name, client),
        max_age=int(sessions.LONGEST.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=get_settings().secure_cookies,
    )
    return response


@router.post("/logout")
def logout(request: Request, staff: StaffPost) -> Response:
    sessions.end(request.cookies.get(COOKIE))
    response = RedirectResponse("/login?why=out", 303)
    response.delete_cookie(COOKIE)
    return response
