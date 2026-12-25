# ADR-001: Keep staff logins and wrong tries in the database

**Status:** Accepted · **Date:** 2026-12-25 · **Feature:** desk-upgrade

## Context
The console uses one shared password. Wrong tries were counted in memory, which Vercel resets. The login was a signed cookie, so log-out, a password change and an idle limit could not end a copied login.

## Decision
- `staff_sessions` holds one row per login. The cookie is a random token; the table keeps only a keyed hash of it. The key mixes in `CONSOLE_PASSWORD`, so changing the password ends every login. `SESSION_SECRET` stays the same, because opt-out matching needs it.
- `login_guards` counts tries per scrambled client address. A try is counted **before** the password is compared, so parallel guesses cannot slip past.
- `login_settings` holds the limits (fixed safe ranges); `setting_changes` records who changed them.
- The 3-second live refresh obeys the idle limit but never extends it.

## Alternatives
| Option | Why not |
|---|---|
| Keep signed cookies and add a last-active time | Log-out still can't end a copied cookie, and every refresh changes the CSRF token, breaking open pages |
| Limits as Vercel settings | Needs a redeploy for each change, and Oviya wants to change them herself |
| Separate staff accounts | Better, but too big before the 27 Dec deadline |

## Consequences
- Good: log-out is final, limits apply at once, a restart changes nothing.
- Bad: one small extra database read per console request. Names are still only what people type.
- Risk: the new code needs migration 0003 first. Run it on the live database **before** deploying.
