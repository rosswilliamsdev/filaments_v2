# Tasks

Build order: Markdown end to end first (groups 1–7), then PDF (group 8), then edge and docs. No new environment variables, so `.env.example` doesn't change.

## 1. Dependencies and shapes

- [x] 1.1 Add `pyyaml` and `pypdf` as direct dependencies of `filaments-backend`; `uv sync`. Verify: `uv run python -c "import yaml, pypdf"`.
- [x] 1.2 `schemas/filaments.py`: `FilamentOut.source` becomes `Literal["claude", "web", "upload"]`; add `original_filename: str | None = None`. Verify: `schemas/tests` cases for an uploaded filament (`upload`, `lease.pdf`) and a Claude one (null), and that `FilamentOut` is still flat.

## 2. Storage

- [x] 2.1 `Filament.Source.UPLOAD`; a migration replacing the `source` check constraint to allow `upload`. Verify: storage tests for `upload` stored and `email` rejected.
- [x] 2.2 `Original` model (one-to-one primary key to `Filament`, `CASCADE`, `filename` ≤255, `kind` check `markdown`/`pdf`, `size`, `data` `BinaryField`, `created_at`) and its migration. Verify: tests for a second original rejected, an unknown kind rejected, and `purge_deleted_filaments` removing the original of a filament soft-deleted 31 days ago.

## 3. Reading Markdown (`filaments/uploads.py`)

- [x] 3.1 `read_upload(name, raw)` → `Document` or `UploadRefused(message)`: kind by content (`%PDF-` → PDF for group 8; UTF-8 with an optional BOM and no NUL → Markdown; else "Upload a Markdown or PDF file."), the 5 MB check, and filename cleanup (last path part, no control characters, ≤255). Verify: pure unit tests (no db) for a PNG named `.md`, a Latin-1 file, a BOM file, `../../etc/notes.md` → `notes.md`, and `todo.txt` accepted.
- [x] 3.2 Front matter and title: `yaml.safe_load` on a leading `---` … `---`/`...` block; a mapping gives `title`/`tags` hints and is removed from the body; anything else stays in the body. A leading `# Heading` is the title hint when there's no front matter title, and is removed only when used; else the filename without its extension. Hints are cut to 200 characters. Tags come from a YAML list or a comma string. Verify: tests for each spec scenario (front matter, broken front matter kept, heading as title, filename as title, only front matter → "This file has no text.").
- [x] 3.3 Body cap: refuse a body over 200,000 characters with the spec message. Verify: a unit test at 200,000 (accepted) and 200,001 (refused), and a db test that a 200,000-character English body saves (the `search_vector` builds).

## 4. Service

- [x] 4.1 `services.create_upload(*, title, tags, document)` (atomic): validate through `FilamentCreate`, call `create_filament(..., source=UPLOAD)`, store the `Original`. Verify: tests for a Markdown upload stored with its original; a `CloseTag` leaving no filament, tag or original; and `update_filament`/`save_web_edit` on an uploaded note keeping its source and original bytes.

## 5. Upload page

- [x] 5.1 `UploadView` at `/upload` (`HtmxLoginRequiredMixin`): GET renders the form (template like `/guide`'s page). POST without `step=read` reads the file, checks at least one tag ("Add at least one tag."), uses the title hint when the title is blank, calls `create_upload`, and answers `303` to `/filaments/<id>`. A refusal re-renders with status 422, the message beside its field, the typed title and tags kept, and "Choose the file again." Verify: `backend/tests/test_web_upload.py` covering every `document-upload` scenario reachable without PDFs (success and redirect, no tags, nine tags, near-duplicate tag, too large, wrong type, not UTF-8, empty title uses the hint, signed out → login with `next=/upload`, CSRF required).
- [x] 5.2 Prefill: the file input posts `step=read` with HTMX (`hx-encoding="multipart/form-data"`); the response swaps in the title and tags fields filled from the hints, keeping fields the user already filled. Hint tags close to an existing tag become that tag (`schemas.tags.is_close`). Nothing is saved. Verify: tests that a read stores nothing, front matter fills both fields, `dreams` becomes `dream`, and typed values aren't overwritten.
- [x] 5.3 Header: an "Upload" link to `/upload` beside "Writing guide", with 44px targets below 768px. Verify: the shell test checks the link; check by hand at 375px.

## 6. Original file in the pane and download

- [x] 6.1 `FilamentOriginalView` at `/filaments/<id>/original` (session required): the bytes as an attachment with the filename (`filename*`), the right `Content-Type`, `nosniff`, `Cache-Control: private, no-store`; 404 for no original, a soft-deleted filament, or an unknown id. Verify: tests for each spec scenario, including byte-for-byte equality and the original unchanged after a body edit.
- [x] 6.2 Detail pane: an "Original file" link (`download` attribute) with the filename and a human size, only for uploads. Feed and pane queries use `select_related("original")` with `data` deferred. Verify: pane tests (link present for an upload, absent for a Claude note) and a test that the feed query doesn't load `data` (for example `assertNumQueries`, plus checking the deferred field).

## 7. API and MCP

- [x] 7.1 API: `GET /api/filaments/{id}` and list/search fill `original_filename` (`select_related("original")`, `data` deferred). Verify: API tests for get (upload and Claude note) and a search result list mixing both.
- [x] 7.2 MCP: `formatting.full_filament` adds `Uploaded from <filename>.` after the summary line when `original_filename` is set. Verify: `mcp_server/tests` for the line present and absent; the tool list is still ten.

## 8. PDF

- [x] 8.1 Spike on real PDFs: done without the user's files (they asked for the rules to be written directly). Rules chosen for common layouts (blank lines, sentence ends, short lines, form fields, hyphenation) and recorded in `design.md` decision 3; the desktop check by hand (10.2) tries real PDFs.
- [x] 8.2 Test PDFs: `backend/tests/pdf_fixtures.make_pdf` builds them in memory with pypdf (text pages, a page with no text, encrypted), and a corrupt one is just bytes starting with `%PDF-`. No binary files are committed and no network is needed. Verify: the refusal tests in `test_uploads_pdf.py`.
- [x] 8.3 PDF reading in `read_upload`: refuse encrypted, over 10 pages, unreadable (broad `except`, logged) and empty text with the spec messages; join lines into paragraphs; escape line-start Markdown characters; the title hint comes from the filename. Verify: unit tests for each fixture and the "1. The tenant pays…" scenario rendering as text (through `ui/markdown.py`).
- [x] 8.4 PDF through the page: upload the one-page fixture, then search for "deposit" in the feed and through `GET /api/filaments?q=deposit`. Verify: web and API tests.

## 9. Edge

- [x] 9.1 `edge/Caddyfile`: add `/upload` (exact) to `@webui`; a `/upload` matcher with `request_body { max_size 20MB }` (6MB before the code review); name `/filaments/<id>/original` in the comment. Verify: the edge tests (or the curl checks in the deploy step) for `/upload` → 302 to login, `/upload/x` → 404, a 25 MB POST → 413, and `/api/`, `/admin/`, `/o/introspect/` still 404.

## 10. Docs

- [x] 10.1 Update the docs. Verify: proofread.
  - `docs/PRD.md`: the non-goal line (PDF/Markdown upload in, images/audio out), open question #6 closed, the in-scope list (upload), `source` values.
  - `docs/backend-planning-doc.md`: "Files and uploads", the data model (`Original`, `source`), `FilamentOut.original_filename`.
  - `docs/frontend-planning-doc.md`: the upload page; the step 15 "no web create" decision narrowed to "except uploads" (2026-12-12).
  - `docs/roadmap.md`: step 19 (`upload-documents`), "Attachments" removed from Future, and the checks by hand (below).
  - `CLAUDE.md`: Project status (step 19), Domain rules (`source`, the original file, upload limits), Layout (`filaments/uploads.py`), Remote access (`/upload` public; Caddy restart).
- [x] 10.2 Roadmap checks by hand for step 19:
  - **deploy:** `docker compose --profile public up -d --build`, then `restart edge`, then curl `/upload` → 302, `/upload/x` → 404, a 25 MB POST → 413, and `/api/`, `/admin/`, `/o/introspect/` → 404.
  - **desktop:** upload a Markdown file with front matter (fields prefilled, note opens, searchable, original downloads), then a real PDF.
  - **phone:** the file picker offers `.md` files (else drop `accept`), and the upload works over the tunnel.
  - **Claude:** "find my note about …" finds an upload, and reading it says "Uploaded from …".
