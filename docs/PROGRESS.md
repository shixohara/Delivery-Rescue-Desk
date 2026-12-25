# Progress (25 Dec 2026)

**Deadline:** Sun 27 Dec, 11:59 PM IST. Live link must stay up to 31 Jan. Commit every day.
**Status:** live at https://delivery-rescue-desk.vercel.app (setup: `docs/HOSTING.md`). The judges' flow passes on the live link: new slot, address, prepaid and return each landed in the real TMS. The timer reads the feed and messages customers.
**Scores (real AI on, 25 Dec, late, on the joined code; rules only in brackets):** odd 31/37 (8). Holdout 91/100 (80), misses never read. Fresh 33/34 (31). Samples 300/300 (300). Rephrased 202/202 (202, tuned on). Address 39/40 (tuned on). Address check 17/20 (16; was 5 before the address fix, misses never read). No double bookings.

**Done 25 Dec:** TMS connection fixed and tested on the sandbox. STOP confirmed once, more wordings. Courier remark and attempt number stored (migration 0002: applied to Neon `dev`, NOT to `production`). Receipt. Last-chance-first queue. Reply rate in the console. Stuck bookings reach the desk. Old addresses fully erased. `docs/discovery.md` and `ARCHITECTURE.md` written.

**Desk upgrade (25 Dec, on the laptop only, not live):** login limits, idle log-out, settings page, new pine-green look with the waiting customers first, resolve, notes, saved replies, CSV. Four reviews done.

**To go live, in this order:** 1) migrations up to 0003 are done on Neon `dev`, 2) push (ask Oviya first), 3) check the live site.

**Urgent for Oviya:** make the GitHub repo public (it gives 404). Set cron-job.org to every 15 minutes, or Neon's free hours likely run out about 17 Jan.

**Review bugs fixed (25 Dec, on the laptop only):** test link sealed to its own chats, STOP during a slow booking or a crash, late "yes", 500 then 4xx, same delivery id under two keys, one bad item stopping the timer. Tests: `tests/test_reviews.py`.

**Still open:** old chats turn to "[ERASED]" about 23 Jan (set `RETENTION_DAYS=60`). A dead TMS key is retried every round.

**Handover (25 Dec, late):** migration 0003 is on Neon `dev`; commits up to e9ac575 are live and the judges' link works. Later commits are local only.
- Webhook not registered yet: Oviya runs `uv run --env-file .env python deploy/register_webhook.py` (needs `WEBHOOK_SECRET` from Vercel).
- Timer to 15 minutes before 1 Jan, or Neon stops about 17 Jan (checked).
- Both agent branches are joined into `main`: reply language, ruled-out times, screen polish. Also new: "later" asks when, "in 3 hours" counts from now, "the sun" is no longer Sunday. 374 tests pass. Nothing of this is pushed.

**26 Dec, branch `claude/message-gaps-160163` (not merged, not live):** everyday messages fixed. Wrong bookings or actions 80 to 0 on 932 checks we tuned on (`eval/everyday.py`). Rules only, holdout 80 to 78. Waiting on Oviya: OK for the new reply wording, then merge.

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
