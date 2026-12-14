# Backend Planning Doc: Filaments v2
_Generated 2026-11-19_

## Project Context
A private notes repository filled by dictating to Claude in the Claude app. Claude turns speech into a note with a title, Markdown body, and tags, and saves it through a remote MCP server. Claude later finds notes by searching tags and keywords. A web UI for browsing and editing follows in Phase 2.

- **Consumers:** the MCP server (Phase 1) and the Django web UI (Phase 2). Single user.
- **New project**, replacing the Filaments v1 plan (see `PRD.md`).
- **No deadline.** The MVP is voice capture end to end, remote from day one.

## Tech Stack
- **Language:** Python
- **Framework:** Django 5.2 LTS + Django Ninja
- **Database:** PostgreSQL, using Django's ORM and `django.contrib.postgres` full-text search
- **MCP server:** FastMCP 4 (gofastmcp.com), built on the official MCP SDK (pinned `<5`), Streamable HTTP transport, with a stdio entry point for local development only
- **Auth library:** django-oauth-toolkit (OAuth authorization server)
- **Shared schemas:** Pydantic models in a `schemas` package, imported by both the Ninja API and the MCP tools
- **Hosting:** home Windows 11 PC, Docker Desktop (host scripts in WSL Ubuntu), Docker Compose (`web`, `db`, `mcp`, `cloudflared`)
- **Exposure:** Cloudflare Tunnel at `https://myfilaments.dev` (no open ports on the home network). The tunnel reaches only an `edge` proxy (Caddy) whose allowlist in `edge/Caddyfile` passes `/mcp` and the sign-in/OAuth endpoints; everything else, including `/api/`, `/admin/` and `/o/introspect/`, is a 404. Setup: `docs/remote-access.md`

## Data Model
### Entities
- **Filament**
  - `id` — UUID primary key
  - `title` — text
  - `body` — Markdown text
  - `source` — `"claude"`, `"web"` or `"upload"` (step 19)
  - `search_vector` — tsvector over title (weight A) and body (weight B), `english` text-search config, with a GIN index. A Postgres generated column (Django `GeneratedField`), so it stays current on every write, including bulk updates. Tags are not part of it
  - `created_at`, `updated_at`
  - `deleted_at` — nullable; set on soft delete
- **Tag**
  - `id` — auto-increment primary key
  - `name` — unique, lowercase, hyphenated
  - `theme` — nullable foreign key to Theme (step 20; set to null if the theme is deleted)
  - `loose` — true when the tag deliberately has no theme (it names a kind of note, e.g. `journal`); a loose tag has no theme
- **Theme** (step 20) — a named group of tags, kept by Claude and the user
  - `name` — 1–40 characters, unique ignoring case, kept as written
  - `slot` — colour slot 0–11, unique; the lowest free one, chosen once at creation
  - At most 12; deleted when its last tag leaves it
- **Dictation** (step 17) — the user's words exactly as Claude received them, for one capture or addition
  - `id` — UUID primary key
  - `filament` — foreign key, deleted with the filament (the purge)
  - `text` — never trimmed or edited, up to 20,000 characters; not part of any search
  - `created_at`
- **Original** (step 19) — the file an `"upload"` filament was made from, kept exactly as received
  - `filament` — one-to-one primary key, deleted with the filament (the purge)
  - `filename` (≤255, cleaned), `kind` (`markdown` or `pdf`), `size`
  - `data` — the bytes (`bytea`, ≤5 MB), so `pg_dump` backs it up; read only by the download view
  - `created_at`
- **WritingGuide** (step 17) — the one guide Claude follows; a single row (`id` 1)
  - `text` — Markdown, up to 4,000 characters, seeded from `filaments/default_guide.py`
  - `updated_at` — the version: a save based on an older one is refused (409)

### Relationships
- Filament ↔ Tag: many-to-many (≤8 tags per filament)
- Theme → Tag: one-to-many (a tag is in at most one theme)
- Filament → Dictation: one-to-many, oldest first
- Filament → Original: at most one, only for uploads

### Notes
- **Soft delete:** the default manager excludes rows with `deleted_at` set. A management command hard-deletes filaments soft-deleted more than 30 days ago; the nightly backup task runs it.
- **Tag normalization** happens server-side on every write: trim, strip accents from Latin letters, lowercase, each run of non-letters/digits (spaces, punctuation, `_`) → one hyphen, trim hyphens, dedupe, then get-or-create. Empty or over-long tags are rejected rather than fixed; the 8-tag limit counts tags after dedupe. Implemented in `schemas/tags.py`.
- **Close tags** (step 18): a write that would create a tag close to an existing one (same word apart from hyphens, singular/plural of the end, or a missing, extra or swapped letter in tags of 7+ characters; never a changed letter or one tag inside another) is refused with a 422 on `tags` naming the existing tag. Tags the filament already has are never refused. The matcher is `schemas.tags.is_close`; the check is in `services._tags_for`, so the API and the web editor both apply it. `merge_close_tags` (management command) merged the pairs that existed before.
- **Uploads** (step 19) come only from the web UI (`/upload`), never the API: `filaments/uploads.py` reads the file (kind by content; Markdown front matter and a leading `# Heading` become title and tag hints; PDF text extracted with pypdf, no OCR) and `services.create_upload` stores the filament, tags and original in one transaction. The body is capped at 200,000 characters so `search_vector` stays under Postgres's 1 MB `tsvector` limit. `FilamentOut.original_filename` names the file (null otherwise); the API never serves the bytes.
- **Themes** (step 20): `FilamentOut.unthemed_tags` lists a filament's tags with no theme that aren't loose; the MCP save replies turn it into "No theme yet: …", and Claude themes those tags without asking. Since step 21 the MCP instructions also have Claude re-tidy the themes after every `create_filament`/`update_filament` (move themed or loose tags, rename themes) without asking; `rename_theme` is non-destructive and idempotent like `set_tag_theme`. `merge_tags` still needs a yes. `services.assign_theme` / `rename_theme`; `merge_tags` keeps the target's theme (or takes the merged tag's). `queries.tag_graph` gives the `/graph` nodes and edges (pairs of tags sharing a live filament, weighted shared / √(count_a × count_b)). Theme edits are last-write-wins, not version-checked.
- **No versioning or edit history.** The original dictations are a record of what the user said, not a history of the note.

## API Design
REST with Django Ninja, all routes under `/api/`, no version prefix (single client).

| Method | Route | Purpose |
|--------|-------|---------|
| POST | `/api/filaments` | Create a filament with title, body, tags and optional `dictation` |
| GET | `/api/filaments` | List newest first; filters: `q` (full-text), `tags` (all must match), `date_from`, `date_to`, `limit`, `offset` |
| GET | `/api/filaments/{id}` | Get one filament (with `original_filename` for an upload) |
| PATCH | `/api/filaments/{id}` | Update title, body, and/or tags; a `dictation` (with a body) is added as the newest |
| DELETE | `/api/filaments/{id}` | Soft delete |
| GET | `/api/tags` | All tags with usage counts, theme and loose |
| POST | `/api/tags/merge` | Move every note from `from_tag` to `into_tag` and delete `from_tag` |
| POST | `/api/themes/assign` | Put `tags` in `theme` (made if new), or mark them `loose`; 404 for an unknown tag, 422 at 12 themes |
| POST | `/api/themes/rename` | Rename a theme; 404 unknown, 422 if the name is taken |
| GET | `/api/guide` | The writing guide: text and version |
| PUT | `/api/guide` | Replace the guide; 409 if the version is stale |
| GET | `/api/dictations` | Recent dictations with their notes, newest first (`limit` 1–20, `offset`) |
| GET | `/api/health` | Health check (unauthenticated) |

**MCP tools map one-to-one onto these routes:** `create_filament`, `search_filaments` (no query lists newest first), `get_filament`, `update_filament`, `delete_filament`, `list_tags`, `merge_tags`, `set_tag_theme`, `rename_theme`, `get_writing_guide`, `update_writing_guide`, `list_dictations`. Listing and searching were merged into one tool in step 7, since both used `GET /api/filaments`.

- **No real-time** features (no websockets or SSE).
- **OpenAPI docs** are auto-generated by Ninja at `/api/docs` (schema at `/api/openapi.json`), served only when `DJANGO_DEBUG` is on (local development). Ninja doesn't put them behind the service token, so the laptop deployment turns them off.

## Error Handling
- **Shape:** Ninja's default `{"detail": "..."}` with standard HTTP status codes (400, 401, 404, 422, 500).
- **Validation errors (422):** field-level detail, so Claude can see exactly what was wrong with a tool call and retry.
- **Voice-ready responses:** tool results and errors should make sense if Claude reads them aloud in voice mode later: short, plain language, no raw IDs or JSON dumps as the main message.
- **MCP layer:** the MCP server turns API errors into readable tool errors (e.g. "Tag limit is 8; got 10") rather than raw HTTP responses.
- **Unexpected errors:** return a generic 500 message; the full traceback goes to the log only.

## Auth & Authorization
- **Claude → MCP server:** OAuth, with django-oauth-toolkit 3.4 as the authorization server (RFC 8414 metadata, PKCE S256, RFC 8707 resource binding). Claude is a **pre-registered client** ("Use your own OAuth client" in claude.ai), created with `manage.py setup_oauth_clients`; Dynamic Client Registration and CIMD are off. Access tokens last 1 hour, refresh tokens 90 days and rotate on use. The MCP server validates every access token by **introspection** (`/o/introspect/`, RFC 7662, restricted to its own client) and requires the `notes` scope and its own URL in `aud`. Signing in uses Ross's Django account at `/accounts/login/`.
- **MCP server → API:** a service bearer token (`FILAMENTS_API_TOKEN` in `.env`, at least 32 characters), checked by a small custom Ninja auth class applied to the whole API; only `/api/health` opts out. The MCP server is the token's only holder: the web UI calls the service and query modules in-process. The API listens on the Docker network and localhost only; it is never exposed through the tunnel.
- **Web UI (Phase 2):** Django session login.
- **Roles, permissions, multi-tenancy:** none — single user.
- **Public routes:** `/api/health` and the OAuth endpoints only.

## Business Logic & Edge Cases
- **Most complex piece:** the OAuth flow for Claude's custom connectors.
- **Transactions:** creating or updating a filament and its tags runs in one database transaction.
- **Background jobs:** none, apart from the nightly cron jobs for the soft-delete sweep and backups.
- **External dependencies:** Cloudflare Tunnel only. If the tunnel or the laptop is down, capture fails and Claude reports the tool error.
- **Rate limiting:** none at the app level, with one exception: the login page locks an IP address out for 5 minutes after 10 failed sign-ins (`accounts/throttle.py`). OAuth guards the MCP server and Cloudflare sits in front.

## Performance & Scalability
- **Load:** one user, low volume.
- **Caching:** none.
- **Files and uploads:** Markdown and PDF uploads from the web UI only (step 19): ≤5 MB a file (the edge refuses bodies over 20 MB, so realistic oversized files still get Django's readable message), PDFs ≤10 pages, ≤200,000 characters of text. Files are stored in Postgres, so backups, restores and the purge cover them unchanged; feed, API and MCP reads defer the bytes.
- **Search:** Postgres full-text search on `search_vector` (title weighted above body, `english` config), filtered by tags and date range, ordered by rank when `q` is present and by `created_at` otherwise. Keyword search (`q`) also matches tag names, so a note tagged `music` is found by "music" even if its text never says it. `q` is parsed with `websearch_to_tsquery('english', …)`: words are ANDed, and `"quoted phrases"`, `-exclusions` and `or` work. Tag names are appended to the stored vector at query time (weight A), so a query can match words split across tags and text; this skips the GIN index, which is fine at personal scale. Date filters are whole days in the home timezone (`FILAMENTS_TIMEZONE`), and API timestamps are returned in that timezone with their offset. Queries must use the same `english` config as the column.

## Config & Environment
- **Secrets:** a `.env` file on the laptop, read by Django and the MCP server, excluded from Git. A committed `.env.example` lists the required keys.
- **Environments:** local development and the laptop deployment.
- **Feature flags:** none.

## Observability & Quality
- **Logging:** Django's standard logging, written to a file on the laptop.
- **Error tracking:** none (no Sentry).
- **Health check:** `GET /api/health`.
- **Testing:** pytest-django integration tests on the API endpoints and on search (full-text plus tag and date filters), since those are what Claude relies on.
- **Backups:** nightly `pg_dump` (custom format, checked with `pg_restore --list`), encrypted with age to a public key and copied by rclone to a personal cloud drive; 35 days kept there, 7 on the laptop. The private key lives in a password manager, never on the laptop. A nightly Windows Task Scheduler task runs `ops/backup.sh` in WSL Ubuntu, then the soft-delete purge only if the backup succeeded. `ops/restore.sh` restores into a throwaway container to prove a backup works (runbook: `docs/backups.md`).
- **Compliance:** none formal; all data stays on owned hardware.

## Deferred Decisions
- None open. (Settled in step 10: backups go to a cloud drive through rclone, encrypted with age.)

## References
- `PRD.md` — Filaments v2
- `frontend-planning-doc.md` — Filaments v2 web UI
- Anthropic: custom connectors (remote MCP servers) — https://support.claude.com/en/articles/11175166-about-custom-connectors-remote-mcp-servers
- Capture uses dictation in a normal Claude chat for now; voice mode could not call custom connector tools when tested (2026-11-19). The design targets voice mode later.
- Anthropic: voice mode — https://support.claude.com/en/articles/11101966-use-voice-mode
