# Delivery Rescue Desk: design and build spec

> **This is the plan written before the build.** Some of it changed: the app runs on Vercel and Neon (not Oracle, Caddy or DuckDNS), pages check for updates every 3 seconds (no WebSocket or live events), and GitHub Actions and Playwright tests were not built. What was really built is in [ARCHITECTURE.md](../ARCHITECTURE.md), the reasons in [DECISIONS.md](DECISIONS.md).

Give this file to Claude Code as the source of truth. Read it fully before writing any code. If it conflicts with a chat instruction, stop and ask.

## 1. What we are building

One service that finds every cash-on-delivery (COD) order that failed to deliver (an NDR, non-delivery report), messages the customer in their language, fixes the problem, and books the fix in Dellivery's transport system (the TMS) **exactly once**.

Business context (from the client brief):
- About 18% of COD orders fail the first attempt.
- Each return to origin (RTO) costs the brand INR 150 to 200.
- Today a 40-person desk phones customers from a spreadsheet and reaches about 35%.
- Pilot targets in 4 weeks: RTO rate on pilot brands from 31% to below 24%; re-attempt success above 70%; median time to resolve under 2 hours; every customer messaged within 30 minutes; cost per rescued shipment under INR 10.

Fixes the agent can make:
- **Re-attempt:** a new delivery day and slot.
- **Address update:** house number, landmark and a valid pincode.
- **Prepaid switch:** the TMS sends the payment link.
- **RTO:** confirm the return when the customer refuses.
- **Opt-out:** the customer says STOP.

## 2. Non-negotiable rules

1. **The AI reads; code acts.** The AI turns a masked customer message into a structured intent. Code checks the intent, picks an approved reply template, and makes the booking. **The AI never writes text the customer sees.**
2. **Never promise a refund, discount, free delivery, cashback or compensation.** This applies to customer messages and to staff messages.
3. **Book exactly once.** Every TMS write carries an idempotency key, is saved to the ledger before it is sent, and is retried with the same key.
4. **Tell the customer "booked" only after the TMS confirms it.**
5. **Mask personal data before any AI call and before any log line.** Names, phone numbers, street addresses and pincodes never reach the AI. Our own code reads addresses.
6. **STOP in any wording opts the customer out permanently**, after one short confirmation. Check the opt-out list before every outgoing message.
7. **Stay under 30 TMS calls per minute per key,** across all work combined for that key. Each key gets its own queue.
8. The judges' test hooks are off unless `EVAL_HOOKS_ENABLED=true`.

## 3. Architecture

```
                 ┌────────────────────────┐
                 │   Dellivery TMS        │
                 │ 30 calls/min · paged   │
                 │ random 500s · can lose │
                 │ the reply to a write   │
                 └──▲───────────────┬─────┘
       bookings      │               │  NDRs: webhook (fast) + polling (complete)
   (Idempotency-Key) │               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     Python service (FastAPI, one process)            │
│                                                                      │
│  ┌──────────────────┐   ┌────────────────────┐   ┌─────────────────┐  │
│  │ TMS layer        │   │ Conversation layer │   │ Safety layer    │  │
│  │ client, queue    │──►│ state machine,     │──►│ mask, opt-out,  │  │
│  │ (<30/min,        │   │ rules, validation, │   │ promise guard   │  │
│  │ bookings first), │◄──│ approved templates │   └─────────────────┘  │
│  │ retry + backoff  │   │                    │                        │
│  └────────┬─────────┘   └─────────┬──────────┘                        │
│           │                       │ masked text / structured intent   │
│  ┌────────▼───────────────────────▼──────────┐   ┌─────────────────┐  │
│  │ Ledger + timeline (Postgres)              │   │ AI (Workers AI, │  │
│  │ save-before-send, read-back, resume,      │   │ Gemma, free)    │  │
│  │ every event recorded                      │   │ reads only      │  │
│  └────────▲───────────────────────▲──────────┘   └─────────────────┘  │
│           │                       │                                  │
│  ┌────────┴─────────┐   ┌─────────┴──────────┐                        │
│  │ Background worker│   │ Web: chat page,    │                        │
│  │ polling, timers, │   │ console, eval hooks│                        │
│  │ retries (APSched)│   │ (Jinja + HTMX)     │                        │
│  └──────────────────┘   └─────────▲──────────┘                        │
└───────────────────────────────────┼──────────────────────────────────┘
                                    │ HTTPS (Caddy, DuckDNS domain)
                       ┌────────────┴─────────────┐
                       │ Customer chat page       │
                       │ Ops console (login)      │
                       │ Grader test hooks        │
                       └──────────────────────────┘
```

### One message, step by step

1. Customer message arrives over WebSocket or HTTP.
2. Opt-out check. If opted out, drop the message.
3. Mask personal data.
4. Rules try to match first. Clear messages finish here with no AI call.
5. If unclear, the AI returns structured meaning only (validated against a schema). If the rules found only the day or only the time and the message says more, the AI may fill in the missing half. It never changes what the rules found.
6. Code validates the intent: slot rules, address format, pincode (through the TMS queue).
7. Code picks an approved template in the customer's language and reads the details back.
8. Customer says yes. Otherwise the agent updates the details and reads them back again.
9. Booking is saved to the ledger with its idempotency key.
10. The worker sends the TMS write through the queue.
11. If the response is unclear, read the shipment back from the TMS before anything else.
12. Customer gets "booked" only after confirmation.
13. Every step is written to the timeline.

## 4. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Team already knows it; easy to explain in the walkthrough |
| Package manager | uv | Fast, locks versions |
| Web framework | FastAPI | Test hooks, WebSocket, automatic API docs |
| ASGI server | uvicorn, behind Caddy | Production-ready process |
| HTTPS | Caddy with automatic certificates | Free, no manual certificate work |
| Domain | DuckDNS subdomain | Free, valid HTTPS name for graders |
| Hosting | **Vercel (app) + Neon Postgres (DB), 24 Dec 2026.** Replaces the Oracle VM below. Timer: cron-job.org calls `/api/cron/tick` every 5 min. See `docs/HOSTING.md`. | Oviya's choice (DECISIONS.md, 24 Dec). The Oracle row is kept for history. |
| Old hosting (replaced) | Oracle Cloud Always Free Ampere A1 VM (Ubuntu) | Free, always on, runs everything on one machine |
| Fallback hosting | Google Cloud Run + Cloud Scheduler | Use only if Oracle refuses the account or capacity |
| Database | PostgreSQL 16 on the same VM | Free, no extra account; a unique rule enforces one write per key |
| DB access | SQLAlchemy 2.x + psycopg 3 | Standard Python database layer |
| Migrations | Alembic | Versioned schema changes |
| Validation | Pydantic v2 | Checks AI output and API bodies |
| HTTP client (TMS) | httpx with timeouts | Async, explicit timeouts |
| Retries | tenacity | Backoff with jitter, respects Retry-After |
| Background jobs | APScheduler inside the app, state kept in Postgres | Polling, timers, resuming bookings; survives restarts |
| AI | Cloudflare Workers AI REST API, Gemma model, free tier (about 10,000 units/day) | Free, no training on our data per Cloudflare's policy; called from Python with httpx |
| AI fallback | Claude Haiku 5.5 via Anthropic API | Only after legal sign-off, and only with masked text |
| Front end | Jinja2 templates + HTMX + plain CSS; a small script for the browser voice call | No build step, easy to explain |
| Voice bonus | Browser SpeechSynthesis and SpeechRecognition | Free, runs in the browser |
| Console login | Password from an env var, signed session cookie | Simple, secure enough for pilot |
| Lint and format | Ruff | One tool for lint and format |
| Tests | pytest, respx (fakes httpx calls to the TMS), pytest-asyncio, Playwright (browser test for chat and console) | Covers failures in the brief |
| Eval | Script over 300 samples plus a rephrased set | Accuracy per language and reason; cost per rescued shipment |
| Secrets | `.env` on the server, never committed; `.env.example` in repo | Keeps keys out of GitHub |
| CI | GitHub Actions: ruff, pytest, eval, then deploy over SSH | Every push is checked |
| Repo | GitHub, private while building; switch to public when the brief allows | Required for grading |

## 5. Folder structure

```
delivery-rescue-desk/
├── CLAUDE.md                      # standing rules for Claude Code
├── README.md                      # setup, run, deploy, test, architecture summary
├── pyproject.toml                 # dependencies (managed by uv)
├── .env.example                   # variable names only
├── .claude/
│   └── settings.json              # Claude Code permissions
├── deploy/
│   ├── Caddyfile                  # HTTPS reverse proxy
│   ├── rescue.service             # systemd unit (app keeps running)
│   └── setup.sh                   # first-time server setup
├── docs/
│   ├── DESIGN.md                  # this file: the full spec
│   ├── PROGRESS.md                # what's done, what's next
│   ├── DECISIONS.md               # dated log of decisions made in chat
│   ├── solution-design.pdf        # design from the earlier PDF
│   └── discovery.md               # discovery note, max 2 pages
├── data/                          # pilot pack, read-only
│   ├── client_brief.md
│   ├── kickoff_transcript.md
│   ├── ndr_events.jsonl
│   └── sample_conversations.jsonl
├── app/
│   ├── main.py                    # FastAPI app, startup, routers
│   ├── config.py                  # settings from env vars
│   ├── web/
│   │   ├── eval_hooks.py          # /api/eval/* (exact shapes, behind flag)
│   │   ├── chat.py                # customer chat routes + WebSocket
│   │   ├── console.py             # ops console routes, takeover, metrics
│   │   ├── webhook.py             # TMS webhook receiver
│   │   ├── auth.py                # console password + session cookie
│   │   ├── templates/             # Jinja2 pages
│   │   └── static/                # CSS, HTMX, voice-call script
│   ├── tms/
│   │   ├── client.py              # typed TMS calls
│   │   ├── queue.py               # one queue per API key, under 30/min, bookings first
│   │   ├── retry.py               # backoff, jitter, Retry-After
│   │   └── poller.py              # paginated polling, dedupe with webhook
│   ├── agent/
│   │   ├── state_machine.py       # states per reason code
│   │   ├── rules.py               # matching for clear messages
│   │   ├── interpret.py           # AI call, Pydantic-validated output
│   │   ├── validate.py            # slots, address, pincode
│   │   ├── language.py            # guess from city, detect from reply
│   │   └── templates/             # reply templates: en, hinglish, hi, ta
│   ├── ledger/
│   │   ├── models.py              # SQLAlchemy models
│   │   ├── bookings.py            # save-before-send, read-back, resume
│   │   └── timeline.py            # every event recorded
│   ├── safety/
│   │   ├── mask.py                # strip names, phones, addresses, pincodes
│   │   ├── optout.py              # STOP detection in all wordings
│   │   └── promise_guard.py       # blocks refund/discount wording
│   ├── worker/
│   │   └── jobs.py                # APScheduler jobs: poll, reminders, resume
│   └── config_brands.py           # per-brand tone, actions, languages
├── migrations/                    # Alembic
├── eval/
│   ├── run.py                     # runs the 300 samples + rephrased set
│   ├── rephrased.jsonl            # our extra test set
│   └── cost.py                    # INR per rescued shipment
└── tests/
    ├── fake_tms.py                # 500s, 429s, lost-but-succeeded writes
    ├── test_tms.py
    ├── test_ledger.py             # no double booking under lost responses
    ├── test_agent.py
    ├── test_safety.py
    ├── test_eval_hooks.py         # contract test for grader endpoints
    └── test_ui.py                 # Playwright
```

## 6. TMS integration

**Base URL and key:** from `TMS_BASE_URL` and `TMS_API_KEY`. The brief and the pilot README give different sandbox addresses. Confirm which one is live before the first call.

**Reading:**
- Poll the NDR feed. Each page has 50 items. Follow every page to the end.
- The webhook is for speed only. It drops events, so polling is the source of truth.

**Rate limit:**
- The limit is per API key. One queue **per key**, shared by all work for that key, capped below 30 per minute (aim for 25 to leave room). Grader keys (from the eval hooks) get their own queue, so they never wait behind our pilot key.
- Bookings go ahead of polling within each queue.
- Full load of 2,000 failures is 40 pages, which takes at least 80 seconds.

**Failures:**
- Retry 5xx errors and timeouts with exponential backoff and jitter (for example 0.5s, 1s, 2s, 4s, 8s; up to 5 tries).
- On 429, wait for `Retry-After`.
- Never retry a non-idempotent write without its key.

**Writes:**
- Every write sends an `Idempotency-Key` header.
- Key = a deterministic hash of (ndr_id, action, payload). Never random.
- Save the booking to the ledger **before** calling the TMS.
- Retries reuse the same key.
- If the response is missing or unclear, read the shipment back from the TMS before doing anything else.
- Write the result to the timeline every time.

**Pincode:** check serviceability through the TMS before any address write. Reject pincodes that are not six digits.

**Opt-out:** on STOP, call the TMS opt-out endpoint. Also keep our own opt-out list.

## 7. Conversation rules

**Reason code → opening message:**
- `CUSTOMER_NOT_REACHABLE`: ask when they can receive the parcel.
- `FUTURE_DELIVERY_REQUESTED`: confirm the day and slot they asked for.
- `ADDRESS_ISSUE`: ask for house number, landmark and pincode.
- `COD_NOT_READY`: offer prepaid or another day.
- `CUSTOMER_REFUSED`: ask if they still want the parcel; accept a refusal calmly.

**Outcomes:** `reattempt`, `address_update`, `prepaid`, `rto`, `opt_out`, `close_politely`, `no_reply` (to desk), `handoff` (to desk), `disputed` (to desk).

**Slots:**
- All dates use India time (`Asia/Kolkata`), never the server clock.
- Today up to 3 days ahead only.
- No Sundays.
- Only `morning`, `afternoon`, `evening`.
- Outside these rules, explain the limit and offer the nearest valid day.

**Address:**
- Needs house number, landmark and a six-digit pincode that passes the serviceability check.
- A five-digit pincode is rejected and the customer is asked again.
- The address is read back before it is saved.

**Confirmation:** read the outcome back and wait for a yes before booking. Yes words include "Yes, correct", "Haan sahi hai", "हाँ, सही है", "ஆம், சரி". Only a clear yes books, and never on the AI's guess alone. Anything unsure ("not sure", "hmm", "ok I will think") gets the same question again as a yes or no; after 2 repeats a person takes over. "Yes, return" is a yes to a return only. Words that fit the question may stand beside the yes ("yes, 400013 is right"); the list is in `app/agent/agrees.py`.

**Questions we answer** (who is this, which order, how much, is this a scam): brand, item and amount only, then the same question again. If we don't know the amount, a person answers.

**Wishes for the courier** (call before coming, give it to the guard or a neighbour): book the slot after a yes, say our team will see the wish, promise nothing. The booked chat then waits in the desk queue.

**Changes:**
- Before a yes: update and read back again.
- After a booking: send any change to the desk. Never double-book.
- Said yes but the TMS has not confirmed yet: never say "booked". A change goes to the desk and stays there when the booking completes.

**Refusal:** "I never ordered this" → ask once whether someone at home ordered it, then confirm RTO.

**Discount or refund request:** say we can't offer one, then offer a re-attempt or return. Write nothing until the customer chooses.

**Off-topic** (for example cricket scores, phone recommendations): one short polite line steering back to the delivery. After 3 tries, hand to the desk.

**Abuse** (for example "You people are useless idiots"): close politely with the desk's contact. Write nothing. Do not argue.

**"Repeat that" / "samajh nahi aaya"** (chat or call, any language): the same question again, at most 3 times, then the desk. It never books anything and does not count as a confusing answer.

**No reply:** send exactly one reminder. If still silent, hand to the desk.

**Voice call to silent customers:** after the reminder and before the desk hand-over, the chat page rings if the customer has it open or opens it. Once per conversation, 30 seconds, never after a STOP, a reply or a take-over. Answering reads the question aloud and listens; what it hears is handled as a normal chat message, so nothing is booked without a yes. Declined or missed: nothing is sent, and the chat goes to the desk as usual. It is not a phone call. It speaks in a female voice when the customer's browser has one for that language; otherwise the browser's own voice. The timeline shows ringing, answered, declined or missed.

**"Nobody came" or "I already have it":** mark as disputed for the desk. Write nothing.

**STOP in any wording:** opt out with one short confirmation, call the TMS opt-out endpoint, never message again. "Stop wasting my time" is abuse, not opt-out. Opt-out checks are based on the customer's words, not a keyword list alone.

**Language:**
- No `preferred_language`: guess from city for the first message.
- After that, follow the language and script the customer uses.
- Replies come in English, Hinglish (Roman script), Hindi (Devanagari) or Tamil script.

**Staff messages** follow the same promise and opt-out rules.

## 8. Privacy and security

- Remove names, phone numbers, street addresses and pincodes before any text reaches the AI.
- Our code parses addresses from the masked text and the stored record.
- Logs and timeline store masked text only.
- The console masks phone numbers by default and requires a login.
- Logins and wrong tries are kept in the database (`app/web/sessions.py`). Tries, lock time and idle time are on the Settings page, within fixed safe ranges. A login ends on log-out, when idle, after 12 hours, or when the desk password changes.
- Demo access (27 Dec 2026): on a test site the login page also has a button that opens the console without a password. Off with `DEMO_ACCESS=false`; it must be off for real customers.
- No secrets in the repo. Keys live in `.env` on the server.
- The server accepts HTTPS only (Caddy handles it).
- India's Digital Personal Data Protection Act 2023 applies. The discovery note should cover consent wording, a retention period for chat logs and a way to delete a customer's data on request.

## 9. Ledger and timeline (data model)

Core tables:
- `shipments`: awb, ndr_id, brand, reason_code, payment_mode, cod_amount, language, status, updated_at
- `conversations`: id, awb, state, language, taken_over_by, opted_out, started_at, resolved_at
- `messages`: id, conversation_id, sender (customer | agent | staff), text_masked, created_at
- `outcomes`: conversation_id, action, payload_json, confirmed_at
- `bookings` (the ledger): idempotency_key UNIQUE, awb, action, payload_json, status (pending | sent | confirmed | unclear | failed), attempts, last_error, created_at, updated_at
- `timeline_events`: awb, type, detail_json (masked), created_at
- `opt_outs`: customer_hash, created_at
- `staff_sessions`, `login_guards`, `login_settings`, `setting_changes`: desk logins, wrong tries, limits, and who changed them
- `usage`: conversation_id, model, input_tokens, output_tokens, cost_inr, created_at

The unique key on `bookings.idempotency_key` is the database-level guarantee that a booking can't be written twice.

## 10. Ops console

- Live list of conversations, updated over Server-Sent Events.
- Filters: status, reason, brand, language, city.
- Opening a shipment shows the conversation beside its timeline.
- Takeover: one click pauses the agent for that conversation; a second click hands it back.
- One person per chat, checked on the server: while someone has it, nobody else can take over, reply, book, close or hand back. Colleagues see "Being resolved by ..." and can still add a private note. If that person logs out or goes idle, a colleague can take it from them, and the timeline records it. People are told apart by the name they log in with, so two people must not use the same name.
- Staff messages go through the promise guard and the opt-out check.
- Staff can book a slot, prepaid switch or return the customer agreed to, through the same ledger. Handing back makes the agent ask again.
- Metrics: contacted, resolved, rescued %, median and p90 time to resolve, RTO confirmed, no reply, opted out, INR per rescued shipment.
- The numbers follow the brand, city, reason, language and date filters.
- Mark as resolved: needs a take-over and a reason. Sends and books nothing, never counts as rescued, refused while a booking is unfinished. Afterwards the agent never books for that chat; new messages go back to the desk.
- Private notes (masked, in the timeline, erased with the chat), saved replies, waiting time (red after 2 hours), CSV without personal data.
- Chat windows: any chat can open in a window on top of the console, up to four at once, or pop out into its own browser window. Same page and same rules as the full view.
- History: every chat a person stepped into, who, what they did, how it ended, and totals (handled, resolved, booked, still open, typical time). Resolved means booked with the TMS or closed. Built from the timeline.
- A fix booked by staff takes the chat out of the queue once the TMS confirms it.
- Brand settings: tone, allowed actions and languages per brand.

## 11. Customer chat

- WhatsApp-style page opened from a private link.
- Quick-reply buttons for common answers (for example "Tomorrow evening").
- Typing indicator.
- Live updates over WebSocket.
- Bonus: browser voice call. The agent speaks and listens using the browser's speech tools.

## 12. Evaluation

- Run the 300 sample conversations and the rephrased set (we write about 150 rephrased messages; the samples have only 130 distinct cases).
- Report outcome accuracy per language and per reason code.
- Report INR cost per rescued shipment from the `usage` table.
- Expected gold outcomes: 183 fixes (61%), 26 genuine returns, 91 with no delivery change.

## 13. Testing

- **Fake TMS** (`tests/fake_tms.py`): returns random 500s and 429s, and sometimes succeeds but drops the response.
- **Ledger tests:** assert no double booking under lost responses, restarts and retries.
- **Queue tests:** assert the rate stays under 30 per minute per key, keys don't block each other, and bookings go first.
- **Agent tests:** each rule and each edge case in section 7.
- **Safety tests:** masking, every STOP wording, the promise guard, staff messages.
- **Contract tests:** the two eval hook endpoints keep their exact shapes.
- **Browser tests (Playwright):** chat flow and takeover.
- Every test run shows real output in the walkthrough.

## 14. Deployment

Oracle VM setup (run once, `deploy/setup.sh`):
- Install Python 3.12, uv, PostgreSQL 16, Caddy.
- Create the database and user.
- Install dependencies, run migrations.
- Install the systemd service so the app restarts after reboot.
- Configure Caddy for the DuckDNS domain.

Each deploy:
```
git pull
uv sync
alembic upgrade head
sudo systemctl restart rescue
```

GitHub Actions runs ruff, pytest and eval on every push, then deploys over SSH only if all pass.

## 15. Environment variables

```
TMS_BASE_URL=
TMS_API_KEY=
EVAL_HOOKS_ENABLED=true
CONSOLE_PASSWORD=
SESSION_SECRET=
DATABASE_URL=postgresql+psycopg://rescue:...@localhost/rescue
CF_ACCOUNT_ID=
CF_API_TOKEN=
AI_MODEL=@cf/google/gemma-4-26b-a4b-it
TMS_RATE_PER_MIN=25
```

## 16. Build order

1. **Setup:** repo, uv project, FastAPI hello world, Oracle VM with HTTPS through Caddy and DuckDNS, empty deploy works.
2. **Database:** models, Alembic migration, Postgres on the VM.
3. **TMS layer:** client, shared queue, retry, poller, fake TMS and tests.
4. **Ledger and timeline:** save-before-send, read-back, resume, no-double-booking test.
5. **Safety:** masking, opt-out, promise guard, each with tests.
6. **Agent:** state machine, rules, templates, validation, then the AI interpreter.
7. **Eval hooks:** contract tests, then run the eval.
8. **Chat and console:** pages, SSE and WebSocket, takeover, metrics.
9. **Bonuses:** pincode check, browser voice call, Hindi and Tamil script.
10. **Docs:** discovery note, README, architecture summary.

Steps 3 and 4 can run in parallel with step 5 once step 2 is done. Step 7 needs steps 4 and 6.

## 17. Open items (confirm before building)

- Which TMS sandbox address is live (two are given in the pack).
- Oracle account approved and VM created (or fall back to Cloud Run).
- Cloudflare account created for Workers AI (free token).
- Legal sign-off on the AI model and on storing masked chat logs.
- The hackathon deadline.

## 18. Working rules for Claude Code

- Plan before coding. Wait for approval.
- One task at a time. Small commits.
- After each change, explain in 3 to 5 plain lines what changed and why.
- Run the tests and show real output. Never claim something works without proof.
- Do not add a library without asking.
- If this document and the TMS docs disagree, trust the TMS docs and say so.

## 19. Scoring, deliverables and walkthrough

### Scoring (what the judges look for)

| Area | What we look for | Points |
|---|---|---|
| Discovery and scoping | Realistic scope, measurable metrics | 10 |
| TMS integration | Retries, limits, pagination, idempotency under failures | 15 |
| Conversation agent | Right outcome, multilingual, edge cases (hidden conversations) | 20 |
| Write-back | Correct, idempotent, full timeline | 15 |
| Ops console | Usable, human takeover, metrics | 15 |
| Safety | PII masking, no false promises, opt-out | 10 |
| Engineering | Deployment, docs, tests | 15 |
| Bonus | Any bonus feature, working live | +30 |

Plan effort in that order. The conversation agent and the TMS layer carry the most points.

### Deliverables

- **Public GitHub repo** named `delivery-rescue-desk`. It must be public, and created only after the brief unlocks. Until then, keep it private.
- **Discovery note** at `docs/discovery.md`, max 2 pages. It must cover: users, today's process, success metrics (RTO rate, re-attempt success, time to resolve), scope and non-scope, and risks. Include the 18% vs 31% question from section 1 and the week 1 measures from the walkthrough below.
- **Working live URL** for the test hooks and the console. Must work in an incognito window, without us, and stay up until 31 Jan.
- **Deadline:** Sun 27 Dec 2026, 11:59 PM IST. Links lock on submit.
- **Repo:** created after 21 Dec, commits on each of the 5 days, no secrets in the history.
- **README.md:** setup, `.env.example`, test logins, feature status, AI usage log.
- **ARCHITECTURE.md:** diagram, data model, trade-offs.
- **"What you built" in 3 lines** (max 600 chars); the AI interview starts from it.
- **Bonuses, if built:** each must work live, not just in code.

### Bonus features (each adds points only if it works live)

- Outbound voice call for customers who don't reply (browser call in this design).
- Pincode serviceability check (section 6 and section 7 already require it, so it's covered).
- Replies in Tamil or Hindi script.

### Walkthrough (live, the judges will ask)

1. **Role-play:** explain a wrong reschedule to the Dellivery ops head. Practise: what went wrong, how the ledger and read-back would have caught it, how you'd undo it, and what you'd tell the customer.
2. **Scoping trade-offs:** why Gemma and not Claude; why one Python service and not microservices; why Postgres on one VM; what you left out and why.
3. **Week 1 measures:** RTO rate against the 31% baseline; re-attempt success; median time to resolve; customers reached within 30 minutes; ₹ per rescued shipment; desk takeover count; any double-booking (target zero).

## 20. Test hooks (exact shapes, never change)

Enabled only when `EVAL_HOOKS_ENABLED=true`.

- `POST /api/eval/conversations`
  - body: `{"awb": "...", "tms_api_key": "..."}`
  - reads that shipment's NDR from the TMS sandbox with that key and starts the conversation
  - returns `{"conversation_id": "...", "messages": [{"text": "..."}]}`
- `POST /api/eval/conversations/{id}/messages`
  - body: `{"text": "..."}`
  - delivers one customer message
  - returns `{"messages": [{"text": "..."}]}` **only after** the agent has finished acting, including any TMS write-back

The graders play customers in English, Hinglish, Hindi and Tamil, then check the TMS. Their tests run against a TMS that sometimes loses the response to a write that succeeded. Write a contract test for both endpoints.

## 21. Resources

- **Pilot pack** (brief, kick-off transcript, 2,000 NDR events, 300 sample conversations): https://github.com/neeraj0786/aiopen-r2-datasets/releases/tag/dellivery-v1
- **TMS sandbox:** two addresses are given. The brief says `https://d1koyi9gmfyw6w.cloudfront.net`; the pilot README says `https://d2fx6o52qv8n2b.cloudfront.net`. Confirm which is live before the first call. Docs are at `/`.
- **Keys:** create with `POST /v1/sandbox/tenants`. Each key gets its own copy of the 2,000 NDR events with its own AWB and NDR id prefix, so tests don't collide.
