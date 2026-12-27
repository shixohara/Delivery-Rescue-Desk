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
| 23 Dec 2026 | OK to read the TMS sandbox docs at both addresses | Oviya agreed. Only `d2fx6o52qv8n2b.cloudfront.net` works; the other address does not exist. No key created yet. |
| 24 Dec 2026 | Hosting is Vercel with Neon Postgres | Oviya chose it. Replaces the Oracle plan in DESIGN.md until DESIGN.md is updated. Vercel cannot run the background timer, so an outside timer calls /api/cron/tick. |
| 24 Dec 2026 | Use Postgres 18, not 16 | Oviya left the choice to Claude. The Neon project already runs 18, and nothing in our code needs 16. |
| 24 Dec 2026 | Neon has two branches: `dev` for testing, `production` for the live app | Oviya agreed. Tests never touch live data. Neon's branch protection needs a paid plan, so it stays off to keep ₹0. |
| 24 Dec 2026 | Skip the local folder rename for now | Oviya chose it. Windows keeps the folder open. The GitHub repo and Neon project are already renamed, so nothing depends on the folder name. |
| 24 Dec 2026 | STOP sends one confirmation, then opts out | Oviya chose option A. Matches the client's samples, which expect one confirmation. Set STOP_SEND_CONFIRMATION=true. |
| 24 Dec 2026 | Stay on Vercel and Neon, do not switch to Oracle before the deadline | Oviya chose it. Faster to a live link before 27 Dec. An always-on server can be considered after the deadline. |
| 25 Dec 2026 | TMS paths and answers now follow the real sandbox | Oviya said to fix what needs no input. Tested with fresh test parcels. We send no city with an address: the TMS keeps its own. |
| 25 Dec 2026 | Build the receipt and last-chance-first queue | Claude's pick from the "how to win" report, after Oviya said "do your thing". She can still change the receipt's lines. |
| 25 Dec 2026 | On graders' keys, STOP covers one parcel; for pilot customers, all their parcels | Claude's choice. The sandbox gives every test parcel the same phone, so one STOP would silence every later test. |
| 25 Dec 2026 | App runs in Vercel's Singapore region | Claude's choice. The database is there; the default region is in the US. |
| 25 Dec 2026 | Fix the AI reader first, then plan wider AI use | Oviya chose it. The AI should also help when rules read only part of a message. Templates stay. |
| 25 Dec 2026 | AI also fills in a missing day or time when rules read half a message | Oviya approved the plan. Rules win, STOP never waits for the AI. Keep it only if the real AI score goes up. |
| 25 Dec 2026 | Plan login and security first: password tries, lock time, auto log-out, show password | Oviya chose it from the checklist. No redesign yet. |
| 25 Dec 2026 | Improve the full app with the 10x-Team skill and four review agents | Oviya approved by voice: login and security, premium look, desk tools and reports, then tests. Staff accounts, roles and dark mode wait until after the deadline. Local commits only; ask before live database, push or deploy. |
| 25 Dec 2026 | Logins and wrong tries live in the database; limits are on a Settings page | Part of the plan Oviya approved. 5 tries, 15 min lock, 30 min idle by default. A new desk password logs everyone out. |
| 25 Dec 2026 | After the desk marks a chat as resolved, the agent never books for it again | Claude's choice. Staff may have fixed the parcel by hand, so a second booking could be a double. |
| 25 Dec 2026 | Red "waiting" mark after 2 hours | Claude's choice; no pickup time was given by the client. |
| 25 Dec 2026 | Fix the test link, STOP, booking and timer bugs the reviews found | Oviya chose it. Tests first; nothing goes live yet. |
| 25 Dec 2026 | Test link ids end with a seal; same JSON shape | Before, anyone with a chat's id could act as that customer. Ids given out before the deploy stop working. |
| 25 Dec 2026 | A clear STOP skips the line and is saved together with "tell the TMS" | It was lost behind a slow booking, and a crash could leave the TMS untold. |
| 25 Dec 2026 | Same delivery id under a second TMS key gets its own idempotency key | Otherwise the second key's booking was never saved for it. |
| 25 Dec 2026 | New premium look: font, colours, important things first | Oviya asked by voice. The brief sets no colour; blue was Claude's choice. |
| 25 Dec 2026 | "Later" with no time: ask which day and time. "In 3 hours": count from now in India time | Oviya asked by voice. One spare hour is added so the courier is not early; late at night it asks about the next day. |
| 26 Dec 2026 | Take over is one click: tick box removed, wording made clearer | Oviya asked by voice. DESIGN.md already says one click, and handing back undoes it. |
| 27 Dec 2026 | A booking waits up to 70 seconds for a rate-limit answer, not 40 | The live judge test showed a return left unbooked when the TMS asked us to wait longer. |
| 27 Dec 2026 | Staff can book the agreed slot, prepaid switch or return from the console; handing back asks the customer again | Oviya asked by voice for more effort on the handover. Claude's design: same rules and ledger, with a "customer agreed" tick. |
| 27 Dec 2026 | Push the finished work and correct outdated facts in the public repo | Oviya asked by voice. |
| 25 Dec 2026 | When the bot is not sure of a yes, it asks again as a yes/no question | Oviya asked by voice. Only a clear yes books (slot, address, prepaid, return); the AI's guess never counts as one. After 2 repeats a person takes over. "hmm" is asked again; "k" and "acha" still count as a yes (open question). |
| 26 Dec 2026 | Fix every everyday message the bot got wrong, and score the old and new version on the same list | Oviya asked by voice ("do all of the fixes"). List with right answers: `eval/everyday.txt`, run `eval/everyday.py`. |
| 26 Dec 2026 | "Don't call, message me" is not a STOP. "Don't bother me" closes politely | The first only says how to reach them. The second is graded as abuse in the pilot samples. |
| 26 Dec 2026 | "Come tomorrow, else cancel" offers tomorrow; "already paid" goes to a person; "asap" means today; "tomorrow at 9" is the morning | Always read back first, so the customer can still say no. |
| 26 Dec 2026 | "Who is this?", "which order?", "how much?", "is this a scam?": a short answer with brand, item and amount only, then the same question | New wording, waiting for Oviya's OK before it goes live. No links, no promises. No amount known: a person answers. |
| 26 Dec 2026 | "Call me before coming", "give it to the guard or neighbour": book after a yes, tell them our team will see it, no promise | The desk sees it in its queue until someone takes the chat and hands it back. No database change. |
| 26 Dec 2026 | A yes may come with words that fit the question ("yes, 400013 is right", "haan online pay kar dunga", "haan main ghar pe rahunga"). Still by rule only, never the AI | Real yeses were being asked again. List with right answers: `eval/yeses.txt`. "Yes, correct the pincode" and "yes, send it" (to a return) still ask again. |
| 26 Dec 2026 | "Don't bother me" alone and "no more updates" are a STOP; with an insult it closes politely | STOP in any wording (CLAUDE.md). The pilot's abuse rows all have an insult. Replaces the line above about "Don't bother me". |
| 26 Dec 2026 | "Right now" means today only when they ask for delivery. "No cash right now" offers online payment or another day | "I'm busy right now" was read as today. |
| 26 Dec 2026 | "Don't want it, evening" refuses the time, not the parcel; "out till Friday, come Saturday" is Saturday; "the day after Christmas" is the 26th | These booked the wrong day or a return. |
| 26 Dec 2026 | Until the TMS confirms, no reply says it is booked, and a change asked for meanwhile keeps the chat in the desk queue | The change was lost when the booking finished. |
| 26 Dec 2026 | After "shall we return it?", "I changed my mind", "I want it", "I'll keep it" drop the return and ask for a day. Both in one message: ask again | "Changed my mind" counted as refusing, so "I changed my mind, I want it" booked the return. |
| 26 Dec 2026 | "Don't send me anything again" is a STOP; "don't send it again" is about the parcel | STOP in any wording (CLAUDE.md). |
| 26 Dec 2026 | "Not before 4" means after 4. "No cash" with more to say goes to the AI, which may suggest a day or online payment | The rule stopped too early and lost the day. Still read back, still needs a yes. |
| 26 Dec 2026 | Holdout, fresh and address_check misses stay unread, addresses included | Oviya, by voice: keeps the score honest. Fix from the sets we can read (odd, address, everyday). |
| 27 Dec 2026 | A return books only on a clear yes; any "don't / keep / bring again / why" blocks it | Testers booked returns the customer refused |
| 27 Dec 2026 | STOP in any wording means all messages (every channel, person and time); a limited STOP reads the rest of the message | A STOP is permanent |
| 27 Dec 2026 | Two different days or two times with no way to tell which: rules never pick one; the AI reads the whole masked message; unsure or AI down → we ask | Never book from a guess |
| 27 Dec 2026 | "Yes, but …" in any language, including Roman "aana", is never a clear yes | The yes is not a yes |
| 27 Dec 2026 | A street or area piece the address parser misses is masked before the AI or log | Privacy: unrecognised address text must not leave unmasked |
| 27 Dec 2026 | The AI recognises "a new place" wording ("deliver to my office instead", "I don't live there anymore"); the rules keep only plain "I moved / shifted" and read the address itself. AI down → we ask | Oviya chose it by voice. Real AI check: 4/4 on the four phrases. Rules-only everyday score: 924 of 932 right; the 8 misses are those four phrases with no AI. |
| 27 Dec 2026 | Merge the everyday-wording branch, with its new customer messages, and put it live | Oviya chose it. Better or equal on every set. |
| 27 Dec 2026 | Keep chats 60 days, not 30 | Oviya said to do it. The live link must stay readable to 31 Jan. |
| 27 Dec 2026 | The first holdout's misses were read and fixed, which ends the 26 Dec "stay unread" rule for that set. A new blind set (`holdout2`) replaces it: never open its messages or misses | Oviya asked for 95+ and then for a new set by a separate agent. Old set 90 to 100 with AI; blind set 80 on its first run. |
| 27 Dec 2026 | A confusing chat gets one clarifying question, then goes to the control team; nothing is booked. Before: two questions | Oviya: prevent wrong decisions in any confusing chat |
| 27 Dec 2026 | When the customer names two days or times, the AI may only choose one of those; anything else and we ask | It counted "day after tomorrow" as 3 days ahead and the wrong day was booked in a test |
| 27 Dec 2026 | Voice call for customers who don't reply: the chat page rings once after the reminder | Oviya asked by voice. Claude's choice: in the browser, because real phone calls cost money and need full phone numbers. |
| 27 Dec 2026 | Chat windows, a history of chats people handled, richer green and gold, key facts stand out | Oviya asked for it. Claude's design: four windows at most; "resolved" means booked or closed. |
| 27 Dec 2026 | A fix booked by staff takes the chat out of the desk queue once the TMS confirms it | It stayed under "Needs a human" for ever. Found while testing the history page. |
| 27 Dec 2026 | The new holdout's misses were read and fixed too, so "never open it" no longer applies. 80 of 100, its blind first run, stays the honest number | Oviya asked for it. Fixed real bugs: the AI replaced a day we already knew, and a corrected pincode was ignored. |
| 27 Dec 2026 | Only one person can handle a chat at a time; others see "Being resolved by ..." | Oviya: several people will work the desk. Claude's addition: if that person logs out or goes idle, a colleague can take it, so no chat gets stuck. |
| 27 Dec 2026 | The voice call uses a female voice | Oviya asked by voice. Browsers don't label voices, so we choose by name; a phone without one uses its own voice. |
| 27 Dec 2026 | "Repeat that" gets the same question again, up to 3 times, then a person | Oviya asked the call to repeat and it handed the chat to the desk. The limit of 3 is Claude's choice. |
| 27 Dec 2026 | Console gets "Call customer" (rings the open chat page) and "Open customer page". The page link shows only while EVAL_HOOKS_ENABLED=true | Judges had no way to reach the chat page or the voice call. The link was removed on 25 Dec because staff could type as the customer, so it stays off on a real site. |
| 27 Dec 2026 | Register the TMS webhook on the live site | Oviya asked for it. Polling stays the source of truth. |
| 27 Dec 2026 | Login lock switched off for now: unlimited password tries | Oviya was locked out and could not wait 15 minutes. They were told anyone could then keep guessing. Turn it back on soon. |
| 27 Dec 2026 | A link can fill in the login form: `/login#password=...`, so judges only click Log in | Oviya asked by voice; it is a demo with test data. The part after # is not sent to the server or logged. The real link goes in the submission form, never in the repo. |
| 27 Dec 2026 | A "Demo access" button on the login page opens the console without a password | Oviya wants judges to get in from the plain link. Test data only; they were told anyone can use it. Off with `DEMO_ACCESS=false`. |
