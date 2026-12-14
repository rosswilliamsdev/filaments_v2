# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project status

Roadmap steps 1–9 are in place: Docker Compose scaffolding with `GET /api/health`, the `Filament`/`Tag` models, the shared `schemas` package, create/get/update/delete plus list/search under `/api/filaments`, and `/api/tags`, all behind a service bearer token, the stdio MCP server with six tools, the OAuth authorization server (django-oauth-toolkit) with its login page, and remote access: MCP over Streamable HTTP with OAuth introspection, a Caddy edge allowlist and a Cloudflare Tunnel at `https://myfilaments.dev` (setup: `docs/remote-access.md`). Step 10 adds nightly age-encrypted backups to a cloud drive (rclone) and the 30-day soft-delete purge (`ops/`, runbook `docs/backups.md`). Step 11, Phase 1 acceptance, is done: always-on host setup and the uptime monitor (`docs/always-on.md`), the phone dictation checks and the 7-day log (`docs/acceptance.md`). No code. Phase 2 has started: step 12 adds the web UI shell at `/` (app `ui/`, session login, Tailwind v4 via `django-tailwind-cli`, vendored HTMX and fonts, WhiteNoise for static files; tokens in `docs/design-system.md`). Step 13 adds the feed: `/` lists filaments through `filaments/queries.py` in-process (20 per page, infinite scroll, debounced search, tag-filter chips, state in the URL); HTMX requests to `/` get partials, so no new public path (`ui/feed.py`, `ui/views.py`). Step 14 adds the detail pane: `/filaments/<id>?<feed query>` opens a filament beside the feed (path = open filament, query = feed state; HTMX requests targeting `#detail-pane` get the pane), Markdown rendered by `ui/markdown.py` (markdown-it-py, raw HTML off, only http/https/mailto/relative links, images shown as links); every feed and pane request shares one `hx-sync` queue (`queue all`). Step 15 adds editing: "Edit" swaps the pane to fields (`/filaments/<id>/edit`: GET the editor, POST one field with the version it edited; `ui/editing.py`), auto-saved 1s after typing and on blur, with out-of-band responses (status, field error, version, card); a stale version is refused (409, `services.FilamentConflict`) so Claude's edits are never overwritten; delete asks in a popover (`/filaments/<id>/delete`, soft delete, no trash view); no web create (narrowed in step 19). One small script, `ui/static/js/editor.js` (no framework), does retries (5 attempts), the save indicator's client states and the leave-without-saving guard. Pane controls send no query: the server takes the feed state from `HX-Current-URL`. Step 16, the mobile and accessibility pass, settles the breakpoint at 768px (`md`): below it an open filament replaces the feed under the header and `ui/static/js/pane.js` makes the feed `inert` and moves focus with the pane; tags in an open filament on a phone close it and filter (the pane response carries the feed out of band); `error-strong`/`success-strong` text tokens for AA contrast (`backend/tests/test_web_mobile.py` checks the pairs); 44px targets and 16px fields below 768px. Step 17 keeps the user's voice: `create_filament`/`update_filament` take `dictation` (the user's words exactly as received, stored as read-only `Dictation` rows, never searched, shown as "What I said"), and a single `WritingGuide` (≤4,000 characters, seeded from `filaments/default_guide.py`) that Claude reads with `get_writing_guide` and changes with `update_writing_guide` only after the user confirms (version-checked, 409 when stale); the user edits it at `/guide`; `list_dictations` feeds an on-demand voice check. Step 18 refuses near-duplicate tags (see Domain rules) and adds `merge_tags` and the `merge_close_tags` command. Step 19 uploads documents as notes: `/upload` (header link) turns one Markdown or PDF file into a filament with `source` `upload` (body = its text, read by `filaments/uploads.py`: front matter and a leading heading fill in the title and tags, PDF text via pypdf; `services.create_upload`), at least one tag required; the file is kept as a read-only `Original` (bytes in Postgres) and downloads from `/filaments/<id>/original`; `FilamentOut.original_filename` and `get_filament`'s "Uploaded from …" line; no new MCP tool. Step 20 adds tag themes and the tag graph (see Domain rules): `set_tag_theme` and `rename_theme` (twelve MCP tools, routes under `/api/themes/`), save replies that say "No theme yet: …" so Claude themes new tags without asking, `list_tags` grouped by theme, and `/graph` (header link): a server-laid-out SVG (`ui/graph_layout.py`, networkx + numpy, seeded) on the one dark surface, with the theme list beside it (`ui/graph.py`, `static/js/graph.js` for neighbour highlighting; list only below 768px). Step 21 has Claude re-tidy themes after every save without asking (MCP instructions; `rename_theme` non-destructive; `merge_tags` still asks) and shows the tag graph in the home page's empty detail pane (`ui.graph.drawing_context`, `partials/graph_drawing.html`, built in `FeedView._detail`; desktop only). Step 22 draws the graph in each time it appears (`graph.js`, Web Animations API; an exception to the motion rules, see `docs/design-system.md`): dots theme by theme, then edges; any input skips it; reduced motion gets a 300ms fade; `graph.js` isn't deferred so it can hide the graph before the first paint. Step 23, the second motion exception, keeps the graph's dots drifting very slightly (at most 3 SVG units) once the entrance ends: one `requestAnimationFrame` loop in `graph.js` translates the dots' circles and re-points edges, while labels stay still; none under reduced motion. The canvas rests soft (dimmer tag names, fainter edges, theme names at 0.85) and a highlighted tag brightens. Their checks by hand are at the end of `docs/roadmap.md`.

Source of truth, in priority order:
1. `docs/PRD.md` — scope, goals, non-goals, phasing
2. `docs/backend-planning-doc.md` — data model, API, auth, error handling
3. `docs/frontend-planning-doc.md` — Phase 2 web UI
4. `openspec/` — change proposals and specs (spec-driven workflow)

`docs/roadmap.md` sets the build order. Each numbered step is meant to be one OpenSpec change; check it to see what comes next and what a step depends on.

## Layout

A uv workspace with one lockfile (`uv.lock`). Python 3.13.

```
pyproject.toml     # workspace root: dev deps, Ruff and pytest config
backend/           # filaments-backend: Django project (config/), Ninja API (api/), models + write logic (filaments/services.py) + read/search logic (filaments/queries.py) + reading uploaded files (filaments/uploads.py), OAuth clients + login lockout (accounts/), web UI pages + design tokens (ui/: templates, tailwind/source.css, static/ for fonts, HTMX and js/, build/ for the built CSS; graph.py + graph_layout.py for /graph), tests/
schemas/           # filaments-schemas: shared Pydantic models, import name `schemas`. No Django imports.
mcp_server/        # filaments-mcp: FastMCP server, import `filaments_mcp`. HTTP client to the API; no Django.
ops/               # host-side bash scripts: backup.sh, restore.sh, filaments.cron (not in any image; on Windows they run in WSL Ubuntu)
edge/Caddyfile     # the public allowlist: what the tunnel can reach (everything else 404); each new web UI path is added here
compose.yaml       # db + web by default; profile `remote` adds mcp + edge (127.0.0.1:8080); `public` adds cloudflared
```

Never name a local package `mcp` — it shadows the MCP SDK.

## Commands

Run from the repo root. Settings come from `.env` (copy `.env.example`; `DJANGO_SECRET_KEY` is required). Commands on the host need `--env-file .env`.

```bash
uv sync                                          # install everything (workspace + dev tools)
docker compose up -d --build                     # run web + db; API at http://127.0.0.1:8000/api/health
docker compose up -d db                          # db only, for local dev and tests
docker compose --profile remote up -d --build    # + mcp and edge: test the public surface at http://127.0.0.1:8080
docker compose --profile public up -d --build    # + cloudflared: the laptop, online at https://myfilaments.dev
uv run --env-file .env backend/manage.py runserver   # dev server with autoreload (needs db up)
uv run --env-file .env backend/manage.py tailwind runserver   # same, plus rebuild the CSS on save (web UI work)
uv run --env-file .env backend/manage.py tailwind build       # build ui/build/css/tailwind.css once (gitignored; the image builds its own)
uv run --env-file .env backend/manage.py migrate
uv run --env-file .env pytest                    # tests run against the Compose Postgres (needs db up)
docker compose exec web python manage.py createsuperuser      # your account (OAuth sign-in, admin)
docker compose exec web python manage.py setup_oauth_clients  # Claude + MCP clients; prints secrets once (--rotate for new)
uv run ruff check . && uv run ruff format .      # lint + format
uv run --env-file .env python -m filaments_mcp   # MCP server over stdio (needs the API up); normally launched by a client
claude mcp add filaments -- uv run --directory "$PWD" --env-file "$PWD/.env" python -m filaments_mcp   # register with Claude Code
```

Logs: console always; in Compose also `logs/django.log` (gitignored).

**Backups** (`docs/backups.md`): host bash scripts, not containers. On the Windows server they run in WSL Ubuntu (Docker Desktop WSL integration on), started nightly by a Windows Task Scheduler task; on a Linux host, by cron (`ops/filaments.cron`). They need `rclone` and `age` in that shell and read `.env` literally (never sourced; an exported variable wins). `BACKUP_RCLONE_REMOTE`, `BACKUP_AGE_RECIPIENT` (public key; the private key is never kept on the server), `BACKUP_KEEP_DAYS` (default 35, must be > 30), `BACKUP_LOCAL_KEEP_DAYS` (7), optional `BACKUP_HEALTHCHECK_URL`. Encrypted copies go to `backups/` (gitignored), the log to `logs/backup.log`.

```bash
ops/backup.sh                                             # dump → verify → encrypt → upload → prune
ops/restore.sh -i key.txt [name] [--keep]                 # restore drill into a throwaway container
ops/restore.sh -i key.txt --into-compose-db               # real recovery (asks for confirmation)
docker compose exec web python manage.py purge_deleted_filaments [--dry-run]   # hard-delete >30-day soft deletes
docker compose exec web python manage.py merge_close_tags [--apply]          # list (merge) tags that are spelling variants
```

If another Postgres already holds port 5432 on the host, set `POSTGRES_PORT` in `.env` to a free port (e.g. 5433); Compose publishes the db on that port and `web` still uses 5432 internally.

`FILAMENTS_TIMEZONE` (IANA name, e.g. `America/Chicago`; default `UTC`) sets Django's `TIME_ZONE`. Timestamps are stored in UTC; the home zone decides what a calendar day means for date filters. An unknown name stops startup.

`FILAMENTS_API_TOKEN` (required, 32+ characters) is the bearer token for every API route except `/api/health`; generate it with `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`. `FILAMENTS_PUBLIC_URL` (default `http://127.0.0.1:8000`) is the OAuth issuer: the public base URL Claude signs in to (the tunnel URL in step 9). OAuth endpoints: `/.well-known/oauth-authorization-server`, `/o/{authorize,token,revoke_token,introspect}/`, login at `/accounts/login/`. OAuth tokens never work on `/api/`.

**Remote access** (`docs/remote-access.md`): `python -m filaments_mcp --http` needs `FILAMENTS_PUBLIC_URL` (`https://`; plain http only with `FILAMENTS_ALLOW_INSECURE_PUBLIC_URL=true`, never on the laptop) and `FILAMENTS_INTROSPECTION_CLIENT_ID`/`_SECRET` (`FILAMENTS_INTROSPECTION_URL` defaults to `http://web:8000/o/introspect/`). Every MCP request is checked by introspection (scope `notes`, `aud` = `<public>/mcp`, no cache). `edge/Caddyfile` is the firewall: changing it changes what the internet can reach, so curl-test blocked paths (`/api/`, `/admin/`, `/o/introspect/` → 404) after any edit. Caddy reads it only at start: `docker compose restart edge` after an edit (`up -d --build` doesn't restart it). The web UI is public only at `/`, `/filaments/<id>` (and its `/edit`, `/delete`, `/original`), `/upload` (bodies over 20 MB refused by Caddy with 413; the app's own limit is 5 MB), `/guide`, `/graph` (and its form paths `/graph/themes`, `/graph/tags`) and `/static/{css,fonts,vendor,js}/`; every UI page needs a session (`ui.views.HtmxLoginRequiredMixin`, which also sends signed-out HTMX GETs to the login page and answers signed-out saves and deletes with 401), and a direct sign-in lands on `/`. The tunnel token is `CLOUDFLARE_TUNNEL_TOKEN`.

**Always on** (`docs/always-on.md`): the Windows server PC never sleeps and stays signed in (locked), because Docker Desktop only runs inside a signed-in session; after update restarts Windows signs back in by itself. Docker Desktop starts at sign-in and `restart: unless-stopped` brings the stack back, so `docker compose down`/`stop` keeps it down across restarts (start it again with `--profile public up -d`). An external uptime monitor checks `https://myfilaments.dev/.well-known/oauth-protected-resource/mcp` (public, no login, answered by `mcp`); keep that path public.

`/api/docs` and `/api/openapi.json` exist only when `DJANGO_DEBUG` is on. Tests use a fixed token from `backend/tests/conftest.py`, whose `client` fixture sends it (`anon_client` doesn't).

The MCP server reads `FILAMENTS_API_TOKEN` and `FILAMENTS_API_URL` (default `http://127.0.0.1:8000/api`). It speaks stdio, so stdout is the protocol: log to stderr only, never `print()`.

`pytest` runs `backend/tests` (needs the db; includes an MCP end-to-end test against `live_server`), `mcp_server/tests` and `schemas/tests` (no database).

If a request conflicts with these docs, point out the conflict before writing code. Each planning doc has a **Deferred Decisions** section — don't silently decide those; raise them.

## What Filaments v2 is

A single-user, private notes store filled by dictating to Claude in the Claude app. Claude turns speech into a note (title, Markdown body, tags) and saves it through a remote MCP server. The backend is just storage and search — **no server-side AI**.

```
Claude (dictation, phone) → custom connector, HTTPS + OAuth → Cloudflare Tunnel
  → MCP server (FastMCP 4, Streamable HTTP) → service token → Django Ninja API (localhost) → Postgres
```

## Stack (decided)

- Python only for backend and MCP server
- Django 5.2 LTS + Django Ninja, PostgreSQL with `django.contrib.postgres` full-text search
- MCP server: FastMCP 4 (gofastmcp.com), built on the official MCP SDK (`fastmcp>=4.2,<5`; the official SDK's own copy is now called `MCPServer`), Streamable HTTP; stdio entry point for local dev only
- Auth: django-oauth-toolkit (Claude → MCP), service bearer token from `.env` (MCP → API), Django session login (web UI)
- Phase 2 UI: Django templates + HTMX (vendored, no CDN) + Tailwind v4 (standalone CLI via `django-tailwind-cli`, no Node); static files served by WhiteNoise; hand-written JS only where HTMX can't do it (`ui/static/js/`: `editor.js`, `pane.js`, `guide.js`, `graph.js`), no framework
- Graph layout (step 20): networkx `spring_layout` (needs numpy), backend only
- Docker Compose services: `web`, `db`, `mcp`, `cloudflared`; runs on a home Windows 11 PC (Docker Desktop; host scripts in WSL Ubuntu)
- Tests: pytest-django

## Hard rules (from the non-goals)

Do **not** add: embeddings/pgvector, auto-linking between notes, server-side LLM calls, transcription, Celery, Redis, S3, multi-user accounts, sharing, a frontend JS framework, Node tooling, or a rich-text editor. Suggest them only if asked.

## Domain rules

- **Filament:** UUID id, `title`, `body` (Markdown), `tags` (M2M), `source` (`"claude"` | `"web"` | `"upload"`), `search_vector`, `created_at`, `updated_at`, `deleted_at`.
- **Upload** (step 19): web only (never the API or MCP). One Markdown (any UTF-8 text) or PDF file, kind decided by content; ≤5 MB, PDFs ≤10 pages, body ≤200,000 characters (keeps `search_vector` under Postgres's 1 MB `tsvector` limit). Refused: other types, non-UTF-8, PDFs needing a password, PDFs with no text (no OCR). The filament, tags and `Original` (one-to-one, bytes kept exactly, never changed by edits, deleted with the filament by the purge) are written in one transaction. The original is only ever served as a download (`attachment`, `nosniff`); list reads defer its bytes (`queries.with_original`).
- **Tag:** unique `name`, lowercase, hyphenated. Normalize server-side on every write: trim → strip accents (Latin letters only) → lowercase → each run of non-letters/digits (spaces, punctuation, `_`) to one `-` → trim `-` → dedupe → get-or-create. Empty or >50-character tags are rejected, not fixed. Max 8 tags per filament, counted after dedupe. Rules live in `schemas/tags.py`. **Close tags** (step 18): a new tag that's a spelling variant of an existing one (`schemas.tags.is_close`: hyphens, singular/plural, a missing/extra/swapped letter at 7+ characters; never a changed letter or containment) is refused (`services.CloseTag` → 422 on `tags`, or the web editor's field error); the existing tag always wins and tags the filament already has are never refused. `services.merge_tags` (route `POST /api/tags/merge`, MCP `merge_tags`) moves notes between tags; the kept tag keeps its theme, or takes the merged tag's.
- **Theme** (step 20): a named group of tags (`Theme`: name ≤40, unique ignoring case; `slot` 0–11 = its colour, the lowest free one, never changed; ≤12 themes; deleted when its last tag leaves). `Tag.theme` (nullable) and `Tag.loose` (no theme on purpose: a kind of note, e.g. `journal`). `FilamentOut.unthemed_tags` = tags with neither; the MCP save replies add "No theme yet: …" and Claude calls `set_tag_theme` without asking. Since step 21 Claude also re-tidies after every save, without asking: moving themed or loose tags and `rename_theme` (non-destructive) included. Theme edits aren't version-checked (last write wins). Nothing links note to note.
- **Soft delete:** default manager excludes `deleted_at IS NOT NULL`. A management command (run by the nightly backup task) hard-deletes rows soft-deleted >30 days ago.
- **Search:** `search_vector` weights title A, body B, GIN index. Keyword search (`q`, websearch syntax) appends tag names to that vector at query time (`filaments/queries.py`), so it does not use the GIN index. Order by rank when `q` is present, else `created_at` desc. `tags` filter means *all* must match.
- Filament + tag writes happen in a single transaction (with the dictation, when one is sent).
- **Dictation:** the user's words exactly as received, one per capture or addition; never trimmed, edited or searched; added only through the API (web edits never add one); deleted only with its filament. An update with `dictation` must also send `body`.
- **Writing guide:** one row; the rules Claude writes by. Its default text is `filaments/default_guide.py` (migration 0003 seeded it from its own frozen copy). Changes are version-checked like web edits, so Claude and the web UI never overwrite each other.

## Architecture conventions

- **Build for voice mode later.** Capture uses dictation today because voice mode can't call custom connector tools yet (tested 2026-11-19). Design as if it will: tool descriptions and results should work when spoken (short, plain-language confirmations and errors), and nothing should require the user to see a screen to complete a capture or search.

- **Shared Pydantic schemas** live in one `schemas` package, imported by both Ninja endpoints and MCP tools. Never duplicate a request/response shape between the two. MCP tool parameters are plain types (so FastMCP's own validation can't produce unspeakable errors) with descriptions read from the shared models; each tool validates by building the shared model.
- **The MCP server is a thin client** over the HTTP API. It never touches the database or Django ORM directly. Business logic belongs in Django.
- MCP tools map one-to-one onto API routes (see `docs/backend-planning-doc.md` → API Design).
- The API is never exposed through the tunnel. Only the MCP server and OAuth endpoints are public; `/api/health` is the one unauthenticated API route.
- Errors: Ninja default `{"detail": ...}`. 422s carry field-level detail so Claude can retry. The MCP layer translates API errors into readable messages (e.g. "Tag limit is 8; got 10"). 500s return a generic message; tracebacks go to the log only.

## Secrets

Secrets live in `.env` (gitignored). Any new key must also be added to `.env.example`. Never commit real tokens.

## Workflow

- This repo uses **OpenSpec** (`openspec/`, `/opsx:*` commands). For non-trivial features, propose a change (`/opsx:propose`) before implementing, then `/opsx:apply`.
- **After finishing `/opsx:apply`, run one round of `/code-review`** on the change. Verify each finding (reproduce it where possible), implement the fixes for the real ones with tests, and update the change's spec/design if a fix changes behavior. Report findings that turned out to be false alarms rather than silently dropping them. One round only — don't re-review the fixes unless asked. Then wait for "commit and push" before archiving.
- Prioritize tests for the API endpoints and search filters — those are what Claude relies on.
- Keep the Commands section above current when a step adds a service, env var or command.
