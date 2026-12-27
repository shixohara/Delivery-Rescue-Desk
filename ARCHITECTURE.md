# Architecture

This service messages customers whose cash-on-delivery parcel failed (an NDR), agrees a fix, and books it in the courier's system (the TMS) **exactly once**.

## The main rule: the AI reads, code acts

- Simple rules read each message first. Only if they cannot, a masked copy goes to a small AI model.
- The AI fills in a short form, such as "re-attempt, 2 days, evening". Code checks the form.
- Code decides what to do, picks an approved reply, and makes the booking.
- The AI never writes to a customer and never calls the TMS.
- Nothing is booked until the customer says yes to a read-back of the plan.

## Flow

```mermaid
flowchart TD
    Timer[cron-job.org, every 5 minutes] --> Poll[Read every page of the NDR feed]
    Hook[TMS webhook, a hint only] --> Fetch[Read that failed delivery from the TMS]
    Poll --> Start[Save the shipment and open a chat]
    Fetch --> Start
    Start --> Msg[Customer writes in the chat page]
    Msg --> Mask[Mask personal data, store the message]
    Mask --> Opt{Already opted out?}
    Opt -- yes --> Silent[No reply]
    Opt -- no --> Rules{Do the rules understand it?}
    Rules -- yes --> Decide[Code checks the request and decides]
    Rules -- no --> AI[AI reads the masked text]
    AI --> Decide
    Decide -- STOP --> Block[Block the customer, tell the TMS]
    Decide -- needs a person --> Desk[NDR desk, in the console]
    Decide -- unclear or not confirmed --> Reply[Approved reply]
    Reply --> Msg
    Decide -- customer said yes --> Ledger[(Save the booking in the ledger)]
    Ledger --> Send[Send to the TMS with a fixed key]
    Send -- confirmed --> Booked[Tell the customer: booked]
    Send -- answer unclear --> Back[Read the shipment back]
    Back -- it is there --> Booked
    Back -- not there --> Send
```

All TMS paths and request shapes live in one file: `app/tms/contract.py`.

## Booking exactly once

1. **Save first.** The booking is written to our `bookings` table before the TMS is called.
2. **Same key every time.** The `Idempotency-Key` is a hash of the NDR id, the action and its details. A retry sends the same key, so the TMS can ignore a repeat.
3. **Read back when unclear.** If a write gets no answer, we read the shipment before sending again. A 5xx error is retried with the same key, and read back if it keeps failing.
4. **One live booking per NDR.** A unique index in the database refuses a second one, even with different details. Failed bookings and opt-outs do not count.
5. **One sender at a time.** A worker takes a 240-second lease on a booking. If the app stops, the next timer run picks it up and reads the shipment back first.

The customer hears "booked" only when the status is `confirmed`.

## The receipt

Each parcel has a plain-language receipt at the top of its console page: what the courier said, what the customer said, what we understood, what we asked, the yes, and the booking. It only repeats saved facts. If the courier and customer disagree, it says "Stories don't match" and never picks a side. Code: `app/web/receipt.py`.

The desk queue puts the last chance first: most failed attempts, then most cash, then longest wait.

## When a person takes over

- One click pauses the agent. Staff see the chat, the receipt, the timeline and private notes.
- Staff can book the agreed slot, prepaid switch or return. It uses the same rules, ledger and key as the agent, so it can't double-book.
- Staff messages pass the promise check and the opt-out check.
- **Call customer** makes the customer's open chat page ring. The agent does the talking, with the same rules as in text.
- **Open customer page** appears only while the test hooks are on, because whoever opens it can write as the customer. On a real site it stays hidden.
- Handing back makes the agent ask the customer again, unless a booking exists.

## Getting into the console

- **Staff** log in with a name and the desk password. A login is a random token in a cookie; the database keeps only its keyed hash. It ends on log-out, when idle, after 12 hours, or when the password changes.
- **Demo access** opens the console without a password, for judges. Each visitor becomes "Demo user" plus a number, because the one-person-per-chat rule tells people apart by name. They can do everything staff can.
- It is on only while the test hooks are on, or if `DEMO_ACCESS=true`. `DEMO_ACCESS=false` removes it. It must be off for real customers.
- A lock after too many wrong passwords is built and tested, but switched off for now (`LOCK_ON` in `app/web/sessions.py`).

## Rate limit

The TMS allows 30 calls a minute per key. We stop at 25, and settings cannot raise it above 29. The count is kept in the database, so it holds across several copies of the app. Each key has its own limit. Polling leaves 8 places free for bookings and other live calls. After a 429, every call on that key waits. A booking waits out a full minute before it gives up.

## Privacy and opt-out

- **Masking:** names, phone numbers, addresses and pincodes are hidden before text goes to the AI, the messages table or the timeline.
- **What we do keep:** the customer's name and address line, so that we know what to mask. Phone numbers are stored only as a keyed hash and the last four digits. An address being corrected is held until its booking is confirmed.
- **Clean-up:** after 60 days, names, addresses and message text are erased, including half-given addresses in unfinished chats.
- **STOP:** we save the opt-out, end all of that customer's chats and tell the TMS. The live setting sends one confirmation first, then nothing. Agent and staff messages both check the opt-out list.
- **Promises:** agent replies are fixed text. Staff messages that mention refunds, discounts or free delivery are blocked.

## Data model

| Table | What it holds |
|---|---|
| `tenants`, `tms_calls` | Each TMS key, and its recent calls for the rate limit |
| `shipments` | One row per NDR |
| `conversations`, `messages` | Chat state and masked text |
| `bookings` | The ledger: key, action, status, attempts |
| `timeline_events` | Messages, decisions, TMS calls and read-backs for a shipment |
| `opt_outs` | Hashes of customers who said STOP |
| `staff_sessions`, `login_guards`, `login_settings`, `setting_changes` | Desk logins, wrong tries, limits, and who changed them |
| `usage`, `brand_settings` | AI use and cost; tone, actions and languages per brand |

## What breaks, and what happens

| Failure | Result |
|---|---|
| TMS returns 5xx or cannot be reached | Up to 5 tries, with growing random waits |
| Write succeeds but the answer is lost | Read back, find it, mark it confirmed. No second write |
| TMS is down for longer | Customer hears it is being saved. The timer keeps trying |
| TMS refuses a booking | The chat goes to the desk |
| Pincode check gets no answer | The chat goes to the desk. No address is written |
| App stops during a booking | The next timer run resumes it, reading back first |
| Webhook event is lost | Polling finds it |
| AI is down or gives a bad answer | Rules still work. We ask again, then pass it to the desk |
| Timer stops | Open chats still work. New NDRs from polling, reminders and unfinished bookings wait |

## Hosting

The app (Python, FastAPI) runs on Vercel. The database is Postgres 18 on Neon, with separate `production` and `dev` branches. The AI model is Gemma on Cloudflare Workers AI.

Vercel sleeps between visits, so it cannot run its own timer. Instead, cron-job.org calls `/api/cron/tick` every 5 minutes with a secret. State is kept in Postgres, not in the app's memory. Setup is in [docs/HOSTING.md](docs/HOSTING.md).

## Trade-offs

| Choice | Gain | Cost |
|---|---|---|
| Rules before AI | Fast, free and predictable | New wordings need new rules or the AI |
| Fixed replies | No invented promises | Less natural. Each language needs checking |
| One service, one database | Simple to run and explain | Parts cannot be scaled separately |
| Free outside timer | No cost | Up to 5 minutes' delay, and one more service to depend on |
| Pages check for updates every 3 seconds | Works on hosts that sleep | More requests than a live connection |

## Known limits

- The app creates a private chat link but does not send it by WhatsApp or SMS.
- Masking uses patterns and known values, so an unusual address could slip through.
- Opt-outs belong to one TMS key. They depend on `SESSION_SECRET`: changing it would stop old opt-outs from matching.
- TMS keys are stored unencrypted in the database.
- While demo access is on, anyone with the link can act as staff. The site holds test data only.
- On graders' test keys, STOP applies to one parcel, because the sandbox gives every test parcel the same phone number. For pilot customers it covers all their parcels.

## What would change at scale

- **Ask for a higher TMS limit first.** At 25 calls a minute, it is the main bottleneck.
- Move polling and bookings to an always-on worker with a real queue.
- Add a messaging channel with delivery receipts.
- Use a separate, permanent secret for opt-outs, and encrypt stored keys and addresses.
- Turn demo access off and the login lock on.
- Add staff accounts, and alerts for a stopped timer or stuck bookings.
