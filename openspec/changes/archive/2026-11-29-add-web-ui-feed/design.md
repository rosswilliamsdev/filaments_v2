# Design

## Context

See proposal.md for why. What's already there:

- `filaments/queries.py::search_filaments(FilamentListParams) -> (page, total)` does everything the feed needs: websearch `q` over the stored title/body vector plus tag names, `tags` as AND, rank order with `q` and newest-first without it, `limit`/`offset`, soft-deleted rows excluded by the default manager, tags prefetched. The API's list route is a thin wrapper around it.
- `schemas.FilamentListParams` (shared package) validates `q` (blank → none), `tags` (normalized like write tags; empty or >50 characters rejected), dates, `limit` 1–100, `offset` ≥ 0.
- Step 12's shell: `ui.views.ShellView` at `/` renders `ui/shell.html` with `ui/partials/feed_pane.html` (disabled search box, static empty prompt) and `detail_empty.html`. HTMX 2.0.11 is loaded, with the CSRF token in `hx-headers`.
- The edge allows `/` but no other web UI path.

## Goals / Non-Goals

**Goals:**
- The feed works through `/` alone: full page on a normal load, just the changed part on an HTMX request. No new public path and no edge change.
- One code path for "turn query-string into results", used by the full page and every partial, so the server-rendered page and HTMX updates can't drift apart.
- Works without JavaScript for search (GET form) and URL state (plain links); HTMX only makes it smoother.

**Non-Goals:**
- Opening a filament (step 14), editing (step 15), the mobile pass (step 16).
- Date filters in the UI (the query supports them; no UI asked for in the frontend plan).
- New query logic or indexes. Search behaves exactly as Claude's does.

## Decisions

### 1. `/` serves the full page and the feed partials
`FeedView` replaces `ShellView` (same URL and name `home`). It parses the query string, calls `search_filaments`, and renders:
- **Full page** (`ui/shell.html`): a normal request, or an HTMX history-restore request (`HX-History-Restore-Request`).
- **Results partial** (`ui/partials/feed_results.html`: filter chips, count, cards, sentinel, or an empty/no-results/error state): an HTMX request with `offset` 0, i.e. a new search or filter change. Target `#feed-results`, `innerHTML`.
- **Page partial** (`ui/partials/feed_page.html`: just the next cards and the next sentinel): an HTMX request with `offset` > 0. It replaces the sentinel (`outerHTML`).

Every response sets `Vary: HX-Request, HX-History-Restore-Request`, so a browser cache or bfcache never serves a partial as the page. Both are needed: HTMX 2.0.11 sends `HX-Request` on history restores too (`historyRestoreAsHxRequest`). The HTMX history cache is off (`historyCacheSize: 0` in `base.html`), so Back/Forward always refetch the full page: the search box can't disagree with a restored snapshot, and note text is never copied into sessionStorage.
- *Alternative:* a separate `/feed/` endpoint. Rejected: it needs an edge allowlist entry, and the pushed URL would have to be rewritten to `/`.

### 2. Parsing and the shared schema
`ui/feed.py` builds `FilamentListParams(q=..., tags=request.GET.getlist("tag"), offset=..., limit=20)`. `limit` is fixed (not read from the URL); `date_from`/`date_to` aren't exposed. A non-integer `offset` is treated as a validation error like any other. On `ValidationError` the feed renders a message state: the first error's `msg` from Pydantic (e.g. "Tag is too long …"), status 200. The tags that normalize cleanly on their own stay as chips and hidden inputs, so one bad tag or offset doesn't drop the other filters. The normalized tags (not the raw ones) are what the chips and URLs show, so `?tag=Shopping List` displays and links as `shopping-list`.

### 3. URLs: built on the server
`ui/feed.py` has one helper, `feed_url(q, tags, *, add_tag=None, remove_tag=None, offset=None)`, that returns `/?q=…&tag=…&tag=…` with stable ordering (tags sorted, duplicates dropped, empty `q` omitted). Tag links, chip-remove links, "Clear search" and the next-page URL all use it. Each link is a real `href` (works without JS) plus `hx-get` to the same URL, `hx-target="#feed-results"` and `hx-push-url="true"`.

### 4. Search box
A `<form id="feed-search-form" method="get" action="/">` with the search input and one hidden `tag` input per active tag. The form's own `hx-get` (`hx-sync="this:replace"`) handles Enter. The input carries its own `hx-get="/"`, `hx-trigger="input changed delay:300ms, search"`, `hx-include="closest form"` and `hx-sync="closest form:replace"`. The triggers sit on the input, not `from:#feed-search` on the form, because the input is sometimes replaced out-of-band and a `from:` listener would stay on the old element. Tag links, chips and "Clear search" use `hx-sync="#feed-search-form:replace"`, so every feed request shares one queue and a newer one aborts an older one in flight.

After a results swap the form must match the results:
- The hidden `tag` inputs are re-rendered out-of-band (`#feed-tag-inputs`) on every results partial.
- The search input is re-rendered out-of-band only when the request didn't come from the box or the form (`HX-Trigger` is neither `feed-search` nor `feed-search-form`), i.e. a tag, chip or "Clear search" click. While typing it is left alone, so a response can't overwrite newer keystrokes.

The server sets `HX-Push-Url` on results partials to `feed_url(q, tags)`, so the pushed URL is canonical (`/`, not `/?q=`; tags sorted) whichever element sent the request. On a validation error it doesn't, and the URL as sent is pushed. Typing pushes one history entry per settled search, not per keystroke.

### 5. Infinite scroll with `intersect once`
The roadmap names `hx-trigger="revealed"`, but HTMX's `revealed` only listens to window scrolling, and the feed scrolls inside its own pane (`overflow-y: auto`). The sentinel after the 20th card is a small element with `hx-get` (next page URL), `hx-trigger="intersect once"`, `hx-swap="outerHTML"`, a spinner and visually hidden "Loading more filaments" text in a `role="status"` element. It's rendered only when `offset + 20 < total`, so the last page has none. On narrow screens the whole page scrolls; `intersect` works there too.
- *Alternative:* `revealed` plus making the window the scroller. Rejected: it would undo the independently scrolling panes from step 12.

### 6. Card excerpt
`ui/feed.py::excerpt(body, length=160)`: a few regexes strip Markdown that reads badly as plain text (headings `#`, paired emphasis `*`/`**`/`~~` and `_` at word edges, inline code backticks, link syntax keeping the link text, images, list and quote markers, horizontal rules, code fences), collapse whitespace, and cut at a word boundary with "…". A lone `*` (as in "2*3") and snake_case survive. Tables and inline HTML are left as they are. CSS clamps it to two lines. No Markdown library is added here; step 14 adds rendering for the detail pane and can replace this with "render, then strip tags" if that's simpler.

### 7. Count and announcements
The results partial starts with "N filaments" / "N matches" in a `role="status"` element, so screen readers hear the outcome of a search. Cards are an `<ol>` with `aria-label`; each card is an `<article>` with its title as a heading. A page past the end of an existing feed (an old link) says "No more filaments" with a link back to the newest; the dictate prompt is only for an empty store.

### 8. Signed-out HTMX requests
A `HtmxLoginRequiredMixin` (in `ui/views.py`) wraps Django's `LoginRequiredMixin`: for a request with `HX-Request`, `handle_no_permission` returns 204 with `HX-Redirect: /accounts/login/?next=<current feed URL>`, using `HX-Current-URL`'s path and query when present. Otherwise the usual 302. Later steps' views use the same mixin.

### 9. Dates
The created date is shown in the home timezone (`FILAMENTS_TIMEZONE`, Django's `TIME_ZONE`) as e.g. "Nov 29, 2026" in `font-mono text-xs`, inside a `<time datetime="…">`.

## Risks / Trade-offs

- [Offset paging shifts when new filaments arrive while scrolling] → A note Claude saves mid-scroll pushes one card into the next page, so one card can repeat. Acceptable for one user; a keyset cursor would fix it if it ever matters.
- [`q` search doesn't use the GIN index (tag names are appended at query time)] → Already true for Claude; fine at personal scale. Every keystroke search is debounced 300ms and `hx-sync` drops stale requests.
- [Each page runs a `count()`] → One extra query per page; negligible at this size, and it drives both the count line and the sentinel.
- [A click within 300ms of the last keystroke] → The debounced search can't be cancelled, so it fires after the click and, being newer, replaces it; it carries the filters from before the click. Deterministic (last request wins) and rare; the user clicks again.
- [Out-of-band hidden inputs could drift from the chips] → Both are rendered from the same normalized tag list in one response; a test checks a tag-filtered results partial carries both.
- [Back/Forward cost a request each] → The history cache is off (decision 1); one page request at personal scale is cheap, and it keeps the box, chips and results consistent.

## Migration Plan

No data or config changes. Deploy with `docker compose --profile public up -d --build` (the image rebuilds the CSS for the new classes). Rollback: previous commit and rebuild.
