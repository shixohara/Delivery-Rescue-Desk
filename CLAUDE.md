# CLAUDE.md — Delivery Rescue Desk

One service that messages every customer whose COD delivery failed (an NDR), fixes it in their language, and books the fix in Dellivery's TMS **exactly once**.

Pilot data: `data/`. Scoring, deliverables, test hooks and walkthrough: `docs/DESIGN.md` sections 19–21. Read them when working on the discovery note, README or walkthrough.

## Session routine (do this without being asked)
**At the start of every session**, before anything else:
1. Read `docs/DESIGN.md` (full spec), `docs/PROGRESS.md` (where we are) and `docs/DECISIONS.md` (decisions log).
2. Newer entries in `DECISIONS.md` override `DESIGN.md` until `DESIGN.md` is updated.
3. Tell me in 3–5 lines where we are and what's next, then wait.

**When I say "wrap up"** (or before I clear, or when a task is done):
1. Add every decision from this session to `docs/DECISIONS.md` as one line: `YYYY-MM-DD · decision · reason`.
2. If a decision changes how the system works, update `docs/DESIGN.md` too.
3. Update `docs/PROGRESS.md`: done, next, open questions.
4. Commit with a clear message, then tell me it's safe to clear.

## Stack (approved — ask before changing or adding a library)
- Python 3.12, uv, FastAPI, uvicorn. Pydantic v2, SQLAlchemy 2 + Alembic, httpx + tenacity, APScheduler.
- PostgreSQL 18 on Neon (SQLite only in unit tests).
- AI: Cloudflare Workers AI (Gemma) via REST from Python. Final model chosen by eval score.
- UI: Jinja2 + HTMX, served by FastAPI. Small JS only for the browser voice call.
- Hosting: Vercel (app), Neon (database), cron-job.org (timer). See `docs/HOSTING.md`. Must stay **₹0**.
- Tests: pytest, respx, pytest-asyncio, Playwright. Lint: Ruff.

## The one architecture rule
**The AI reads. Code acts.**
- AI only turns a masked message into a Pydantic-validated intent, e.g. `{"action":"reattempt","day_offset":2,"slot":"evening"}`.
- Code validates it, picks an **approved reply template** (en / hinglish / hi / ta), and books.
- The AI never writes text the customer sees. Clear messages use rules only, no AI call.
- AI down or out of quota → rules still run; unclear → clarifying question, then desk.

## TMS rules (most points are lost here)
- `TMS_BASE_URL`, `TMS_API_KEY` from env. Confirm the URL with me before the first call.
- **One queue per TMS API key, under 30/min each** (default 25). All calls for that key share it. Bookings go before polling.
- Poll the NDR feed (50/page, follow every page). Webhook is a speed-up only; it drops events.
- Retry 5xx/timeouts: exponential backoff + jitter, max 5. On 429 respect `Retry-After`.
- **Every write sends `Idempotency-Key`** = deterministic hash of (ndr_id, action, payload). Never random.
- **Save to the `bookings` ledger before calling the TMS.** Retries reuse the same key.
- Unclear result (lost response) → **read the shipment back** before anything else.
- Tell the customer "booked" only after the TMS confirms. On restart, resume pending bookings.
- Pincode endpoint before any address write. Opt-out endpoint on STOP.
- Every TMS call, retry and result goes in the timeline.

## Conversation rules (enforce in code, test every one)
- Slots: today to +3 days in **India time (Asia/Kolkata)**, **no Sundays**, `morning|afternoon|evening`. Invalid → offer nearest valid day.
- Address: house number + landmark + **6-digit serviceable pincode**. 5 digits → reject, ask again.
- **Read the outcome back; book only after a yes.** Change before yes → update and read back again.
- After booking, any change goes to the desk. Never double-book.
- "I never ordered this" → ask once if someone at home ordered it, then confirm RTO.
- COD not ready → offer prepaid (TMS sends the link) or another day.
- **Never promise refunds, discounts, free delivery or compensation** — also blocks staff messages.
- **STOP in any wording** → one short confirmation, then never message again (`STOP_SEND_CONFIRMATION=true`). Check opt-out before every outgoing message, staff included.
- "Stop wasting my time" = **abuse, not opt-out**. Abuse → close politely with desk contact, no write.
- Off-topic → steer back; after 3 tries, desk. No reply → exactly one reminder, then desk.
- "Nobody came" / "I already have it" → mark disputed for the desk, no write.
- Language: no `preferred_language` → guess from city, then follow the customer's language and script.

## Privacy
- Mask names, phones, addresses **and pincodes** before any AI call or log line.
- Logs and timeline store masked text only. Console masks phones and needs login.
- No secrets in the repo: `.env` on the server and in `.gitignore`, `.env.example` with names only. Never read or print `.env`.

## Test hooks (graders — exact shapes, never change)
Enabled only when `EVAL_HOOKS_ENABLED=true`.
- `POST /api/eval/conversations` `{"awb","tms_api_key"}` → `{"conversation_id","messages":[{"text"}]}`
- `POST /api/eval/conversations/{id}/messages` `{"text"}` → `{"messages":[{"text"}]}`, returned **only after** any TMS write-back finishes.
Keep a contract test for both.

## Testing
- `tests/fake_tms.py`: random 500s, 429s, and writes that **succeed but drop the response**. Assert no double booking.
- Eval: 300 samples **plus a rephrased set** (only 130 are distinct). Accuracy per language and reason; ₹ per rescued shipment.

## Commands
```bash
uv sync
uv run uvicorn app.main:app --reload
uv run pytest -q
uv run ruff check . && uv run ruff format .
uv run alembic upgrade head
uv run python -m eval.run
```

## How to work with me
- **Use as few tokens as possible** unless it's complex work like coding. Keep replies short and `docs/PROGRESS.md` extremely short.
- **Whenever I confirm a decision in this session** (a choice between options, a changed rule, a new library, a sandbox address), **immediately add one line to `docs/DECISIONS.md`**: `YYYY-MM-DD · decision · reason`. Don't wait for "wrap up".
- I'm learning. **Plan first, wait for my OK**, one task at a time.
- After each change, explain in 3–5 plain lines what you did and why.
- Run tests and show real output. Never say "it works" without proof.
- Small commits. Ask before pushing or deploying.
- If the TMS docs disagree with this file, trust the docs and tell me.
