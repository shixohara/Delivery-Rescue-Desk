# Desk upgrade: design (25 Dec 2026)
Approved by Oviya. Project-wide decisions stay in `docs/DECISIONS.md`; progress stays in `docs/PROGRESS.md`.

1. **Login:** see ADR-001.
2. **Look:** same blue and tape yellow, new spacing, depth and type. Templates and CSS only, no new library.
3. **Desk tools:** notes (masked timeline events), mark as resolved, saved replies, waiting time, date filter, masked CSV.
   - Resolving never writes to the TMS, never counts as rescued, and is refused while a booking is unfinished.
   - After the desk closes a chat, the agent may not book for it again; new messages go back to the desk.
4. **Not touched:** the judges' test hooks, the booking code, `app/agent`.
