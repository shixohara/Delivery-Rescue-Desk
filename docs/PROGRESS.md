# Progress (27 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. The live link must stay up to 31 Jan.
**Status:** live at https://delivery-rescue-desk.vercel.app. Repo is public. 3,396 tests pass. Last deploy: 27 Dec, with demo access.

**Done 27 Dec**
- Judge-style test on the live hooks: 17 customers, 4 languages. 16 ended right in the TMS, no double bookings. The one miss (a rate-limit wait that was too short) is fixed and proven live.
- Staff can book the agreed slot, prepaid switch or return from the console. Handing back asks the customer again.
- Everyday-wording branch merged.
- Confusing chats go to the control team after one repeat question. The AI can't book a day the customer didn't name.
- With AI: old holdout 100 (tuned on, not fair any more), new holdout 80 on its blind first run (the honest number), 99 after reading and fixing its misses.
- **Live 27 Dec:** voice call that rings silent customers on the chat page, chat windows, history of human-handled chats, richer green and gold, staff bookings leave the queue, one person per chat.
- Also live: female voice on the call; "repeat that" gets the question again.
- Final judge check on the live hooks with a fresh sandbox key: 13 of 13 chats behaved correctly, and the TMS showed each fix once.
- Built, going live after a push: "Call customer" and "Open customer page" in the console (the link shows only on a test site).
- Chats are kept 60 days, so nothing is erased before 31 Jan.
- Pincodes are masked however they are written. Public docs corrected.

**Login lock is OFF on the live site.** Turn it back on: `LOCK_ON = True` in `app/web/sessions.py`, then deploy.
**Demo access is ON:** anyone can open the live console without a password. After 31 Jan set `DEMO_ACCESS=false` in Vercel and redeploy.

**Waiting on Oviya**
1. Set cron-job.org to every 15 minutes, or Neon's free hours likely run out about 17 Jan.
2. Hindi and Tamil speakers to read the replies.
3. Push, then try the voice call by speaking to it in Chrome, from "Open customer page".
3b. Run `deploy/register_webhook.py` once with the live WEBHOOK_SECRET.
4. Log in to the live console and check History and one take-over.
5. Decide: grey "No reply" label, and customers who replied first in the queue?

**Not built:** GitHub Actions, Playwright tests, sending the chat link by WhatsApp or SMS. The webhook is not registered; polling finds everything.

**Watch out:** the live site uses Neon's `dev` branch, not `production`. Leave it until after judging. To switch: `alembic upgrade head` on `production`, change `DATABASE_URL` in Vercel, redeploy.
**Testing:** a STOP on our own TMS key silences every sandbox-made parcel on that key. Graders' keys are not affected.
