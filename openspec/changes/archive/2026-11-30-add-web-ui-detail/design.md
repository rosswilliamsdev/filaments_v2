# Design

## Context

See proposal.md for why. What's already there after step 13:

- `ui.views.FeedView` at `/` (name `home`) behind `HtmxLoginRequiredMixin`. A normal load or HTMX history restore gets `ui/shell.html`; an HTMX request at offset 0 gets the results partial; at offset > 0 the page partial. Responses vary on `HX-Request, HX-History-Restore-Request`, and the server pushes the canonical feed URL (`HX-Push-Url`) for results partials.
- `ui/feed.py`: `parse_params` (shared `FilamentListParams`), `feed_url(q, tags, …)` → `/?q=…&tag=…`, `excerpt`.
- Every feed request (search box, form, tag links, chips, "Clear search") targets `#feed-results` and shares the form's `hx-sync` queue. The detail pane is `partials/detail_empty.html`, hidden below `md`.
- `base.html` sets `htmx-config` with `historyCacheSize: 0`, so Back/Forward always refetch a full page. HTMX 2.0.11's default `responseHandling` does not swap 4xx responses.
- `Filament.objects` (the default manager) excludes soft-deleted rows; `filament.tags` is the M2M.
- The edge's `@webui` matcher allows `/` and the three static prefixes only.
- `markdown-it-py` 4.3.0 is already in `uv.lock` (through `rich`, used by FastMCP), so declaring it in `backend/pyproject.toml` adds no new package.

## Goals / Non-Goals

**Goals:**
- One state model: the **path** says which filament is open (`/` or `/filaments/<id>`), the **query** says what the feed shows. Every response is built from both, so full pages and HTMX swaps can't disagree.
- Opening a filament touches only the detail pane (and the two cards whose highlight changes); the feed isn't re-queried or re-rendered.
- Markdown rendering that is safe because of how it's built, not because output is cleaned afterwards.

**Non-Goals:**
- Editing, auto-save, delete (step 15). The detail pane is read-only.
- The full mobile layout, the breakpoint, focus management and the accessibility pass (step 16). Only the minimal phone overlay is in scope.
- Rendering Markdown in the feed's excerpts (they stay plain text from `excerpt`).

## Decisions

### 1. One view, two routes, partial chosen by HX-Target
`FeedView` keeps its name and serves `path("", …, name="home")` and `path("filaments/<str:pk>", …, name="filament")`. The id is parsed as a UUID in the view, so `/filaments/not-a-uuid` gets the same not-found pane as an unknown id rather than Django's bare 404 page. For an HTMX request:
- `HX-Target: detail-pane` → the detail partial (the open filament, or not found).
- otherwise → the feed partials exactly as in step 13 (offset 0 → results, offset > 0 → page).

A normal load or a history restore gets the whole shell with both panes filled. Choosing by `HX-Target` keeps one URL per state: a card click and a refresh hit the same URL and differ only in how much of the page comes back.
- *Alternative:* separate `/filaments/<id>/pane` endpoint for the partial. Rejected: a second public path, and the pushed URL would have to differ from the requested one.

### 2. Which filament is open, for feed requests
Feed links stay as step 13 built them (`/?q=…&tag=…`); they don't embed the open filament, because cards and chips rendered while one filament was open would otherwise keep pointing at it after another is opened. Instead, for a feed request the view reads the open filament from `HX-Current-URL`: if its path is `/filaments/<uuid>`, that is the open id. Then:
- the pushed URL (`HX-Push-Url`) is `/filaments/<id>` + the canonical feed query, so searching or filtering keeps the filament in the URL;
- the re-rendered cards mark that id as selected.

`HX-Current-URL` is a client header; it's only matched against `/filaments/<uuid>`, never echoed or used to read data the request couldn't name itself. Without JavaScript, feed links go to `/?…` and close the detail; that's acceptable for the no-JS fallback.

### 2a. One request queue
Every feed and pane request (search box, form, cards, tags, chips, close and back links) uses `hx-sync` on `#feed-search-form` with `queue all` (step 13 used `replace`). They run one at a time, in order, and nothing is aborted. HTMX builds a queued request when it is sent, so its `HX-Current-URL` and form values reflect the page the previous response left: a card clicked while a search is in flight can't be overwritten by that search's pushed URL or highlight, and a search typed after a card click knows the new filament is open. The cost is that a stale search runs to completion instead of being aborted; at personal scale that's one fast query.

### 2b. The pane follows the feed query
The detail pane's close, back and tag links carry the feed query. A feed results response with a filament open re-renders them out of band (`#detail-nav`, `#detail-tags`), so after a new search Close goes to `/?<new query>` and tags add to the new filters. The body isn't re-rendered, so the pane keeps its scroll position.

### 2c. Never cached
The same URL returns different bodies by `HX-Request`, `HX-History-Restore-Request`, `HX-Target` and `HX-Current-URL`, so responses vary on all four and carry Django's never-cache headers (`no-store, private`). Every page is behind a session anyway.

### 3. Card links and the selected card
The card becomes one link: the title is an `<a href="/filaments/<id>?<feed query>">` with `hx-get`, `hx-target="#detail-pane"`, `hx-push-url="true"`, stretched over the card with an `::after` overlay; tag links sit above it (`relative z-10`), so the card is one tap target and tags still work. Each card's `<li>` gets `id="card-<uuid>"`.

The open card has the design-system "selected" style and `aria-current="true"`. On a detail request the response also re-renders, out-of-band, the newly opened card (selected) and the previously open one (from `HX-Current-URL`, unselected), using the same card context builder as the feed. If either card isn't in the DOM (filtered out, not loaded yet), HTMX ignores the OOB element.
- *Alternative:* an OOB `<style>` rule keyed on the id. Rejected: it can't set `aria-current`.
- *Alternative:* a few lines of `hx-on` JavaScript to move a class. Rejected: the server already knows both ids, and this keeps the UI free of hand-written JS.

### 4. Markdown: markdown-it-py, HTML off
`ui/markdown.py::render(body) -> SafeString` uses `MarkdownIt("js-default")`: CommonMark plus tables and strikethrough, with `html=False`, so raw HTML in a body is escaped as text. `validateLink` is replaced so only `http`, `https`, `mailto` and relative URLs are accepted (a refused one stays as plain text). The link rule adds `target="_blank" rel="noopener noreferrer"` to absolute http(s) links only, so `#fragment` and relative links stay in the tab. The image rule renders each image as a link to it (label: the alt text, or the URL) instead of `<img>`, so opening a note never contacts a third-party host (no tracking pixel, no IP leak). The output is marked safe only after that.
- *Alternative:* Python-Markdown + `nh3`. Rejected: Python-Markdown passes raw HTML through by default, so safety would depend on a second library cleaning the output; markdown-it-py never produces it.
- *Alternative:* `mistune`. Viable, but markdown-it-py is already in the lockfile and follows CommonMark closely.

### 5. Not found
An unknown, malformed or soft-deleted id renders the not-found pane ("This filament doesn't exist or was deleted", link back to the feed) with status 404, inside the full shell on a normal load. For HTMX, `base.html`'s `htmx-config` gains a `responseHandling` entry `{"code": "404", "swap": true, "error": false}` ahead of the default 4xx rule, so the 404 pane is swapped in rather than dropped. Other 4xx/5xx keep the default (not swapped).

### 6. Detail pane content
`partials/detail_pane.html` (the pane's inner content, swapped `innerHTML` into `#detail-pane`): a close link (`/` + feed query, targets `#detail-pane`, pushes the URL), the title (`<h1>`, Lora `text-3xl`), the metadata row (created date `M j, Y, g:i A` in the home timezone; "Updated …" only when `updated_at` is more than a minute after `created_at`, so the save itself doesn't count; tags as feed-filter links), and the rendered body in a `.markdown` container. Prose styles are hand-written in `ui/tailwind/source.css` under `@layer components` from the design-system tokens (Lora headings, `brand-600` underlined links, mono code on `neutral-100`, `brand-200` quote border, tables and `pre` with `overflow-x-auto`).
- *Alternative:* the Tailwind typography plugin. Rejected for now: its defaults would need overriding to match the tokens anyway, and a dozen rules are easier to read.

### 7. Minimal phone overlay
`#detail-pane` is no longer hidden below `md`; instead its "nothing selected" placeholder is (`hidden md:flex`). The open filament's wrapper is `fixed inset-0 z-20 overflow-y-auto bg-surface-page` below `md` and static from `md` up, with a "Back to feed" link shown only below `md` (same URL and behaviour as the close link). The feed stays in the DOM underneath, so its scroll position and state survive. Step 16 replaces this with the planned single-column flow and settles the breakpoint.

## Risks / Trade-offs

- [Searches are queued, not aborted] → A burst of typing is already debounced to one request per pause; a stale one finishes in milliseconds.
- [`HX-Current-URL` could be absent (old HTMX, proxies)] → The open id falls back to none: the feed still works and the URL pushed is `/?…`, which closes the detail on refresh. HTMX 2 always sends it.
- [OOB card swaps re-render a card with the feed's current query] → Both cards are built from the request's own feed query, the same one the feed was last rendered with; a test covers the swap markup.
- [Images aren't shown inline] → They're links instead (decision 4); notes from dictation rarely have images, and an image proxy could come later if wanted.
- [Links to other sites open in a new tab] → Keeps the reading pane; easy to change.
- [Tags in the pane are plain labels on a phone] → The feed they would filter is under the overlay; step 16 can make them close it and filter.
- [The phone overlay is basic (no focus move, no scroll lock)] → Step 16 owns the mobile and accessibility pass.

## Migration Plan

No data or env changes. Add `/filaments/*` to `@webui` in `edge/Caddyfile`, deploy with `docker compose --profile public up -d --build`, then curl the edge: `/filaments/<uuid>` → 302 to login, `/filaments` → 404, `/api/`, `/admin/`, `/o/introspect/` → 404. Rollback: previous commit and rebuild (the Caddyfile reverts with it).
