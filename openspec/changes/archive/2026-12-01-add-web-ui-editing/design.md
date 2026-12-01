# Design

## Context

See proposal.md for why. What's already there after step 14:

- `ui.views.FeedView` serves `/` and `/filaments/<id>`. The path is the open filament and the query is the feed state; the part of the page returned depends on `HX-Target`. Every feed and pane request uses `hx-sync="#feed-search-form:queue all"`. HTMX builds a queued request again when it is sent, which also fires `htmx:confirm` again.
- `partials/detail_content.html` renders the open filament (an `<article>`), the not-found message or the placeholder; `detail_nav.html` and `detail_tags.html` can be refreshed out of band; cards are `<li id="card-<uuid>">`.
- `base.html` puts the CSRF token in `hx-headers` on `<body>`, and its `htmx-config.responseHandling` swaps 2xx and 404 and leaves other 4xx/5xx unswapped.
- `filaments/services.update_filament(filament, changes)` applies `FilamentUpdate.changes()` in one transaction and always saves, so `updated_at` (`auto_now`) moves.
- `HtmxLoginRequiredMixin` answers a signed-out HTMX request with 204 + `HX-Redirect` to the login page.
- The edge allows `/`, `/filaments/*` and `/static/{css,fonts,vendor}/*`.

## Goals / Non-Goals

**Goals:**
- No edit is lost without the user being told: refused or failed saves keep the text on screen, say why, and either retry or wait for the user.
- Claude's changes are never silently overwritten by an older copy in the browser.
- Reuse the shared validation (`FilamentUpdate`, tag rules) and the service layer; no new rules in the UI.

**Non-Goals:**
- Creating filaments in the web UI (settled: Claude only).
- A trash view or undo (settled: confirm, no trash view).
- Live Markdown preview while typing, a rich-text editor, keyboard shortcuts.
- The phone layout and accessibility pass (step 16); the editor reuses step 14's phone overlay.

## Decisions

### 1. Read mode and edit mode
The pane opens in read mode, as in step 14. "Edit" (`hx-get /filaments/<id>/edit?<feed query>`, target `#detail-pane`, no URL push) swaps in the editor: a title `<input>` styled like the heading, a tags `<input>` and a body `<textarea>` with the raw Markdown. "Done" (`hx-get /filaments/<id>?<feed query>`, target `#detail-pane`) brings back the rendered view from the database, so it shows what was saved. Edit mode isn't in the URL: a refresh returns to read mode, which is correct because every keystroke is either saved or the leave guard asked first.
- *Alternative:* always-editable fields. Rejected: the pane is mostly for reading, and raw Markdown is harder to read than the rendered body.
- *Alternative:* edit mode in the URL (`?edit=1`). Rejected: the query is the feed's state (step 14, decision 1), and a bookmarked edit mode has no use.

A non-HTMX `GET /filaments/<id>/edit` redirects to `/filaments/<id>`: editing needs JavaScript (auto-save is a script feature anyway).

### 2. One field per save
Each field has its own `hx-post="/filaments/<id>/edit?<feed query>"`, `hx-trigger="input changed delay:1s, change, filaments:retry"`, `hx-include="#edit-version"`, `hx-swap="none"` and the shared `hx-sync` queue. A request carries one field (`title`, `body` or `tags`) and `version`. The view validates it by building `FilamentUpdate(**{field: value})`, so a bad tag list can't block a title fix, and error messages belong to one field. `change` fires when the field loses focus, so clicking a card or "Done" right after typing sends the save first, and the shared queue runs it before the navigation.

`tags` is split on commas and newlines, and the shared rules do the rest (`"Album Art, album art"` → `album-art`). An empty field clears the tags.

### 3. Versions and conflicts
`version` is the filament's `updated_at` (ISO 8601 with microseconds), rendered in a hidden `#edit-version` input. `services.save_web_edit(id, changes, *, expected_updated_at)` locks the row (`select_for_update()`) inside its transaction. If every sent value equals the stored one, it writes nothing and returns `written=False`, whatever the version, so a `change` after an `input` save or a repeated save is harmless. Otherwise, if `updated_at` differs, it raises `FilamentConflict` and the view answers 409. Otherwise it applies `update_filament`.

Only a save that wrote refreshes `#edit-version` out of band. A no-op never hands out the row's current version, because the editor may not have seen that version: if Claude changed the body and the editor's title happens to match, adopting the new version would let the editor's next body save overwrite Claude's text (code review). Queued saves are built at send time, so the next one carries the newest version. A retried save whose first attempt had landed but whose response was lost keeps the old version, so its next save gets a 409: a false alarm, but it's rare and it's safe.

The API and MCP tools don't send a version, so their behaviour is unchanged. `update_filament` now writes only the columns it changes (`update_fields`), so an API update working from a row it read before a web save commits can't put the web edit back (code review).
- *Alternative:* last write wins. Rejected by the user: a body edit from the browser would erase a dictated addition.

### 4. Responses, all out of band
The save request swaps nothing (`hx-swap="none"`); its response carries out-of-band elements only:
- **200:** `#save-status` "Saved", the field's error slot cleared, `#edit-version`, the card (`#card-<id>`, selected, built with the request's feed query so its links match the feed), and for tags the normalized list under the field.
- **422:** `#save-status` "Not saved: fix the highlighted field", and the field's error slot with the shared rule's message (`Tag limit is 8; got 9`, `Body can't be empty`). Title errors are reworded: `Title can't be empty`, `Title is too long (200 characters max)`. The field gets `aria-invalid` through the error slot's sibling class; the input itself is never replaced, so the cursor and newer keystrokes are untouched.
- **409:** `#save-status` "Changed elsewhere. Copy your text, then reload." with a Reload link (a plain `hx-get` of the read view, guarded like any navigation).
- **404** (deleted elsewhere): `#save-status` "This filament was deleted elsewhere. Your text is still here to copy."

`base.html`'s `responseHandling` gains `409` and `422` entries (`swap: true, error: false`), next to 404, so HTMX processes their out-of-band content. 401 and 5xx stay unswapped and are handled by the script.

### 5. The script: retries, status and the leave guard
`ui/static/js/editor.js` (about 100 lines, loaded with `defer` after HTMX, no framework) listens to HTMX events on fields marked `data-autosave`:
- `htmx:beforeRequest`: remember the value being sent; show "Saving…".
- `htmx:afterRequest`: on success, that value becomes the field's saved value and its failure count resets. 400, 404, 409 and 422 are final: the server's message stays and there's no retry. On a network error, a 5xx, a 401 or a 403, the count goes up. Below 5 failures it shows "Not saved, retrying", or "Signed out. Sign in in another tab; retrying" for 401/403. It then triggers `filaments:retry` on the field after 2, 4, 8 and 16 seconds. At 5 failures it shows "Not saved" and a Retry button, which resets the count and retries every failed field.
- `htmx:configRequest`: every request takes the CSRF token from the `csrftoken` cookie. Signing in again (in another tab, after the session ended) rotates the token, so the copy in `<body hx-headers>` would make every retry fail with 403 (code review).
- A field is **unsaved** while its value differs from its last saved value.
- `htmx:confirm` for any request that targets `#detail-pane` (a card, Close, Back, Done, Reload, Delete) or `#feed-results`: unsaved fields that haven't failed are flushed first (a `change` is triggered, so their saves join the queue ahead of the navigation). If a field has failed, it asks "Your last edits aren't saved. Leave anyway?" and cancels the request on No. Because HTMX fires `htmx:confirm` again when a queued request is sent, a save that fails while a navigation waits behind it is caught too.
- `beforeunload`: if any field is unsaved, the browser asks before leaving or reloading.
- History navigation (Back/Forward) can't be cancelled. On `popstate` the script sends the unsaved fields that aren't already in flight with `fetch(..., {keepalive: true})` (the same request the field would send). It sends them one after another, each with the version the previous response returned, so they don't conflict with each other (code review). This is a best effort: see Risks.

Searches don't replace the editor, so they aren't guarded.
- *Alternative:* `hx-on` attributes only. Rejected: the retry counter and guard need shared state across fields; one file is easier to read and test by hand than scattered inline handlers.

### 6. Signed out
`HtmxLoginRequiredMixin` keeps the 204 + `HX-Redirect` for HTMX `GET`s, but answers an HTMX request with any other method with 401 and no body. An `HX-Redirect` during a save would replace the page, and the unsaved text with it. The script shows "Signed out" and retries, so once you sign in again in another tab the next retry saves.

### 7. Delete
The read view and the editor both have a "Delete" button that opens a native `popover`: "Delete this filament?" with "Yes, delete" and "Cancel". There's no script for this, and Esc or a click outside closes it. "Yes, delete" sends `hx-post /filaments/<id>/delete?<feed query>`, targeting `#detail-pane` on the shared queue. The view soft-deletes through `services.soft_delete_filament` and returns:
- the placeholder (the pane closes; on a phone the overlay goes away);
- `<li id="card-<id>" hx-swap-oob="delete">`;
- `#feed-count` with the new total for the feed's query. If no filament is left, the whole `#feed-results` comes back instead, showing the empty or no-results state;
- `#feed-notice`, a polite status line above the feed: "Deleted “<title>”.";
- the infinite-scroll sentinel (`#feed-more`) moved back by one, when the deleted card was among the loaded ones. The delete sends the sentinel's `next_offset` (`hx-include`), and the view checks whether the filament was within that many. Otherwise the next page would skip a filament (code review). A sentinel exists only when more remained than were loaded, so one still remains after a delete;
- `HX-Replace-Url: /?<feed query>`, so Back doesn't return to a dead filament URL.

A filament that's already gone gives the not-found pane with 404. A non-HTMX POST redirects (303) to `/?<feed query>`.

### 8. No duplicate history entries
`FeedView._detail_response` sets `HX-Replace-Url` instead of `HX-Push-Url` when the canonical URL equals the page's current URL (`HX-Current-URL`). That covers "Done", "Reload" and clicking the open card again; before this change they added a duplicate history entry.

### 9. Edge
`/static/js/*` joins `@webui`. The new paths `/filaments/<id>/edit` and `/delete` are already covered by `/filaments/*`. The comment in the Caddyfile is updated to list them.

## Risks / Trade-offs

- **Back/Forward with an unsaved field** → it can't be cancelled; the keepalive `fetch` usually lands, but the restored page may be fetched before it commits and show the older text. It's rare, because a field saves 1s after typing stops; the fix is to reopen the filament. It's checked by hand.
- **The script isn't covered by pytest** (no JS tooling, by the hard rules) → the server side of every path is tested; the retry and guard behaviour are in the manual checks added to the roadmap.
- **Body textarea height** → `field-sizing: content` grows it where supported (Chromium); elsewhere it's a fixed `min-h` with its own scroll.
- **An edited card stays in a filtered feed it no longer matches** (say, its tag was removed while the feed shows that tag) until the next search. That's deliberate: the card is the open filament, and pulling it out from under the editor would be more confusing than a stale match. The count is likewise refreshed by the next search.
- **Saves wait behind searches in the shared queue** → milliseconds at personal scale; it buys strict ordering between saves and navigation.
- **No undo for delete** → the confirmation step; soft-deleted rows stay recoverable from the admin for 30 days.

## Migration Plan

No data or env changes. Deploy with `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge` (the Caddyfile changed). Curl the edge: `/static/js/editor.js` → 200, `/filaments/<uuid>/edit` → 302 to login, `/api/`, `/admin/`, `/o/introspect/` → 404. Rollback: previous commit, rebuild, restart edge.
