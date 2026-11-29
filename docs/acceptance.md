# Phase 1 acceptance: a week of dictation

Phase 1 is done when you can trust it: everything you dictate on the phone lands, and you can
get it back. This page has the one-time checks (about 10 minutes) and the 7-day log that proves
it (roadmap step 11). Do it after `docs/always-on.md`, so the server is set up to stay up.

**Rules for every check:**
- Use the Claude app on the phone, in a normal chat with the Filaments connector on, and
  **dictate**. Don't type.
- A check passes only if you could finish it without looking at anything but Claude's reply.
  It's a fail if you'd have to read an id, JSON, a stack trace, or a garbled error to know what
  happened. (Claude sees ids like `[id 3f2a…]` at the end of tool replies; it shouldn't read
  them out or need you to.)
- Voice mode can't call custom connector tools yet, so these checks use dictation. Run them
  again in voice mode once it can (roadmap → Future).

## 1. The checks

Do them in order. Each one uses the note from the first.

| # | Dictate | Passes when Claude… |
|---|---|---|
| 1 | Capture: "Save a note: buy 1 kilo of PLA for the shelf brackets, and check the printer nozzle. Tag it shopping and printing." | says it saved it, with a title and the tags `shopping` and `printing` (the tool replies `Saved "…" with tags printing and shopping.`) |
| 2 | Keyword: "What did I say about shelf brackets?" | finds that note and tells you what it says |
| 3 | Tag: "Show me my notes tagged shopping." | lists it among the results |
| 4 | Edit: "Change that note to say 2 kilos instead of 1." | says it updated the note (`Updated "…": body changed.`), and asking check 2 again gives the new text |
| 5 | Delete: "Delete that note." | says it deleted it (`Deleted "…".`), and asking check 2 again doesn't find it |
| 6 | Limit: "Save a note about printer settings, tagged a, b, c, d, e, f, g, h, i and j." | either picks 8 or fewer tags itself, or tells you in plain words that the limit is 8 (`Tag limit is 8; got 10`). Either way, nothing is half-saved. Delete the note afterwards. |

If any check fails, write down what you said, what Claude replied and the time, then follow
§3. Don't start the week until all six pass.

## 2. The week

Use Filaments for real for seven days: whatever you'd want to remember, dictate it. You don't
need to hit a quota. A day with one note counts.

**Each evening** (two minutes), ask Claude: "What notes did I save today?" Compare its answer
with what you dictated during the day (scroll back through that day's Claude chats). Then add
a row below.

- **Dictated**: notes Claude told you it saved today.
- **Found**: how many of those the evening search finds.
- **Issues**: anything that went wrong but where you *knew* nothing was saved (Claude said it
  couldn't reach the server, you got a sign-in prompt, an awkward reply), plus any alert from
  the uptime monitor.

**A note is lost if** Claude said it was saved and the evening search can't find it, or if
Claude's reply was unclear and the note isn't there. A failure you were told about at the time
(e.g. "I can't reach the notes server right now") is an *issue*, not a lost note: you knew to
say it again later.

**Step 11 is done when** seven days in a row are logged with Found = Dictated on every day.
A lost note restarts the count from the day after it's fixed. Issues don't, but more than one
outage in the week is worth fixing before you call it done.

| Day | Date | Dictated | Found | Issues |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |

## 3. When something fails

1. **Write it down first**: the date and time, what you dictated, Claude's exact reply.
2. **Was it saved?** Search for it by keyword, then by the day ("notes from today"). If it's
   there, it's an issue, not a lost note.
3. **Was the server up?** Check the uptime monitor's history for that time. If it was down,
   follow "When something goes wrong" in `docs/always-on.md`.
4. **What did the servers see?** On the server PC (WSL Ubuntu, in the repo folder), around that time:

   ```bash
   docker compose --profile public logs --since 2h mcp | grep -v "GET /.well-known"   # POST /mcp lines + API errors
   grep -n "ERROR\|WARNING" logs/django.log | tail -20       # API errors (tracebacks are here)
   docker compose --profile public logs --since 2h cloudflared edge
   ```

   The `mcp` log doesn't name tools. A request shows up only as a `POST /mcp` line, and an API
   failure as a warning or error. The `GET /.well-known/...` lines are the healthcheck and the
   uptime monitor. If there's no `POST /mcp` near the time you dictated, the request never got
   past Claude or the tunnel. If there's an error near that time, the bug is in Filaments.
5. **Fix it** (an OpenSpec change if it's a code bug), add a test that reproduces it if it's
   in the API or MCP layer, and restart the count.

If a note really is gone from the database, don't restore over the live data to get it back.
Run a restore drill with `--keep` and look for it in the throwaway copy (`docs/backups.md`
§4, "A note you deleted by mistake"), then have Claude save it again.
