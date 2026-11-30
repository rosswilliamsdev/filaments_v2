## Why

The feed (step 13) lists and finds filaments, but a card can't be opened yet. Reading a note is half of the web UI's core job: scan recent thinking, find a past filament, and read it in full before step 15 makes it editable. Phase: **Phase 2 (web UI)**, roadmap step 14.

## What Changes

- **Open a filament:** clicking a card shows it in the detail pane on the right. The pane has the title, the Markdown body rendered on the server, the tags, and the created and updated dates in the home timezone. The feed stays as it was: same search, same filters, same scroll position.
- **Safe Markdown:** headings, emphasis, lists, links, quotes, code, tables and strikethrough are rendered. Raw HTML in a body is shown as text, never run, and `javascript:`-style links are dropped. Notes come from dictation through Claude, so the renderer must never trust them.
- **Selected filament in the URL:** `/filaments/<id>`, followed by the feed's own query (`/filaments/<id>?q=album&tag=music`). Opening a card pushes a history entry, so refresh, back and bookmarks bring back both the filament and the feed around it. Searching or filtering while a filament is open keeps it open. A close link goes back to the feed alone (`/?q=…`).
- **Selected card:** the open filament's card is highlighted in the feed (and marked `aria-current`), and the highlight moves when another card is opened.
- **Tags in the detail pane** filter the feed like tags on cards: they add a filter chip and keep the filament open.
- **Not found:** an unknown id, or a filament that has been deleted, shows "This filament doesn't exist or was deleted" in the detail pane with status 404. The feed still works.
- **Phone:** at narrow widths the open filament covers the feed, with a "Back to feed" link. This is the least needed for the phone to work today; step 16 does the full mobile pass and settles the breakpoint.
- **One new public path:** `/filaments/<id>` is added to the edge allowlist, behind login like `/`. Everything else stays blocked.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `web-ui`: adds the detail pane (opening a filament, rendered Markdown, metadata, not-found state), the selected filament in the URL alongside the feed state, the highlighted card, and the phone overlay. The shell requirement's placeholder becomes the "nothing selected" state.
- `remote-access`: the edge allowlist gains `/filaments/<id>` for the web UI.

## Impact

- **Code:** `backend/ui/`: the feed view also serves `/filaments/<id>` (whole page, or the detail pane for an HTMX request); the feed's links, search form and paging keep whichever path is open; new detail partials; a small Markdown rendering module; prose styles in `ui/tailwind/source.css`. Reads go through the filaments models in-process (the default manager already hides deleted rows). No API call, no new query logic.
- **Shared schemas:** none. The detail pane reads a model instance; no request/response shape is added.
- **Dependency:** `markdown-it-py` (CommonMark in pure Python, with raw HTML turned off). No Node, no JS added.
- **Edge:** `edge/Caddyfile` adds `/filaments/*` to the web UI matcher; curl-test that `/api/`, `/admin/` and `/o/introspect/` still give 404 afterwards.
- **Tests:** the detail page and partial, URL state (filament + feed query), Markdown output including escaped HTML and dropped unsafe links, not found and deleted (full page and HTMX), the selected card, search and paging from a detail URL, signed-out requests to `/filaments/<id>`.
- **Config / env vars:** none.

## Open questions

- None of the planning docs' Deferred Decisions are touched. The single-column breakpoint stays the `md` placeholder until step 16.
- Choices made here that are easy to change (see design.md): `markdown-it-py` as the renderer; links in a note open in a new tab; the updated date is shown only when it differs from the created date; the phone overlay is the minimal version of the planned "tap to open detail".
