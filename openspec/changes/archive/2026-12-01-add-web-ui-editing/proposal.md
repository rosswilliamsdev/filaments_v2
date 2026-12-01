## Why

The detail pane (step 14) shows a filament but can't change it. Dictation produces typos, wrong tags and half-finished thoughts, and correcting or refining them is part of the web UI's core job ("correct or refine it"). Phase: **Phase 2 (web UI)**, roadmap step 15.

## What Changes

- **Edit in place:** an "Edit" button in the detail pane turns the title, the tags and the Markdown body into fields in the same pane. "Done" returns to the rendered view. There is no Save button: each field saves about 1 second after typing stops, and when it loses focus.
- **Saving indicator:** "Saving…" while a save is in flight, "Saved" after it. The feed card follows the new title, excerpt and tags.
- **Tags as one text field:** `printing, shelf brackets`, normalized by the same shared rules as Claude's writes. The normalized tags are shown under the field. Errors such as "Tag limit is 8; got 9" show beside the field.
- **Validation errors stay on screen:** an empty title or body, or bad tags, isn't saved. The message shows next to the field and the text stays as typed.
- **Failed saves:** if a save can't reach the server (or the server fails), the text stays on screen and the indicator says "Not saved, retrying". It tries 5 times in all, with growing gaps (2, 4, 8, 16 seconds); after that it says "Not saved" with a Retry button. Leaving the page or the filament while edits aren't saved asks first.
- **Edited elsewhere:** each save carries the version it edited. If Claude changed the filament in the meantime, the save is refused ("Changed elsewhere. Copy your text, then reload."), and nothing is overwritten. If it was deleted elsewhere, the editor says so and keeps the text.
- **Signed out mid-edit:** a save gets "Signed out" instead of a redirect, so the text isn't replaced by the login page.
- **Delete:** a "Delete" button asks "Delete this filament?" with Yes / Cancel. Yes soft-deletes it (purged after 30 days, as for Claude's deletes), closes the pane, removes the card and updates the count. There's no trash view.
- **No web create:** capture stays with Claude.
- **One small script:** `ui/static/js/editor.js` (no framework) handles the retry timing, the indicator's client-side states and the leave-without-saving guard; everything else stays HTMX and server-rendered. `/static/js/` is added to the edge allowlist.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `web-ui`: adds editing (fields, auto-save, indicator, validation, failed saves and retries, conflicts, signed-out saves), delete with confirmation, and the leave-without-saving guard. The shell's static assets now include one script.
- `remote-access`: the edge allowlist gains `/static/js/` (the web UI's own script). `/filaments/<id>/edit` and `/filaments/<id>/delete` are already covered by `/filaments/*`.

## Impact

- **Code:** `backend/ui/`: an edit view (`GET` the editor, `POST` one field) and a delete view under `/filaments/<id>/`; editor and confirm partials; `editor.js`. `filaments/services.update_filament` gains an optional expected version (row-locked check) so a stale save is refused, and skips the write when nothing changed.
- **Shared schemas:** none added. Each field is validated by building the shared `FilamentUpdate`.
- **Login mixin:** a signed-out HTMX `POST` gets 401 instead of a redirect to the login page.
- **Edge:** `edge/Caddyfile` adds `/static/js/*`; restart `edge` after deploying and curl-test the blocked paths.
- **Tests:** saving each field, unchanged values, validation (blank title/body, too many tags), conflicts, deleted elsewhere, signed out, delete (HTMX and plain POST), the card and count updates, CSRF, the service's version check. A failed save never silently loses edits: the server never changes or drops a field it refused, and the script's guard and retries are checked by hand (listed in the roadmap).
- **Config / env vars:** none.

## Decisions settled for this step (asked 2026-11-30)

The frontend plan's Deferred Decisions for step 15 were raised and settled by the user:
- Tags are editable, as one text field.
- The web UI doesn't create filaments; capture stays Claude-only.
- Delete asks for confirmation; no trash view (recovery within 30 days is a manual admin task).
- A failed save is retried up to 5 times, then shows "Not saved" with a Retry button.
- An edit made elsewhere (by Claude) is detected and never overwritten.
