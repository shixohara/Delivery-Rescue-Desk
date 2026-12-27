# Hosting: how the live app is set up

Live site: https://delivery-rescue-desk.vercel.app (must stay up to 31 Jan 2027)
No secret values in this file, only where each one lives.

| Piece | Service | What it does |
|---|---|---|
| App | Vercel, team `shinohara`, project `delivery-rescue-desk` | Runs the site. Built from GitHub `shixohara/delivery-rescue-desk`, branch `main` |
| Database | Neon, project `delivery-rescue-desk`, Singapore, Postgres 18 | Planned: `production` = live, `dev` = testing. **Right now the live site uses `dev`** (see PROGRESS.md) |
| Timer | cron-job.org, job `delivery-rescue-desk` | Calls `/api/cron/tick` every 5 minutes, because Vercel sleeps between visits |
| AI | Cloudflare Workers AI | Reads unclear customer messages |
| TMS | Sandbox at `https://d2fx6o52qv8n2b.cloudfront.net` | Failed deliveries come from here, fixes are booked here |

## Settings in Vercel (Production and Preview)
| Name | Where the value comes from |
|---|---|
| `DATABASE_URL` | Neon, Connect, `production` branch |
| `TMS_BASE_URL` | The sandbox address above |
| `TMS_API_KEY` | Local `.env` |
| `CF_ACCOUNT_ID`, `CF_API_TOKEN` | Cloudflare dashboard |
| `CONSOLE_PASSWORD` | Random. Needed to log in to the console, so keep a copy |
| `CRON_SECRET` | Random. Must be the same in Vercel and cron-job.org |
| `SESSION_SECRET`, `WEBHOOK_SECRET` | Random |
| `SECURE_COOKIES` | `true` |
| `SCHEDULER_ENABLED` | `false` (the outside timer does this job) |
| `EVAL_HOOKS_ENABLED` | `true` (the judges' test needs it) |
| `STOP_SEND_CONFIRMATION` | `true` |
| `DEMO_ACCESS` | Leave out while judging: the **Demo access** button is on. Set `false` after 31 Jan |

**After changing any setting:** Vercel, Deployments, latest one, Redeploy. Until then the old value is used.

## Timer
- URL: `https://delivery-rescue-desk.vercel.app/api/cron/tick`
- Header name `Authorization`, value `Bearer <CRON_SECRET>` (one space after Bearer)
- Result in the job's History: 200 = working. 401 = the secret does not match, or no redeploy since it changed. 500 = the app broke, look at the Vercel logs.

## Webhook (optional, not registered yet)
The timer finds everything without it. To hear about failures faster, register this address with the TMS (`POST /v1/webhooks`): `https://delivery-rescue-desk.vercel.app/api/webhooks/tms?key=<WEBHOOK_SECRET>`

## Region
`vercel.json` runs the app in Singapore (`sin1`), next to the database.

## Changing secrets
Do not change `SESSION_SECRET` once real customers have said STOP: old opt-outs would stop matching.

## Database tables
Run once per database, and again whenever a new file appears in `migrations/`:
```powershell
$env:DATABASE_URL = "PASTE_HERE"
uv run alembic upgrade head
```
**Do this before the new code goes live.** Code that expects a missing table or column breaks the console and the judges' test.

Then close that terminal. While it is open, anything run in it uses the live database.
