# Progress (24 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** live at https://delivery-rescue-desk.vercel.app (setup: `docs/HOSTING.md`). Pages open and the database has its tables. **It cannot rescue a parcel yet:** the TMS paths are still wrong.
**Scores (rules only, no AI):** samples 300/300. Rephrased 202/202 (tuned on, so not an honest score). Holdout 79/100, misses never read (was 70).

**Done 24 Dec:** GitHub repo renamed and public. Neon set up. Vercel deployed. STOP decided (one confirmation).

**Next, in order (one commit each):**
1. Timer: first run failed at 1:50 AM. Get a 200 in cron-job.org.
2. Fix `app/tms/contract.py` and `tests/fake_tms.py` together to match the real TMS docs. Known wrong: NDR feed path, prepaid path and body, address needs `city`, RTO needs `reason`. Then test every action on the sandbox.
3. Weak on holdout: STOP 5/8 (safety), person 1/4, Tamil 16/25, future-date chats 13/20, COD 11/16. Write NEW wordings ourselves; do not read holdout misses.
4. More tests for `app/service.py`, `app/worker/jobs.py` (reminders, takeover, desk, restart, AI down).
5. Check the real screens in a browser; Playwright test.
6. GitHub Actions, ARCHITECTURE.md, `docs/discovery.md`, DESIGN.md hosting section. Code review.

**Not tested live:** TMS bookings, Cloudflare AI, console login, the judges' test hooks.

**Waiting on Oviya:**
1. Is the per-parcel "receipt" the headline idea?
2. 16 old commits carry a `Co-Authored-By` line, but the decision log says none should. Rewrite history or leave it?
3. README: update status and live link once a rescue works end to end.
