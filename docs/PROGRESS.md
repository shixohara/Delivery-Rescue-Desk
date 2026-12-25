# Progress (25 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** live at https://delivery-rescue-desk.vercel.app (setup: `docs/HOSTING.md`). The judges' flow passes on the live link: new slot, address, prepaid and return each landed in the real TMS. The timer reads the feed and messages customers.
**Scores (real AI on, 25 Dec; rules only in brackets):** odd 31/37 (8). Holdout 91/100 (79), misses never read. Fresh 33/34 (31). Samples 300/300 (300). Rephrased 202/202 (202, tuned on). Address 39/40 (tuned on). Address check 17/20 (16; was 5 before the address fix, misses never read). No double bookings.

**Done 25 Dec:** TMS connection fixed and tested on the sandbox. STOP confirmed once, more wordings. Courier remark and attempt number stored (migration 0002: applied to Neon `dev`, NOT to `production`). Receipt. Last-chance-first queue. Reply rate in the console. Stuck bookings reach the desk. Old addresses fully erased. `docs/discovery.md` and `ARCHITECTURE.md` written.

**Desk upgrade (25 Dec, on the laptop only, not live):** login limits, idle log-out, settings page, new look, resolve, notes, saved replies, CSV. Four reviews done.

**To go live, in this order:** 1) run migrations up to 0003 on the live database (Neon `dev`), 2) push, 3) check the live site.

**Urgent for Oviya:** make the GitHub repo public (it gives 404). Set cron-job.org to every 15 minutes, or Neon's free hours likely run out about 17 Jan.

**Found by the reviews, not fixed (needs Oviya's OK, booking code and test links):**
- The test link accepts any chat's id, so it could act as a real customer.
- STOP during a slow booking gets an error and is lost; a crash during STOP can leave the TMS untold.
- A "yes" days later books a past date. A 500 then a 4xx could allow a second booking.
- One bad feed event stops the timer round. Old chats turn to "[ERASED]" about 23 Jan (set `RETENTION_DAYS=60`).

**Next, in order:**
1. The AI beats rules only on every set that had room, and its code (5c963f4) is already on GitHub. Check `CF_*` are set in Vercel. On odd, 3 of 29 AI calls gave no answer (slowest 6.2s; the gap timeout is 6s).
2. Address rules rewritten 25 Dec: corrections, number and street in two messages, more landmark wordings, full masking. Holdout addresses did not move (15/20), so those 5 have another cause. Finding it means reading them, which uses up holdout for addresses: Oviya's call.
3. Voice call in Chrome. Playwright test. GitHub Actions.

**Watch out:** the live site saves to Neon's `dev` branch, not `production`. It works, so it can stay until after the deadline. To switch: run `alembic upgrade head` on `production` first, then change `DATABASE_URL` in Vercel and redeploy.

**Testing:** a STOP on our own TMS key silences every sandbox-made parcel on that key (they share one phone). This happened 25 Dec 14:05 UTC. Graders' keys are not affected. Run one tester at a time.

**Waiting on Oviya:**
1. OK to push the later commits (console take-over fix, these scores).
2. Hindi and Tamil speakers to read the replies.
3. 16 old commits carry a `Co-Authored-By` line, but the log says none should. Rewrite or leave?
