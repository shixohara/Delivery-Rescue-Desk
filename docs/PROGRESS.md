# Progress (23 Dec 2026, night)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** app built offline and wired together. 109 tests pass. Nothing pushed or deployed. Never run against the real TMS, AI or Postgres.
**Scores (rules only, no AI):** samples 300/300. Rephrased 176/202 (was 61% when unseen). Holdout: not run yet.

**Next, in order (one commit each):**
1. Fix the 26 rephrased misses: `uv run python -m eval.run --set rephrased --show`. Mostly ADDRESS_ISSUE: address given in pieces, "16 not 61" corrections, chatter after the pincode; then Tamil return/opt-out words. Also a pincode-only or "22/4" message is read as a date.
2. Then run `--set holdout` once, WITHOUT reading its misses first: that is the honest score.
3. Tests for `app/agent`, `app/service.py`, `app/worker/jobs.py` (reminders, takeover, desk, restart, AI down). Run `eval.run --chaos`.
4. Easy connecting for Oviya: `python -m app.doctor` (says what is connected or missing) + `docs/CONNECT.md` + a local demo with the fake TMS.
5. Open the real screens in a browser; Playwright test (use installed Edge).
6. GitHub Actions, Vercel config, README, ARCHITECTURE.md, `docs/discovery.md`. Code review.

**Watch out:** every TMS path and field in `app/tms/contract.py` is a GUESS until the docs page is read. Fix that file and `tests/fake_tms.py` together.

**Waiting on Oviya:**
1. STOP: silent (now) or one confirmation? The pilot samples expect one. Switch: `STOP_SEND_CONFIRMATION=true`.
2. OK to open the TMS sandbox docs, and which of the two addresses is live?
3. Hosting: Vercel + Neon? Code works on either; CLAUDE.md and DESIGN still say Oracle.
4. Accounts: Vercel, Neon, Cloudflare.
5. GitHub repo is `Dellivery-Rescue-Desk`; DESIGN says it must be named `delivery-rescue-desk` and public.
