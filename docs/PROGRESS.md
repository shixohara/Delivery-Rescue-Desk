# Progress (27 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. The live link must stay up to 31 Jan.
**Status:** live at https://delivery-rescue-desk.vercel.app. Repo is public. 390 tests pass.

**Done 27 Dec**
- Judge-style test on the live hooks: 17 customers, 4 languages. 16 ended right in the TMS, no double bookings. The one miss (a rate-limit wait that was too short) is fixed and proven live.
- Staff can book the agreed slot, prepaid switch or return from the console. Handing back asks the customer again.
- Pincodes are masked however they are written. Public docs corrected.

**Waiting on Oviya**
1. Branch `claude/message-gaps-160163` (everyday wordings) is not merged. In a trial merge, rules only: odd 8 to 36 of 37, holdout 80 to 81, no set drops, one of its own tests fails ("yes I moved"). It adds new customer wording that needs an OK.
2. Set cron-job.org to every 15 minutes, or Neon's free hours likely run out about 17 Jan.
3. Set `RETENTION_DAYS=60` in Vercel, or old chats turn to "[ERASED]" from about 23 Jan.
4. Hindi and Tamil speakers to read the replies.
5. Try the voice call by speaking to it in Chrome.

**Not built:** GitHub Actions, Playwright tests, sending the chat link by WhatsApp or SMS. The webhook is not registered; polling finds everything.

**Watch out:** the live site uses Neon's `dev` branch, not `production`. Leave it until after judging. To switch: `alembic upgrade head` on `production`, change `DATABASE_URL` in Vercel, redeploy.
**Testing:** a STOP on our own TMS key silences every sandbox-made parcel on that key. Graders' keys are not affected.
