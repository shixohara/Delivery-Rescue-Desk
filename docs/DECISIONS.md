# Decisions

Every change Oviya confirms in chat, newest at the bottom. These override `DESIGN.md`.

| Date | Decision | Detail |
| --- | --- | --- |
| 23 Dec 2026 | Hosting and AI stay on free plans | Everything must be free of cost. |
| 23 Dec 2026 | STOP means silence | The agent never messages that customer again and does not reply, not even to confirm. |
| 23 Dec 2026 | Abuse means a polite close | The agent ends the chat politely. The customer is not opted out. |
| 23 Dec 2026 | The paid Claude fallback is optional | Oviya asked to keep Claude. The Pro plan does not cover API calls from the app, so the free model is the default and Claude stays off unless Oviya chooses to pay for it. |
| 23 Dec 2026 | Design approved; build starts at step 1 | Oviya said yes by voice on the call. |
| 23 Dec 2026 | Stack is Python on Oracle Cloud, not TypeScript on Cloudflare | Oviya agreed. Python is known to the team and the deadline is 3 days away. |
| 23 Dec 2026 | Repo root is Desktop\Dellivery Rescue Desk | Docs and CLAUDE.md moved inside the repo so they are version-controlled. |
| 23 Dec 2026 | Submission deadline is 26 Dec 2026 | Oviya confirmed by voice. Only 3 days, so nothing can wait days for an account approval. |
| 23 Dec 2026 | DESIGN.md and CLAUDE.md now say STOP is silent | They still said "confirm once", which contradicted the decision above. |
| 23 Dec 2026 | One TMS queue per API key, each under 30/min | The limit is per key, and graders use their own keys, so they must not wait behind ours. |
| 23 Dec 2026 | Slot dates use India time (Asia/Kolkata) | The server clock is UTC, so "today" and "Sunday" could be wrong late at night. |
| 23 Dec 2026 | Deadline is Sun 27 Dec, 11:59 PM IST; live link must stay up until 31 Jan | From the submission form Oviya shared. A server is required, so the Oracle (or Cloud Run) plan stays. |
| 23 Dec 2026 | Add ARCHITECTURE.md and a fuller README; commit every day | The submission form asks for both, and for commits across the 5 days. |
| 23 Dec 2026 | Build everything offline first; connect accounts later | Oviya will do the accounts when free. Code runs on Vercel or a normal server. |
| 23 Dec 2026 | Commit each part as it is finished, not all at once | Oviya asked. The form also wants commits across the days. |
| 23 Dec 2026 | Connecting must be easy for Oviya | Oviya asked: a check command and a simple guide are planned. |
| 23 Dec 2026 | Remove `pydantic-settings` | It was not on the approved list; settings are read with plain Python. |
| 23 Dec 2026 | No "Co-Authored-By: Claude" line in commits | Oviya asked. AI use is stated once, in the README AI usage log. |
