# Progress (23 Dec 2026, night)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** app built offline and wired together. 156 tests pass. Pushed to GitHub up to `4296543`; not deployed. Never run against the real TMS, AI or Postgres.
**Scores (rules only, no AI):** samples 300/300. Rephrased 202/202 (tuned on, so not an honest score). Holdout 79/100, misses never read (was 70).

**Next, in order (one commit each):**
1. Weak on holdout: STOP 5/8 (safety, do first), person 1/4, Tamil 16/25, future-date chats 13/20, COD 11/16. Improve by writing NEW wordings ourselves; do not read holdout misses. The AI step should also help once connected.
2. More tests for `app/service.py`, `app/worker/jobs.py` (reminders, takeover, desk, restart, AI down).
3. Easy connecting for Oviya: `python -m app.doctor` (says what is connected or missing) + `docs/CONNECT.md` + a local demo with the fake TMS.
4. Open the real screens in a browser; Playwright test (use installed Edge).
5. GitHub Actions, Vercel config, ARCHITECTURE.md, `docs/discovery.md`. Code review.

**Watch out:** every TMS path and field in `app/tms/contract.py` is a GUESS until the docs page is read. Fix that file and `tests/fake_tms.py` together.

**Waiting on Oviya:**
1. STOP: silent (now) or one confirmation? The pilot samples expect one. Switch: `STOP_SEND_CONFIRMATION=true`.
2. OK to open the TMS sandbox docs, and which of the two addresses is live?
3. Hosting: Vercel + Neon? Code works on either; CLAUDE.md and DESIGN still say Oracle.
4. Accounts: Vercel, Neon, Cloudflare.
5. README is done; update its status, scores, live login and clone link as things change. GitHub repo is `Dellivery-Rescue-Desk`; DESIGN says it must be named `delivery-rescue-desk` and public.
