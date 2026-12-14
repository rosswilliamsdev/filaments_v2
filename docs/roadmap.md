# Filaments v2 — Development Roadmap

_Created 2026-11-19_

The order to build Filaments v2, one feature at a time. Each step is sized to be one OpenSpec change (`/opsx:propose` → `/opsx:apply` → `/opsx:archive`) and ends with something you can check works.

Scope and design decisions live in [`docs/PRD.md`](docs/PRD.md), [`docs/backend-planning-doc.md`](docs/backend-planning-doc.md), and [`docs/frontend-planning-doc.md`](docs/frontend-planning-doc.md). This file only covers **order** and **why that order**.

## Ordering principles

1. **Riskiest unknowns first.** The open risk that could still change the plan is the OAuth flow Claude expects (PRD risk #2), so it can start early, in parallel with the API. Risk #1 (voice mode) was settled by step 0.
2. **Build from the bottom up.** Models → shared schemas → API → MCP tools → public exposure. Each layer is tested before the next one depends on it.
3. **Stdio first, remote second.** Every MCP tool is checked locally over stdio before it goes behind the tunnel and OAuth.
4. **Data safety before real data.** Backups are running before notes you care about go in.

## At a glance

| # | Feature | Phase | Depends on |
|---|---------|-------|------------|
| 0 | ~~Voice-mode spike~~ ✅ done — use dictation | Phase 1 | — |
| 1 | Project scaffolding | Phase 1 | — |
| 2 | Data model | Phase 1 | 1 |
| 3 | Shared schemas + tag normalization | Phase 1 | 2 |
| 4 | API: create, get, update, delete | Phase 1 | 3 |
| 5 | API: list, search, tags | Phase 1 | 4 |
| 6 | Service-token auth on the API | Phase 1 | 4 |
| 7 | MCP server over stdio | Phase 1 | 5, 6 |
| 8 | OAuth authorization server | Phase 1 | 1 |
| 9 | Remote MCP: Streamable HTTP + tunnel | Phase 1 | 7, 8 |
| 10 | Backups + soft-delete sweep | Phase 1 | 2 |
| 11 | Phase 1 acceptance: dictation end to end | Phase 1 | 9, 10 |
| 12 | Web UI shell + login | Phase 2 | 11 |
| 13 | Feed: list, infinite scroll, search | Phase 2 | 12 |
| 14 | Detail pane + Markdown rendering | Phase 2 | 13 |
| 15 | In-place editing + auto-save | Phase 2 | 14 |
| 16 | Mobile layout + accessibility pass | Phase 2 | 15 |
| 17 | Keep the user's voice: original dictations + writing guide | Future | 11, 15 |
| 18 | No near-duplicate tags: refuse close tags, merge tags | Future | 17 |
| 19 | Upload documents as notes | Future | 15, 18 |
| 20 | Tag themes + the tag graph | Future | 18, 16 |
| 21 | Auto-tidy themes + the graph on the home page | Future | 20 |

Steps 8 and 10 don't depend on the API chain, so they can be done earlier or alongside steps 4–7.

---

## Phase 1 — Voice capture (MVP)

### 0. Voice-mode spike — ✅ done 2026-11-19
**Result:** Voice mode could not call custom connector tools. Dictation (speech-to-text into a normal Claude chat) can, so capture uses dictation for now. Nothing else in the plan changes: the MCP tools, OAuth, and tunnel work the same way.
**Going forward:** Build as if voice mode will work later. Step 7 makes tool responses readable aloud, and the Future list includes retesting voice mode.
**Mitigates:** PRD risk #1.

### 1. Project scaffolding
**Goal:** An empty Django project that runs in Docker Compose.
- Django 5.2 project, `pyproject.toml`, `.env` / `.env.example`, `.gitignore`
- Docker Compose with `web` and `db` (add `mcp` and `cloudflared` in later steps)
- pytest-django set up with one passing test; `GET /api/health` via Ninja
- Fill in the real commands in `CLAUDE.md` and remove the "Pre-code" note

**Done when:** `docker compose up` works and `/api/health` returns 200.

### 2. Data model
**Goal:** `Filament` and `Tag` in Postgres.
- `Filament` (UUID, title, body, source, timestamps, `deleted_at`) and `Tag` (unique name), M2M
- `search_vector` with a GIN index (title weight A, body weight B)
- Default manager that hides soft-deleted rows
- **Settled:** `search_vector` is a `GeneratedField` (`english` config); tags stay out of it and are matched in step 5

**Done when:** Migrations apply, and model tests cover the soft-delete manager and the search vector updating.

### 3. Shared schemas + tag normalization
**Goal:** One place that defines every request and response shape.
- `schemas` package: create/update/read filament, tag-with-count, list/search params
- Tag normalization (trim → strip accents → lowercase → non-letters/digits to hyphens → dedupe) and the 8-tag limit, as validators
- Home timezone (`FILAMENTS_TIMEZONE`) so date filters mean the user's local day
- No Django imports in `schemas`, so the MCP server can install it on its own

**Done when:** Unit tests cover normalization, the tag limit, and invalid input.

### 4. API: create, get, update, delete
**Goal:** Write and read single filaments.
- `POST`, `GET /{id}`, `PATCH /{id}`, `DELETE /{id}` (soft delete)
- Filament + tag writes in one transaction; tags get-or-created after normalization
- `{"detail": ...}` errors; 422s with field-level detail

**Done when:** Integration tests cover each route, including 404 on a soft-deleted filament and 422 on 9+ tags.

### 5. API: list, search, tags
**Goal:** The retrieval Claude depends on.
- `GET /api/filaments` with `q`, `tags` (all must match), `date_from`, `date_to`, `limit`, `offset`
- Ordered by rank when `q` is set, otherwise newest first
- `q` matches the search vector **or** tag names (agreed in step 2; tags aren't in the generated vector), using the `english` config
- `GET /api/tags` with usage counts (excluding soft-deleted filaments); tags with no remaining filaments are kept in the table but hidden here

**Done when:** Tests cover each filter alone and combined, ranking order, and paging.

### 6. Service-token auth on the API
**Goal:** Only the MCP server can call the API. (The Phase 2 web UI calls `filaments/services.py` and `queries.py` in-process with session login, so it never needs the token.)
- A custom Ninja auth class that checks a bearer token from `.env`
- Every route except `/api/health` requires it

**Done when:** Tests confirm 401 without the token and 200 with it.

### 7. MCP server over stdio
**Goal:** All six tools working locally against the real API.
- FastMCP 4 server (`mcp_server/`, run with `python -m filaments_mcp`), an HTTP client to the API using the service token. A stdio server is launched by its client, so the `mcp` Compose service comes in step 9
- Tools: `create_filament`, `search_filaments`, `get_filament`, `update_filament`, `delete_filament`, `list_tags`
- Tool inputs use the shared schemas; API errors become readable messages
- Voice-ready responses: short, plain-language confirmations and errors that make sense read aloud (e.g. "Saved 'Album cover ideas' with tags music, design")
- ~~Deferred decision~~ settled: `list_filaments` and `search_filaments` merged into `search_filaments` (one tool per API route)

**Done when:** A local Claude client (e.g. Claude Code or Claude Desktop over stdio) can create, find, edit, and delete a filament.

### 8. OAuth authorization server
**Goal:** The OAuth flow claude.ai custom connectors expect.
- django-oauth-toolkit 3.4: RFC 8414 metadata, PKCE, resource binding, introspection; a pre-registered Claude client (`setup_oauth_clients`); 1 h access / 90 d rotating refresh tokens
- Login with your Django account during connector setup, with a 10-failure / 5-minute lockout per IP address
- ~~Deferred decisions~~ settled: the OAuth details above, and **introspection** (DOT tokens are opaque) for the MCP server's token check

**Done when:** You can complete the OAuth flow by hand (or with a test client) and receive a token the MCP server would accept.
**Resolves:** PRD risk #2.

### 9. Remote MCP: Streamable HTTP + tunnel
**Goal:** The MCP server reachable from claude.ai, protected by OAuth.
- Streamable HTTP transport alongside the stdio entry point, run as the `mcp` service in Docker Compose (API at `http://web:8000/api`)
- MCP server checks the OAuth token on every request
- `cloudflared` service in Docker Compose (profile `public`); a Caddy `edge` allowlist routes only the MCP and OAuth endpoints, never `/api/`
- ~~Deferred decision~~ settled: the domain is **`myfilaments.dev`** (setup steps in `docs/remote-access.md`)

**Done when:** The connector is added in claude.ai on desktop, and a request without a token is rejected.

### 10. Backups + soft-delete sweep
**Goal:** Data survives the laptop failing.
- Nightly `pg_dump` to a destination off the server, by a nightly scheduled task (Windows Task Scheduler → WSL Ubuntu)
- Management command that hard-deletes filaments soft-deleted more than 30 days ago, run by that same nightly task
- ~~Deferred decision~~ settled: **a personal cloud drive through rclone, encrypted with age** to a public key (private key in a password manager). 35 days kept remotely, 7 locally; the purge runs only after a successful backup (`ops/`, runbook `docs/backups.md`)
- **Test a restore** into a fresh database (`ops/restore.sh` uses a throwaway container)

**Done when:** A backup from last night restores successfully, and the sweep has a test.
**Resolves:** PRD risk #3.

### 11. Phase 1 acceptance: dictation end to end
**Goal:** The MVP works the way it's meant to be used.
- From the phone, dictating into a Claude chat: capture a note, find it by keyword, find it by tag, edit it, delete it
- Server PC set up for always-on (never sleeps, stays signed in and locked, Docker Desktop starts at sign-in), plus an external uptime monitor: `docs/always-on.md`
- The checks and the 7-day log: `docs/acceptance.md`

**Done when:** A week of real daily use with no lost notes.

---

## Phase 2 — Web UI

### 12. Web UI shell + login
- Django session login, base template, Tailwind standalone CLI with the v1 design tokens (warm neutrals, Lora/Inter/JetBrains Mono, 8px radius)
- HTMX loaded; split-pane layout skeleton
- Route the web UI through the tunnel behind login
- ~~Deferred decision~~ settled: **`django-tailwind-cli`** with Tailwind v4 (tokens and components in `docs/design-system.md`)

### 13. Feed: list, infinite scroll, search
- Newest first, 20 per page, the next page loads when the last card scrolls into view (`hx-trigger="intersect once"`: `revealed` only watches window scrolling, and the feed scrolls inside its pane)
- Search box with a 300ms debounce; clicking a tag adds it to the filters (removable chips; several tags must all match)
- Search and filters kept in the URL with `hx-push-url`
- Empty-feed and no-results states
- Served by `/` itself (HTMX requests get partials), so the edge allowlist doesn't change

### 14. Detail pane + Markdown rendering
- Title, Markdown body rendered on the server, tags, created/updated dates
- Selected filament kept in the URL (`/filaments/<id>?q=...`), so refresh, back, and bookmarks restore the view; the path is the open filament and the query the feed, so searching keeps it open
- Clicking a card opens it beside the feed without reloading; the open card is highlighted (`aria-current`); tags in the pane filter the feed
- Markdown via `markdown-it-py` with raw HTML off (only http/https/mailto/relative links; links to other sites open in a new tab; images are shown as links, never loaded)
- Unknown or deleted ids: "This filament doesn't exist or was deleted", status 404, feed still works
- A minimal phone overlay (the open filament covers the feed, with "Back to feed") until step 16
- `/filaments/*` added to the edge allowlist (restart `edge` after editing the Caddyfile; it's read at start)

### 15. In-place editing + auto-save
- "Edit" turns the open filament's title, tags and Markdown body into fields in the same pane; "Done" shows the rendered result. Each field saves about 1 second after typing stops and when it loses focus; "Saving… / Saved" indicator; the feed card follows
- On failure: edits stay on screen, "Not saved, retrying", 5 attempts in all (2, 4, 8, 16 s gaps), then "Not saved" + Retry; leaving the filament or the page with unsaved edits asks first (`ui/static/js/editor.js`, the one hand-written script)
- Refused values (empty title or body, >8 tags) are never saved and show their reason by the field
- Each save carries the version it edited: a filament Claude changed meanwhile is never overwritten ("Changed elsewhere", 409)
- `/filaments/<id>/edit` and `/delete` (already covered by `/filaments/*` at the edge); `/static/js/*` added to the edge allowlist
- ~~Deferred decisions~~ settled 2026-11-30: **tags editable** as one comma-separated field; **no web create** (capture stays with Claude); **delete asks for confirmation**, no trash view; **retry 5 times**, then a Retry button; edits made elsewhere are **detected, not overwritten**

**Done when:** Tests show that a failed save never silently loses edits.

### 16. Mobile layout + accessibility pass
- Single column below 768px; feed first, tap to open detail: the filament replaces the feed under the header, the feed stays loaded but `inert`, nothing scrolls behind it; tags in an open filament close it and filter the feed
- Focus follows the pane (title on open, title field on Edit, back to the card on close); "Skip to filaments"; page titles name the open filament
- WCAG AA contrast (new `error-strong` / `success-strong` text tokens, darker placeholders; a test checks every text/background pair), visible focus states, 44px tap targets, 16px fields on phones
- Reviewed against the Vercel Web Interface Guidelines (what's deliberately skipped: the step's design.md)
- ~~Deferred decision~~ settled 2026-11-30: the breakpoint is **768px** (`md`)

---

## After Phase 2

### 17. Keep the user's voice (`add-voice-guide`)
Settled in an explore session on 2026-12-02. Claude was smoothing out how the user talks; Wispr Flow's learn-from-corrections idea, minus the extra work.
- **Original dictation kept:** `create_filament`/`update_filament` take `dictation`, the user's words exactly as received. Stored as dated, read-only records per capture or addition (`Dictation`); never searched; shown folded away as "What I said" in the detail pane. Notes Claude writes itself (a recipe, a summary) have none
- **Writing guide** (`WritingGuide`, one row, ≤4,000 characters, seeded from `filaments/default_guide.py`): cleanup level 2 (remove "um", filler "like", stutters, false starts; keep the user's wording and hedges; never reword or summarise); first person, never mention Claude, no sign-offs; one dictation is one note; structure where it helps; plain-label titles; "add to a note" appends, weaving only when asked; tags and dates; a voice-examples section
- **Claude reads it** before its first write in a conversation (`get_writing_guide`); **changes it** from chat only after reading the change back and hearing yes (`update_writing_guide`, version-checked, 409 if the web UI changed it meanwhile); the user can edit it at **`/guide`**
- **Voice check on request:** `list_dictations` shows recent dictations beside their notes; Claude compares them and suggests guide changes and example quotes for the user to approve
- Nine MCP tools now; new routes `/api/guide` and `/api/dictations`; `/guide` added to the edge allowlist
- Replaces the four filament rules kept in claude.ai memory (deleted there by hand)

### 18. No near-duplicate tags (`add-tag-dedup`)
Settled 2026-12-02. Today's tags already had `dream` and `dreams`.
- **Refused on write:** a new tag that's only a spelling variant of an existing tag (singular/plural, hyphens, a missing, extra or swapped letter in tags of 7+ characters; never a changed letter or one tag inside another) is refused, by the API and the web editor alike, with "dreams is close to your existing tag dream; use dream". The existing tag always wins; no override. Claude re-saves with it without asking
- **Writing guide rule:** check `list_tags` for plurals, synonyms and overlaps before making a tag (added to the live guide by migration 0004)
- **`merge_tags`** tool and `POST /api/tags/merge`, for synonyms that slip through (Claude reads the merge back first)
- **`merge_close_tags`** command: one-time cleanup of existing pairs (dry run first)

### 19. Upload documents as notes (`upload-documents`)
Settled in an explore session on 2026-12-12 (closes PRD open question #6). Mostly Markdown files, sometimes a short PDF; the point is to find them by tag and keyword like any note.
- **An upload is a filament** (`source` `upload`): the body is the document's text, so search, tags, the feed, the editor and all ten MCP tools work unchanged. The body stays editable
- **`/upload`** (linked from the header): one `.md`/`.pdf` file, title and tags. Picking a file fills in the title (front matter `title:`, a leading `# Heading`, or the filename) and tags (front matter `tags:`, near-duplicates swapped for the existing tag). **At least one tag is required.** Overturns step 15's "no web create" for uploads only
- **Original file kept** (`Original`, bytes in Postgres, so backups cover it): "Original file" in the pane, always a download (`/filaments/<id>/original`); `get_filament` says "Uploaded from <file>."
- **Limits:** 5 MB a file (the edge refuses bodies over 20 MB), PDFs ≤10 pages, ≤200,000 characters of text. Refused: other file types (checked by content), non-UTF-8 text, PDFs that need a password, PDFs with no text (scanned; no OCR)
- **PDF text** with pypdf: lines joined into paragraphs (blank lines, sentence ends, short lines, form fields, rejoined hyphenation), Markdown syntax at line starts escaped

### 20. Tag themes and the tag graph (`tag-themes-graph`)
Settled in an explore session on 2026-12-13: something like Obsidian's graph, without linking notes.
- **Themes:** Claude groups tags into named themes (`Theme`, ≤12, a fixed colour slot each). Each tag is in one theme, or **loose** when it names a kind of note (`journal`, `todo`)
- **Silent theming:** a save that adds a tag with no theme replies "No theme yet: ocean."; Claude calls `set_tag_theme` without asking. Renames (`rename_theme`) and moving themed tags happen only after a read-back and a yes ("tidy my themes"). `list_tags` replies grouped by theme. Twelve MCP tools; routes `/api/themes/assign` and `/api/themes/rename`
- **`/graph`** (header link): tags on a dark canvas, sized by use, joined when they share a note (weighted so `journal` doesn't dominate), coloured and labelled by theme, loose tags faded; laid out on the server with networkx (+ numpy), seeded so it doesn't jump; nodes link to the feed; `graph.js` highlights neighbours. A theme list beside it renames themes and moves tags. Phones get the list only
- `merge_tags` keeps themes; `/graph`, `/graph/themes`, `/graph/tags` added to the edge allowlist

### 21. Auto-tidy themes and the graph on the home page (`auto-tidy-graph-home`)
Decided by the user on 2026-12-13 (option B), replacing step 20's confirm-first tidy.
- **Tidy after every save:** after each `create_filament`/`update_filament`, Claude themes new tags and may move themed or loose tags, start themes and rename themes, without asking and without mentioning themes. "Tidy my themes" still works: Claude does it, then says what changed. `rename_theme` is non-destructive (no confirmation prompt). `merge_tags` still needs a yes. Web edits aren't tidied (no server-side LLM); Claude catches up on its next save
- **Home graph:** with no filament open, the detail pane shows the tag graph (same drawing as `/graph`, "Themes" link to it) instead of "Select a filament to read it." Desktop only; no new path, no edge change

### 22. The graph draws itself in (`graph-entrance-animation`)
Decided by the user on 2026-12-13, as the one exception to the motion rules.
- **Entrance animation** each time the tag graph appears (full load of `/graph` or `/`, every swap into the home pane; not after a theme edit on `/graph`): dots flicker and scale in theme by theme with a ripple, then edges draw from the earlier dot to the later one; about 5s; any click, wheel or key finishes it. Reduced motion: a 300ms fade. No JS: drawn at once
- `graph.js` loads without `defer` so it can hide the graph before the first paint; no server or edge change

### 23. The graph drifts (`graph-idle-drift`)
Decided by the user on 2026-12-13, as a second exception to the motion rules.
- **Idle drift** after the entrance ends or is skipped: every dot floats very slightly (at most 2 SVG units, its own 14–20s loop per axis), edges stay attached, labels stay still (moving text shimmers); eases in over 2s; one `requestAnimationFrame` loop in `graph.js`, paused with the tab hidden. Reduced motion: none. No JS: still
- **Softer canvas** (same step, after the user's first look): tag names rest at a dimmer `graph-text` and brighten to `graph-text-strong` when highlighted; edges fainter (0.22, 0.5 when highlighted); theme names at 0.85; loose tags fade only their dot and edges, their names in `theme-none`
- No server, template or edge change

---

## Future (not scheduled)

- Voice mode capture: retest from time to time; once it can call custom connector tools, run the step 11 checks in voice mode

- iOS Share Extension
- Export all filaments to Markdown
- Move from the laptop to Railway or a VPS

---

## Waiting on you: checks by hand

Steps whose last checks need a person, a browser, a phone or the live server. Tick them here (or in the change's `tasks.md`) as they're done.

- [x] **Step 11** (accepted 2026-12-13): the 7-day dictation log (`docs/acceptance.md`)
- [x] **Step 12, phone** (passed 2026-12-01): the shell at 375px (stacked, no sideways scroll, 44px header buttons); from the phone, sign in at `https://myfilaments.dev/` and run acceptance check 2 in Claude to confirm the connector still works
- [x] **Step 12, desktop** (passed 2026-12-02): the shell at desktop width (panes side by side, no sideways scroll, focus rings)
- [x] **Step 15, deploy** (done 2026-12-01, curl checks passed): `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge` (the Caddyfile changed). Curl the edge: `/static/js/editor.js` → 200, `/filaments/<uuid>/edit` → 302 to login, `/api/`, `/admin/`, `/o/introspect/` → 404
- [x] **Step 15, browser** (passed 2026-12-13): Edit, then change the title, tags and body (Saving… → Saved; the card follows; Done shows the rendered body). Empty the title, and enter 9 tags (message by the field, nothing saved). Stop `web` mid-edit (`docker compose stop web`): "Not saved, retrying…", then after 5 tries "Not saved" + Retry; start it again and press Retry → Saved. With a failed save, click another card / Close / Done (asked first; Stay keeps the text) and reload the tab (browser asks). Edit the same filament from Claude while the editor is open, then type (→ "Changed elsewhere", nothing overwritten). Delete → Cancel; Delete → Yes (pane closes, card gone, count and "Deleted …" notice, Back doesn't reopen it)
- [x] **Step 15, phone** (passed 2026-12-01): open a filament, Edit, change the body, Done; Delete → Yes
- [x] **Step 16, deploy** (done 2026-12-01 with step 15): `docker compose --profile public up -d --build` (no edge change; if step 15 isn't deployed yet, do its deploy and edge restart instead, which covers both)
- [x] **Step 16, phone** (passed 2026-12-01): open a filament and go back: the feed keeps its scroll; while open, the feed can't be scrolled or reached; a tag in the filament closes it and filters; every button, tag and chip is easy to tap; focusing a field doesn't zoom; long code and tables scroll inside their box
- [x] **Step 17, deploy** (done 2026-12-02, curl checks passed): `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge` (the Caddyfile changed). Curl the edge: `/guide` → 302 to login; `/api/guide`, `/api/dictations`, `/guide/x`, `/admin/`, `/o/introspect/` → 404
- [x] **Step 17, connector** (done 2026-12-13): in the Claude app, reconnect the Filaments connector (or start a new chat) so Claude sees the nine tools and the new instructions
- [x] **Step 17, capture** (done 2026-12-13): dictate a rambly note on the phone with an "um", a filler "like" and a hedge ("kind of"). The saved note drops the filler, keeps the hedge, and "What I said" shows your exact words. Then "add to that note: …": the new words are appended and a second "What I said" entry appears
- [x] **Step 17, guide from chat** (done 2026-12-13): say "remember: …" to Claude. It reads the rule back, saves only after your yes, and the rule shows at `/guide`. Edit the guide at `/guide`, then ask Claude to change it again in the same chat: it's told the guide changed and reads it again first
- [x] **Step 17, voice check** (done 2026-12-13): after a few captures, ask Claude to check how it's been keeping your voice. It compares notes with what you said and suggests changes for you to approve
- [x] **Step 17, claude.ai memory** (done 2026-12-13): ask Claude in the app to forget the filament-writing rules in its memory (date to-do lists, tag longer filaments generously, write in your voice and never mention Claude). Keep the OurFamilyWizard "no sign-offs" memory: it serves other drafts too
- [x] **Step 18, deploy** (done 2026-12-02, curl checks passed; dry run listed `dream → dreams` and `to-do → todo`, both on 0 live notes)
- [x] **Step 18, cleanup** (done 2026-12-13): decide on the dry-run list, then `docker compose exec web python manage.py merge_close_tags` (dry run), and `--apply` after you've seen the list
- [x] **Step 18, connector** (done 2026-12-13): reconnect, so Claude sees ten tools
- [x] **Step 18, capture** (done 2026-12-13): dictate a note that would naturally get the plural of an existing tag. It's saved with the existing tag and you're not asked. Then say "merge X into Y": Claude reads it back, and merges after your yes
- [x] **Step 16, keyboard and screen reader** (passed 2026-12-13): Tab from the top reaches "Skip to filaments"; Enter on a card puts focus on the title; Close returns to the card; Edit → title field, Done → title; Delete puts focus on Cancel, Esc returns to Delete. A VoiceOver (phone) or NVDA (PC) pass over open, edit, "Saved" being announced, and delete
- [x] **Step 19, deploy** (done 2026-12-12, curl checks passed): `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge` (the Caddyfile changed). Curl the edge: `/upload` → 302 to login, `/upload/x` → 404, a 25 MB POST to `/upload` → 413, `/filaments/<uuid>/original` → 302 to login; `/api/`, `/admin/`, `/o/introspect/` → 404
- [x] **Step 19, desktop** (done 2026-12-13): upload a Markdown file with front matter (title and tags filled in; the note opens; searching a word from it finds it; "Original file" downloads the same file). Then two or three real PDFs: check the paragraphs read well (the joining rules were written without real files; edit the body if not)
- [x] **Step 19, phone** (done 2026-12-13): Upload from the header; the file picker offers `.md` files (if they're greyed out, drop `accept` from the file field in `ui/templates/ui/upload.html`); the upload works over the tunnel and opens the note
- [x] **Step 20, deploy** (done 2026-12-13): `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge` (the Caddyfile changed). Curl the edge: `/graph` → 302 to login, `/graph/x` → 404, `/api/themes/assign`, `/api/`, `/admin/`, `/o/introspect/` → 404
- [x] **Step 20, connector** (done 2026-12-13): reconnect in the Claude app so Claude sees twelve tools and the theme instructions
- [x] **Step 20, first tidy** (done 2026-12-13): ask Claude to "tidy my themes": it proposes themes and loose tags for the existing tags and sets them only after your yes. `/graph` then shows coloured, named clusters
- [x] **Step 20, capture** (done 2026-12-13): dictate a note that needs a new tag. You hear only "Saved …"; the tag shows in a theme on `/graph`
- [x] **Step 20, desktop** (done 2026-12-13): hover and tab across nodes (neighbours highlight); click a tag (the feed filters); rename a theme and move a tag from the list; reload (same layout)
- [x] **Step 20, phone and screen reader** (done 2026-12-13): `/graph` at 375px shows only the theme list (no sideways scroll, tags and forms easy to tap); VoiceOver or NVDA reads the theme list and the node names
- [x] **Step 21, deploy** (done 2026-12-13): `docker compose --profile public up -d --build` (no edge change); curl `/` → 302 to login
- [x] **Step 21, connector** (done 2026-12-13): reconnect in the Claude app so Claude gets the new instructions; `rename_theme` no longer asks for confirmation
- [x] **Step 21, capture** (done 2026-12-13): dictate a note. You hear only "Saved …"; Claude may call theme tools afterwards without asking, and `/graph` shows the result
- [x] **Step 21, desktop** (done 2026-12-13): sign in and the home pane shows the graph; open and close a filament (the graph comes back, neighbours highlight on hover); delete one (the graph comes back); click a node (the feed filters, the graph stays)
- [x] **Step 21, phone** (done 2026-12-13): `/` at 375px is unchanged: the feed only, no sideways scroll
- [x] **Step 22, deploy** (done 2026-12-13): `docker compose --profile public up -d --build` (no edge change)
- [x] **Step 22, desktop** (done 2026-12-13): load `/graph` (dots theme by theme with ripples, then edges; ends on the usual graph, no flash first); open and close a filament on `/` (plays again); rename a theme on `/graph` (no replay); click or press a key mid-animation (finishes at once; a click on a node opens it); hover during it (neighbours highlight); turn on reduced motion in the OS (300ms fade only)
- [x] **Step 23, desktop** (done 2026-12-13): after the entrance (and after skipping it) the dots float very slightly without a jump, edges stay attached, labels stay still; the canvas looks softer and a hovered tag's names brighten; loose tags' names are readable; rename a theme on `/graph` (it keeps drifting); hover and click still work; with reduced motion on, the graph stays still
- [x] **Step 19, Claude** (done 2026-12-13): ask Claude to find something that's only in an uploaded document; reading the note says "Uploaded from …"
