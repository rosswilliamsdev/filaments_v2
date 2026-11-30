# Tasks

## 1. Feed query plumbing

- [x] 1.1 Add `ui/feed.py` with `parse_params(request) -> FilamentListParams | error message` (fixed `limit=20`, repeated `tag`, `offset`, first Pydantic error `msg` on failure) and `feed_url(...)` (sorted, de-duplicated tags, empty `q` omitted, add/remove tag, offset); unit tests cover normalization (`?tag=Shopping List` → `shopping-list`), a 60-character tag, `offset=-5`, `offset=abc`, and URL building
- [x] 1.2 Add `excerpt(body, length=160)` in `ui/feed.py`; unit tests cover headings, emphasis, inline code, links (text kept), images, list/quote markers, code fences, whitespace collapsing and cutting at a word boundary with "…"

## 2. Feed view and templates

- [x] 2.1 Replace `ShellView` with `FeedView` at `/` (name `home`) using a new `HtmxLoginRequiredMixin`; full page vs. results partial (`offset` 0) vs. page partial (`offset` > 0) vs. full page for `HX-History-Restore-Request`; `Vary: HX-Request` on every response; tests for each response kind and the header, and that a signed-out HTMX request gets 204 + `HX-Redirect` to `/accounts/login/?next=<feed URL>` while a normal one still gets 302
- [x] 2.2 Templates: `feed_pane.html` (enabled GET search form with HTMX attributes and the `#feed-tag-inputs` container), `feed_results.html` (OOB hidden tag inputs, chips with remove links, `role="status"` count, `<ol>` of cards, sentinel, or empty / no-results / message state), `feed_page.html` (cards + sentinel), `feed_card.html` (title, excerpt, `<time>` in the home timezone, tag links); tests: cards render title, excerpt, date and tags; a tag link points to `/?tag=<name>` with the current `q` kept
- [x] 2.3 Search and filter tests through `/` (pytest-django): newest first without `q`; `q` matches title, body and tag names, ranked; one tag; two tags (AND); `q` + tag; soft-deleted filaments hidden; refresh of `/?q=album&tag=music` renders the box value and the chip
- [x] 2.4 Paging tests: 45 filaments → first page 20 cards and a sentinel for `offset=20`; `offset=20` page partial has 20 cards and a sentinel for 40; `offset=40` has 5 and no sentinel; paging a search keeps `q`, tags and ranking order
- [x] 2.5 Edge-state tests: no filaments → dictate prompt; filters matching nothing → "No filaments match" + "Clear search" linking to `/`; 60-character tag and `offset=-5` → plain message, status 200

## 3. Styling and browser check

- [x] 3.1 Style cards, chips, count, spinner and states per `docs/design-system.md` (feed card, tag, button, input); rebuild with `manage.py tailwind build` and check the built CSS contains the new classes
- [ ] 3.2 Check in a browser (`manage.py tailwind runserver`, a few test filaments): debounce feels right and pushes one history entry per search, back/forward restore the feed, infinite scroll loads inside the pane and at phone width, tag click and chip removal work, focus stays in the search box while results update

## 4. Docs

- [x] 4.1 Update CLAUDE.md (project status: step 13), `docs/roadmap.md` step 13 (note `intersect once` instead of `revealed`, and that clicking a tag adds it), and `docs/design-system.md` (filter chips, count line) if their styling differs from what's written; verify links and commands in the edited sections

## 5. Integration check

- [x] 5.1 Deploy (`docker compose --profile public up -d --build`), confirm the edge allowlist is unchanged (`/api/`, `/admin/`, `/o/introspect/` still 404) and, on the phone, sign in at `https://myfilaments.dev/` and see your real filaments, search one by keyword and filter by a tag

## Workflow follow-up

- After `/opsx:apply`, run one round of `/code-review`, verify and fix real findings with tests, and report false alarms.
- Wait for "commit and push" (straight to main), then archive with `/opsx:archive`.
