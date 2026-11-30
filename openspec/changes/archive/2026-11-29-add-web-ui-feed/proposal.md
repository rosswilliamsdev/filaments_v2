## Why

Step 12 put a signed-in shell at `/`, but its feed pane is a placeholder: notes dictated through Claude don't show up yet. The core job of the web UI is to scan recent thinking and find a past filament quickly, and that starts with the feed. Phase: **Phase 2 (web UI)**, roadmap step 13.

## What Changes

- **The feed lists real filaments** in the left pane: newest first, 20 at a time. Each card shows the title, a short plain-text excerpt of the body, the created date (home timezone) and its tags. Soft-deleted filaments never appear.
- **Infinite scroll:** when the last card scrolls into view, the next 20 load below it, with a small spinner while loading. Paging stops when there are no more.
- **Search:** the search box is enabled. Typing updates the feed after 300ms without typing, using the same keyword search Claude uses (titles, bodies and tag names, websearch syntax, best match first). Pressing Enter works too, and without JavaScript the box is an ordinary GET form.
- **Tag filter:** clicking a tag on a card adds it to the active filters, shown as removable chips above the results. Several tags mean *all* must match, as in the API. The search text is kept.
- **URL state:** search and tag filters live in the URL (`/?q=album&tag=music`). Each search or filter change pushes a history entry, so refresh, back and bookmarks restore the same feed. Paging doesn't change the URL.
- **Edge states:** with no filaments at all, the "dictate your first filament to Claude" prompt. With filters and no matches, "No filaments match" and a button to clear the search. A plain-language message for input the search can't use (e.g. a tag over 50 characters), never an error page.
- **Signed-out HTMX requests** (e.g. a session that expired while the page was open) send the browser to the login page instead of swapping it into the feed.
- **No new public paths:** the feed's partial updates are served by `/` itself (HTMX requests get just the part of the page they need), so the edge allowlist doesn't change.
- **Cards aren't clickable yet:** opening a filament in the detail pane is step 14.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `web-ui`: adds the feed (listing, paging, search, tag filtering, URL state, empty and no-results states, readable input errors) and the rule for signed-out HTMX requests. The shell requirement's "while no feed exists, the empty-feed prompt" becomes the real empty state.

## Impact

- **Code:** `backend/ui/` views (the shell view becomes the feed view: full page, or a partial for HTMX), new partials (results list, cards, filter chips, next-page sentinel), a small module for the card excerpt and the filter URLs, the login-required mixin for HTMX. Reads go through `filaments/queries.py` (`search_filaments`) in-process with the shared `FilamentListParams`; no API call, no new query logic.
- **Shared schemas:** reused as is: `FilamentListParams` validates the feed's `q`, `tag` and `offset` (with `limit` fixed at 20). No new request/response shapes.
- **Tests:** each filter alone and combined through the web UI (`q`, one tag, two tags, `q` + tag), ranking order, paging (first page, next page, last page has no sentinel), the HTMX partial vs. full page, `Vary: HX-Request`, URL state on a full-page load, empty and no-results states, invalid input, soft-deleted filaments hidden, signed-out HTMX request.
- **Edge / config / dependencies:** none.

## Open questions

- None of the planning docs' Deferred Decisions are touched. Two choices are made here and are easy to change: clicking a tag **adds** it to the filters (rather than replacing them), and infinite scroll uses HTMX's `intersect once` trigger rather than `revealed` (which only watches window scrolling, and the feed scrolls inside its own pane). See design.md.
