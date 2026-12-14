# Filaments v2 — Project Requirements Document

> **Type:** Personal
> **Status:** Done
> **Last Updated:** 2026-12-13
> **Supersedes:** Filaments v1 plan (iOS app + server-side AI pipeline)

---

## Problem Statement

Thoughts come up throughout the day, and capturing them is slow (typing) or scattered across apps. Filaments v2 is a private notes repository I fill by dictating to Claude in the Claude app (speech-to-text into a normal chat). Claude turns what I say into a clean note with a title and tags and saves it through a Python MCP server. Later, Claude finds notes again by searching tags and keywords, and I can browse and edit them in a private web UI.

Filaments v1 planned a custom iOS app and an in-house AI pipeline. In v2, Claude handles capture and organization, so the backend is just storage and search.

---

## Goals & Non-Goals

### Goals
- Speak a note to Claude and have it saved, with a title and tags, in one step
- Ask Claude to find past notes; Claude searches by tags and keywords and answers from the results
- Own the data: single user, my Postgres database, my hardware
- Private web UI to browse, search, and edit notes
- Python-only backend and MCP server

### Non-Goals
- No multi-user accounts, sharing, or publishing
- No Siri capture, ever
- No native iOS app in v2
- No embeddings, vector search, or automatic linking between notes — Claude's tags and keyword search cover retrieval. The tag graph (step 20) only draws tags two notes already share; nothing links one note to another
- No in-house transcription or AI processing — Claude does this before calling the tools
- No Celery, Redis, or S3
- No image or audio attachments, and no OCR: only text documents (Markdown and PDF) can be uploaded, as notes (step 19)

---

## Feature List & Scope

### In Scope
- **Capture via Claude:** Claude reads the writing guide, cleans up the spoken text the way the guide says, writes a title, picks tags (reusing existing ones via `list_tags`), and calls `create_filament`, passing what the user said word for word as `dictation`
- **Keeping the user's voice** (step 17): the cleanup is light. It removes "um", filler "like", stutters and false starts and keeps the user's own wording. The rules live in one short **writing guide** stored in Filaments: Claude reads it before writing, changes it from chat only after the user confirms, and the user can edit it at `/guide`. Every dictated note keeps the user's **original dictation**, read-only and not searched, shown folded away as "What I said". On request, Claude runs a voice check: it compares notes with the originals and suggests guide changes for the user to approve
- **Tags:** lowercase, hyphenated (punctuation and accents normalized away), ≤8 per filament. A new tag that's only a spelling variant of an existing one (singular/plural, hyphens, a missing, extra or swapped letter in longer tags) is refused in favour of the existing tag, which Claude then uses without asking (step 18)
- **Search:** Postgres full-text search on title and body (English stemming), where keywords also match tag names; filterable by tags and date range
- **MCP tools:**
  - `create_filament(title, body, tags, dictation?)`
  - `search_filaments(query?, tags?, date_from?, date_to?, limit?, offset?)` — no query lists newest first
  - `get_filament(id)`
  - `update_filament(id, title?, body?, tags?, dictation?)` — a dictation comes with the new body
  - `delete_filament(id)` — soft delete
  - `list_tags()` — all tags with usage counts
  - `merge_tags(from_tag, into_tag)` — move every note from one tag to another, after the user confirms
  - `set_tag_theme(tags, theme?)` — put tags in a theme, or mark them loose; Claude does this without asking (step 20; after every save since step 21)
  - `rename_theme(theme, new_name)` — rename a theme; without asking since step 21
  - `get_writing_guide()`, `update_writing_guide(text, version)` — the writing guide
  - `list_dictations(limit?, offset?)` — recent dictations beside their notes, for a voice check
- **Document upload** (step 19): on the web, upload a short Markdown or PDF file (≤5 MB, PDFs ≤10 pages). It becomes a note: the body is its text (front matter removed; PDF text extracted, no AI), the title and tags are filled in from front matter and checked by the user, and at least one tag is required. The original file is kept, read-only, and downloads from the note. Search, tags and the MCP tools treat it like any other note; `get_filament` says which file it came from
- **Themes and the tag graph** (step 20): Claude groups tags into named themes (each tag in one theme, or *loose* when it names a kind of note such as `journal`). A save that adds a tag with no theme says so, and Claude themes it without asking; since step 21 Claude also re-tidies the themes (moves tags, renames themes) after every save, without asking. The web UI draws the tags as a graph at `/graph`, coloured and labelled by theme, and in the home page's detail pane whenever no filament is open (step 21)
- **Web UI:** see `frontend-planning-doc.md`
- **Backups:** automated nightly `pg_dump` to a location off the laptop

### Out of Scope
- An "Ask AI" endpoint with server-side LLM calls — Claude answers questions by calling the tools
- Collaboration, comments, sharing links
- Rich-text editor (Markdown only)

---

## v1 Scope / Phasing

### Phase 1 (MVP) — Voice Capture, Remote from Day One
Dictation happens on the phone and custom connectors are remote MCP servers, so remote access is part of the MVP.
- Django + Postgres on the home laptop via Docker Compose
- Django Ninja API
- Python MCP server over Streamable HTTP, exposed over HTTPS through Cloudflare Tunnel
- OAuth (django-oauth-toolkit) so the server can be added as a custom connector in claude.ai and used from the Claude app on the phone
- All MCP tools above
- A stdio entry point for the same MCP server, used only as a local dev harness
- Nightly backups

### Phase 2 — Web UI
- Web UI with Django templates, HTMX, and Tailwind (see `frontend-planning-doc.md`), behind Django login

### Future Phases
- Keeping the user's voice: original dictations and the writing guide (built in step 17)
- Document upload: Markdown and PDF files as notes (built in step 19)
- Voice mode capture, once it supports custom connector tools (no backend changes expected)
- iOS Share Extension
- Export all filaments to Markdown
- Move from laptop to Railway or a VPS if needed

---

## Tech Stack & Architecture Notes

| Layer       | Technology |
|-------------|------------|
| Frontend    | Django templates + HTMX, Tailwind CSS (standalone CLI), Markdown rendering — see `frontend-planning-doc.md` |
| Backend     | Django 5.2 LTS + Django Ninja (Pydantic schemas, auto OpenAPI docs) |
| Database    | PostgreSQL with built-in full-text search |
| MCP server  | Python, FastMCP 4 (gofastmcp.com), built on the official MCP SDK |
| Auth        | OAuth via django-oauth-toolkit (Claude → MCP server); service bearer token (MCP server → API); Django session login (web UI) |
| Hosting     | Home Windows 11 PC as server (Docker Desktop; host scripts in WSL Ubuntu), exposed via Cloudflare Tunnel |
| Other       | Docker Compose, Git |

**Architecture (Phase 1):**

```
You ──dictate──> Claude app chat (phone)
                 │  Claude writes title, body, tags
                 └─ custom connector ── HTTPS + OAuth ──> Cloudflare Tunnel
                                                            └─ MCP server (Streamable HTTP, laptop)
                                                                 └─ service token ──> Django Ninja API (laptop, localhost)
                                                                                        └─ PostgreSQL
```

See `backend-planning-doc.md` for the full backend design.

**Data model:**
- `Filament`: id (UUID), title, body (Markdown), tags (M2M → Tag), source (`"claude"`, `"web"`, `"upload"`), search_vector (generated column, `english` config), created_at, updated_at, deleted_at (soft-delete tombstone)
- `Tag`: id, name (unique, lowercase, hyphenated)
- `Original`: the uploaded file of an `"upload"` filament (one per filament; filename, kind `markdown`/`pdf`, size, bytes in Postgres)

**Dropped from v1:** React Native/Expo app, Whisper transcription, server-side Claude extraction (summary, key ideas, action items), embeddings and pgvector, auto-linking and `FilamentLink`, Celery + Redis, S3, the `/process` endpoint and `pipeline_attempts` recovery, Sign in with Google.

**Notes:**
- The MCP server is a thin client over the API. The web UI doesn't use the HTTP API: its Django views call the same service and query modules in-process.
- Request and response schemas are shared Pydantic models (e.g. a `schemas` package). The Ninja endpoints and the MCP tools both import them, so Claude's tool inputs and the API validate against the same definition.
- Why Ninja over DRF: the API is small and single-client, Pydantic schemas are shared with the MCP SDK, and function-based endpoints mean less boilerplate. Trade-off accepted: smaller ecosystem than DRF and no browsable API (Swagger docs instead).
- The 30-day soft-delete sweep runs as a Django management command, started by the nightly backup task (Windows Task Scheduler → WSL).
- The server PC never sleeps and stays signed in (locked), so Docker Desktop and the nightly backup task keep running.

---

## Constraints

- **Timeline:** No fixed deadline
- **Team:** Solo
- **Budget / Infra:** Minimal — existing laptop, free Cloudflare Tunnel; a domain may be needed for the tunnel hostname
- **Other:** Python-only backend and MCP server

---

## Open Questions & Risks

| # | Question / Risk | Status |
|---|-----------------|--------|
| 1 | Voice mode could not call custom connector tools when tested (2026-11-19). Capture uses dictation (speech-to-text in a normal Claude chat) for now. Build as if voice mode will work later: tool responses must make sense read aloud. Retest voice mode periodically | Closed (2026-12-13): dictation is the capture path and passed Phase 1 acceptance; voice mode stays a Future item (retest from time to time) |
| 2 | OAuth is the most complex piece and is now in the MVP. Exact flow Claude's custom connectors expect (e.g. dynamic client registration) to be confirmed during build | Closed (2026-12-13): step 8 built the flow (RFC 8414 metadata, PKCE, a pre-registered client, introspection); Phase 1 acceptance proved it from the phone |
| 3 | Single laptop = single point of failure. Step 10: nightly age-encrypted backups to a cloud drive via rclone, with a restore drill (`docs/backups.md`). Closes once a restore of a laptop backup passes | Closed (2026-12-13): nightly encrypted off-site backups and the restore script are in place (step 10) |
| 4 | Capture only works while the laptop is on and online | Closed (2026-12-13): accepted; the server PC stays on (`docs/always-on.md`) and an uptime monitor reports outages. Moving to Railway or a VPS stays a Future item |
| 5 | Tag drift (near-duplicate tags) weakens search; mitigated by `list_tags` | Closed (2026-12-13): step 18 refuses near-duplicate tags and adds `merge_tags` |
| 6 | Attachments (images, audio) in or out of scope | Closed (2026-12-12): Markdown and PDF files can be uploaded as notes (step 19); images and audio stay out |
