# Progress (23 Dec 2026, night)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** app built offline and wired together. 109 tests pass. Pushed to GitHub up to `4296543`; not deployed. Never run against the real TMS, AI or Postgres.
**Scores (rules only, no AI):** samples 300/300. Rephrased 176/202 (was 61% when unseen). Holdout 70/100 on first run, misses not read (weak: Tamil 11/25, address 9/20, asking for a person 1/4, STOP 5/8). Same scores with `--chaos`, 0 double bookings.

**Next, in order (one commit each):**
1. Fix the 26 rephrased misses: `uv run python -m eval.run --set rephrased --show`. Mostly ADDRESS_ISSUE: address given in pieces, "16 not 61" corrections, chatter after the pincode; then Tamil return/opt-out words. Also a pincode-only or "22/4" message is read as a date.
2. Re-run `--set holdout` after the fixes, still WITHOUT reading its misses. Note: plain `eval.run` runs all three sets.
3. Tests for `app/agent`, `app/service.py`, `app/worker/jobs.py` (reminders, takeover, desk, restart, AI down).
4. Easy connecting for Oviya: `python -m app.doctor` (says what is connected or missing) + `docs/CONNECT.md` + a local demo with the fake TMS.
5. Open the real screens in a browser; Playwright test (use installed Edge).
6. GitHub Actions, Vercel config, ARCHITECTURE.md, `docs/discovery.md`. Code review.

**Watch out:** every TMS path and field in `app/tms/contract.py` is a GUESS until the docs page is read. Fix that file and `tests/fake_tms.py` together.

**Waiting on Oviya:**
1. STOP: silent (now) or one confirmation? The pilot samples expect one. Switch: `STOP_SEND_CONFIRMATION=true`.
2. OK to open the TMS sandbox docs, and which of the two addresses is live?
3. Hosting: Vercel + Neon? Code works on either; CLAUDE.md and DESIGN still say Oracle.
4. Accounts: Vercel, Neon, Cloudflare.
5. README is done; update its status, scores, live login and clone link as things change. GitHub repo is `Dellivery-Rescue-Desk`; DESIGN says it must be named `delivery-rescue-desk` and public.
