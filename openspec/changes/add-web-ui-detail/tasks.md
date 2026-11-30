# Tasks

## 1. Markdown rendering

- [x] 1.1 Declare `markdown-it-py` in `backend/pyproject.toml` (`uv sync`; `uv.lock` already has 4.3.0) and add `ui/markdown.py::render(body)` (`js-default` preset, HTML off, link rule keeping only `http`/`https`/`mailto`/relative targets with `target="_blank" rel="noopener noreferrer"`); unit tests: headings, emphasis, strikethrough, lists, code fence, table, `<script>` and `<img onerror>` escaped as text, `javascript:` and `data:text/html` links not rendered as links, an `https` link gets `target`/`rel`

## 2. Routes and view

- [x] 2.1 Add `filaments/<str:pk>` (name `filament`) to `ui/urls.py` on `FeedView`; parse the id as a UUID; full page at `/filaments/<id>` renders the shell with the detail pane filled and the feed from the query; an HTMX request with `HX-Target: detail-pane` gets only the detail partial; other HTMX requests get the step 13 feed partials; tests for each response kind, `Vary` on the detail partial, and a signed-out HTMX and normal request to `/filaments/<id>` (204 + `HX-Redirect` with `next`, and 302)
- [x] 2.2 Read the open filament from `HX-Current-URL` (`/filaments/<uuid>` only) for feed requests: `HX-Push-Url` becomes `/filaments/<id>?<canonical query>`; tests: search, tag filter and chip removal with a filament open push the filament path; a non-matching or missing `HX-Current-URL` pushes `/?…`; paging still pushes nothing
- [x] 2.3 Not found: unknown, malformed and soft-deleted ids render the not-found pane with status 404 (full page with a working feed, and the HTMX partial); add the 404 `responseHandling` entry to `htmx-config` in `base.html`; tests for all three cases in both modes

## 3. Templates

- [x] 3.1 Feed card: the title becomes the card's one stretched link to `/filaments/<id>?<feed query>` (`hx-get`, `hx-target="#detail-pane"`, `hx-push-url`), tags above it, `id="card-<uuid>"`, selected style + `aria-current="true"` for the open id; tests: card href keeps `q` and tags, only the open card has `aria-current` on a full page load and in a results partial with a filament open
- [x] 3.2 Detail partials `detail_pane.html` (the section) and `detail_content.html` (what swaps into it): close link and phone-only "Back to feed" (`/` + feed query), `<h1>` title, created date, "Updated" only when more than a minute after created, tags as feed-filter links (`hx-target="#feed-results"`), rendered body in `.markdown`; OOB re-render of the newly opened card (selected) and the previous one from `HX-Current-URL` (unselected); `detail_empty.html` placeholder hidden below `md` but the pane itself not; tests: title, body HTML, dates in the home timezone (updated shown / hidden), tag links, close URL, both OOB cards present with the right `aria-current`
- [x] 3.3 Prose styles (`.markdown`) and the phone overlay in `ui/tailwind/source.css` / templates per `docs/design-system.md` (Detail pane); `pre` and tables scroll inside their box; rebuild with `manage.py tailwind build` and check the built CSS has the new classes

## 4. Edge

- [x] 4.1 Add `/filaments/*` to `@webui` in `edge/Caddyfile` (and its comment); with `--profile remote` up, curl `http://127.0.0.1:8080`: `/filaments/<uuid>` → 302 to login, `/filaments` → 404, `/api/filaments/<uuid>`, `/api/`, `/admin/`, `/o/introspect/` → 404

## 5. Browser check and docs

- [ ] 5.1 Check in a browser (`manage.py tailwind runserver`, a few test filaments with Markdown): open cards, the highlight moves, back/forward/refresh restore filament + feed, search and tag clicks keep the filament open, close works, not-found pane for a deleted note, long code and tables don't widen the page, the phone overlay and "Back to feed" at phone width
- [x] 5.2 Update CLAUDE.md (project status: step 14; `/filaments/<id>` in the public web UI paths in "Remote access"), `docs/remote-access.md` (allowlist), `docs/roadmap.md` step 14 (URL shape, renderer) and `docs/design-system.md` (Detail pane) if the built styling differs; verify links and commands in the edited sections

## 6. Integration check

- [ ] 6.1 Deploy (`docker compose --profile public up -d --build`), curl `https://myfilaments.dev`: `/filaments/<uuid>` → 302, `/api/`, `/admin/`, `/o/introspect/` → 404; on the phone, sign in, open a real filament, and go back to the feed

## Workflow follow-up

- After `/opsx:apply`, run one round of `/code-review`, verify and fix real findings with tests, and report false alarms.
- Wait for "commit and push" (straight to main), then archive with `/opsx:archive`.
