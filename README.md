# Delivery Rescue Desk

When a cash-on-delivery parcel can't be delivered, this service messages the customer in their own language, agrees on a fix, and books that fix in Dellivery's TMS **exactly once**. Staff can watch every chat and take over at any time.

It speaks English, Hinglish, Hindi and Tamil.

> **Status, 27 Dec 2026:** live at https://delivery-rescue-desk.vercel.app. All five booking actions work against the real TMS sandbox. The AI reader works live, but can get an indirect date wrong by a day. See [Feature status](#feature-status).

## How it works

**The AI reads. Code acts.**

1. The app reads failed deliveries (NDRs) from the TMS and messages each customer.
2. Simple rules read the reply. Only if they can't, a masked copy goes to a small AI model, which returns a structured intent, never text for the customer.
3. Code checks the intent: no Sundays, at most 3 days ahead, a 6-digit serviceable pincode, no refund promises.
4. The customer gets an approved reply that repeats the plan back. **Nothing is booked before a yes.**
5. The booking is saved in our database first, then sent to the TMS with a fixed idempotency key. If the TMS's answer is lost, we read the shipment back before doing anything else.
6. The customer hears "booked" only after the TMS confirms.

Every parcel has a **receipt** in the console: what the courier said, what the customer said, what we understood, what we asked, the yes, and the one booking.

How it fits together: [ARCHITECTURE.md](ARCHITECTURE.md). Full design: [docs/DESIGN.md](docs/DESIGN.md). Decisions and reasons: [docs/DECISIONS.md](docs/DECISIONS.md).

## Setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python 3.12 if it is missing.

```bash
git clone https://github.com/shixohara/delivery-rescue-desk.git
cd delivery-rescue-desk
uv sync
cp .env.example .env
```

Open `.env` and fill in at least these:

| Setting | Value on a laptop |
|---|---|
| `CONSOLE_PASSWORD` | any password you choose |
| `SESSION_SECRET` | any long random text |
| `SECURE_COOKIES` | `false` (keep `true` on a real https site) |

Then create the database and start the app:

```bash
uv run --env-file .env alembic upgrade head
uv run --env-file .env uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. With no database set, the app uses a local SQLite file. The console stays empty until a TMS is connected.

### Connecting the real services

| Setting | What it turns on |
|---|---|
| `TMS_BASE_URL`, `TMS_API_KEY` | Reading failed deliveries and booking fixes |
| `DATABASE_URL` | Postgres instead of the local file |
| `CF_ACCOUNT_ID`, `CF_API_TOKEN` | The AI reader (Cloudflare Workers AI). Without it, rules still work and unclear chats go to the desk |
| `SCHEDULER_ENABLED=true` | The app's own timer, for a server that is always on |
| `CRON_SECRET` | An outside timer calling `/api/cron/tick`, for hosts that sleep |
| `WEBHOOK_SECRET` | The TMS webhook at `/api/webhooks/tms` |
| `EVAL_HOOKS_ENABLED=true` | The graders' test hooks |
| `STOP_SEND_CONFIRMATION=false` | Silence after STOP. The default is one "we won't message you again" |

Every name is in [.env.example](.env.example). Never commit `.env`.

## Test logins

| Where | Login |
|---|---|
| Console on your laptop, `/console` | Any name, plus the `CONSOLE_PASSWORD` you set |
| Live console, https://delivery-rescue-desk.vercel.app/console | Any name. The password is sent with the submission |
| Customer chat, `/c/<private link>` | No login. Each customer has their own link |

## Test hooks

On only when `EVAL_HOOKS_ENABLED=true`.

| Call | Body | Returns |
|---|---|---|
| `POST /api/eval/conversations` | `{"awb", "tms_api_key"}` | `{"conversation_id", "messages": [{"text"}]}` |
| `POST /api/eval/conversations/{id}/messages` | `{"text"}` | `{"messages": [{"text"}]}`, only after any TMS write has finished |

## Tests and scores

```bash
uv run pytest -q                 # all tests
uv run ruff check .              # code style
uv run python -m eval.run        # score every message set, rules only
uv run python -m eval.run --chaos   # same, while the fake TMS fails at random
uv run --env-file .env python -m eval.run --ai   # same, with the real AI (needs the CF_ keys)
```

Scores with **rules only, no AI** (27 Dec), and with the real AI (25 Dec, before the last round of rule improvements):

| Set | Rules only | With AI | What it tells you |
|---|---|---|---|
| Pilot samples | 300 of 300 | 300 | The rules were built using these, so this is not a fair test |
| Rephrased | 202 of 202 | 202 | 61% when first seen. Then used to improve the rules, so no longer a fair test |
| Holdout | 81 of 100 (first run: 70) | 91 | **The most honest number.** Its misses have not been looked at |
| Odd | 36 of 37 (8 before the last round) | 31 | Hints instead of plain words ("once it gets dark"). Written to test the AI reader |
| Fresh | 29 of 34 | 33 | New everyday messages |
| Address | 40 of 40 | 39 | Used to improve the address rules, so not a fair test |
| Address check | 16 of 20 | 17 | Addresses kept apart. Its misses have not been looked at |

The scores are the same with `--chaos`, where the fake TMS randomly returns errors or loses its answer after booking. **No double bookings in any run.**

Known gaps in the holdout set with rules only: English (18 of 25), Tamil (19 of 25), asking for a person (1 of 4), and some ways of saying STOP (6 of 8). The AI reader covers part of this.

## Feature status

| Feature | Status |
|---|---|
| Booking exactly once: ledger, idempotency keys, read-back, resume after restart | Built. Tested on the fake TMS, and booking checked on the real sandbox |
| TMS retries, back-off, paging, one queue per API key (25 calls a minute) | Built. Tested on the fake TMS. On 27 Dec the live test met a real 429 and we fixed how long a booking waits for it |
| Chat in 4 languages with read-back before booking | Built. Accuracy is in the table above |
| STOP, abuse, disputes, and no false promises | Built |
| Masking of names, phones, addresses and pincodes | Built and tested |
| Pincode serviceability check | Works on the real sandbox |
| Receipt per parcel, and last-chance-first desk queue | Built and tested |
| Console: live list, timeline, take over, hand back, brand settings | Built and tested |
| Console: resolve by hand, private notes, saved replies, waiting time, date filter, CSV download | Built and tested |
| Console: staff book the agreed slot, prepaid switch or return for the customer, through the same once-only ledger | Built, tested, and checked on the real sandbox |
| Desk login: limited tries with a lock, idle log-out, show password, settings page | Built and tested |
| Graders' test hooks | Built, with a contract test |
| Reminders and hand-over to the desk | Built and tested |
| AI reader (Gemma) | Works live. On 25 Dec it picked the right action in 7 of 7 odd messages (English, Hinglish, Hindi, Tamil). Both indirect dates ("a day from now") came out a day late; the read-back lets the customer correct them |
| Browser voice call | Built, not tested |
| Real TMS sandbox | **Works.** On 27 Dec, 17 test customers in four languages were played through the live hooks. New slot, address fix, prepaid, return and STOP each landed once. One return was left waiting after a rate-limit answer; that bug is fixed. Paths are in [app/tms/contract.py](app/tms/contract.py) |
| Postgres | Runs on Neon |
| Live site | Deployed on Vercel. Setup: [docs/HOSTING.md](docs/HOSTING.md) |

Hindi and Tamil replies have not been checked by a native speaker.

## AI usage log

| Where | Tool | What it did |
|---|---|---|
| Building the project | Claude Code (Anthropic) | Wrote most of the code, tests, reply texts and documents. Oviya set the direction and made the product decisions |
| Test messages | Claude Code | Wrote the rephrased and holdout sets, using a separate agent told not to open the app's code |
| Inside the app | Gemma on Cloudflare Workers AI | Turns an unclear, masked message into a structured intent. Never writes to customers. Runs live |

## Folders

| Folder | What is in it |
|---|---|
| `app/agent` | Reading messages, conversation steps, approved replies |
| `app/ledger` | Database tables, bookings, timeline |
| `app/tms` | TMS client, speed limit, request format |
| `app/safety` | Masking and the no-false-promises check |
| `app/web` | Chat, console, test hooks, timer, webhook |
| `app/worker` | Reading the feed, reminders, clean-up |
| `eval` | Scoring script and message sets |
| `tests` | Tests and the fake TMS |
| `data` | Pilot data pack |
