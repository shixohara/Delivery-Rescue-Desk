# Progress (25 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** live at https://delivery-rescue-desk.vercel.app (setup: `docs/HOSTING.md`). The judges' flow passes on the live link: new slot, address, prepaid and return each landed in the real TMS. The timer reads the feed and messages customers.
**Scores (rules only, no AI):** samples 300/300. Rephrased 202/202 (tuned on, so not an honest score). Holdout 79/100, misses never read.

**Done 25 Dec:** TMS connection fixed and tested on the sandbox. STOP confirmed once, more wordings. Courier remark and attempt number stored (migration 0002: applied to Neon `dev`, NOT to `production`). Receipt. Last-chance-first queue. Reply rate in the console. Stuck bookings reach the desk. Old addresses fully erased. `docs/discovery.md` and `ARCHITECTURE.md` written.

**Next, in order:**
1. Wider AI use is built and tested on a fake AI, **not scored on the real one: do not push until it is**. Run `uv run --env-file .env python -m eval.run --ai`. Rules-only to beat: odd 8/37, holdout 79/100, samples 300/300, rephrased 202/202.
2. Holdout weak spots: STOP 5/8, person 1/4, Tamil 16/25, COD 11/16. Write new wordings; do not read the misses.
3. Voice call in Chrome. Playwright test. GitHub Actions.

**Watch out:** the live site saves to Neon's `dev` branch, not `production`. It works, so it can stay until after the deadline. To switch: run `alembic upgrade head` on `production` first, then change `DATABASE_URL` in Vercel and redeploy.

**Testing:** a STOP on our own TMS key silences every sandbox-made parcel on that key (they share one phone). This happened 25 Dec 14:05 UTC. Graders' keys are not affected. Run one tester at a time.

**Waiting on Oviya:**
1. `CF_ACCOUNT_ID` and `CF_API_TOKEN` in the local `.env`, so the AI can be scored.
2. Hindi and Tamil speakers to read the replies.
3. 16 old commits carry a `Co-Authored-By` line, but the log says none should. Rewrite or leave?
