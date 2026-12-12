# Design

## Context

Filaments has one way in: Claude saves what the user dictates, through the MCP server and the API. The web UI reads, edits and deletes, but by step 15's decision it never creates. The user also has short documents (mostly Markdown, sometimes a PDF of a page or two) that they want to find the same way as their notes. Retrieval in practice runs on tags plus keywords: `search_filaments` and the feed filter by tags and search `title`/`body` (plus tag names) with Postgres full-text search.

So an uploaded document doesn't need its own model, search path or tools. It becomes a filament whose body is the document's text, with the file kept beside it as a read-only original, the same way `Dictation` keeps the user's exact words beside an editable body.

Relevant code today:
- `services.create_filament(data: FilamentCreate, *, source)`: atomic; tags checked by `_tags_for` (normalization and step 18's `CloseTag`) before anything is written.
- `Filament.search_vector`: a `GeneratedField` over title (A) and body (B). Postgres refuses a `tsvector` over 1 MB, and bodies have no length limit today.
- `ui/editing.split_tags`: the editor's comma-separated tags field.
- `ui.views.HtmxLoginRequiredMixin`: the session requirement on every UI page.
- `edge/Caddyfile`: the allowlist. `/filaments/*` already covers new paths under a filament.

## Goals / Non-Goals

**Goals:**
- Upload one `.md` or `.pdf` from the web and get a tagged, searchable filament in one step, on desktop or phone.
- Prefill the title and tags from Markdown front matter, so most uploads are pick a file, check, submit.
- Keep the exact file, downloadable, and covered by the existing backups with no change to `ops/`.
- No change to search, ranking, the feed, the API's write routes or the MCP tool list.

**Non-Goals:**
- Images, audio, Word documents, or any other type.
- Long documents (the text is capped at 200,000 characters, and PDFs at 10 pages).
- Uploading from Claude or through the API. Claude can't send a file through a tool call reliably, and capture from Claude stays dictation.
- Writing a new note by hand on the web. Step 15's "no web create" still holds for everything except uploads.
- OCR for scanned PDFs (that would be server-side processing of images, close to the AI non-goal).
- Several files per note, replacing a note's original, or detecting duplicate uploads.
- Showing the original inline (a PDF viewer or a rendered `.md` file) on the site.

## Decisions

### 1. An upload is a filament with source `upload`
The body holds the document's text, so search, tags, the feed, the editor, soft delete and every MCP tool work without change. A new `source` value (not reusing `web`, which nothing writes) lets the pane and `get_filament` tell an uploaded note from a dictated one. This needs a migration replacing the `source` check constraint, and `FilamentOut.source`'s `Literal` gains `"upload"` in `schemas/filaments.py`.

*Alternative considered:* attachments hanging off a filament, with their text folded into search through a stored attachment vector. Rejected: retrieval runs on tags, and the documents are short, so a second searchable thing adds ranking and size problems for no gain.

### 2. `Original` model, stored as `bytea`
```
Original
  filament   OneToOneField(Filament, CASCADE, primary_key=True, related_name="original")
  filename   CharField(255)
  kind       CharField: "markdown" | "pdf" (check constraint)
  size       PositiveIntegerField
  data       BinaryField
  created_at DateTimeField(auto_now_add)
```
`primary_key=True` on the one-to-one makes "at most one original per filament" a database rule. Keeping the bytes in Postgres means `pg_dump` (and so `ops/backup.sh`, `restore.sh` and the restore drill) covers uploads with no change, and the 30-day purge removes them by `CASCADE`. At ≤5 MB a file and a personal volume of uploads, the cost is a slightly bigger nightly dump. Filesystem storage was rejected because it would need changes to backup, restore and purge.

`data` is never loaded with a filament. Feed, API and MCP reads use `select_related("original")` with `.only()`/`defer("original__data")`, so a list never pulls file bytes. Only the download view reads `data`.

### 3. Reading a file: `filaments/uploads.py`
A pure module (no ORM) that the view calls:

```
read_upload(name: str, raw: bytes) -> Document | UploadRefused
Document: kind, filename, body, title_hint, tag_hints
```

- **Kind by content:** bytes starting with `%PDF-` are a PDF. Bytes that decode as UTF-8 (`utf-8-sig`, so a BOM is dropped) with no NUL are Markdown. Anything else is refused. The extension and the browser's `Content-Type` are ignored.
- **Markdown:** front matter is parsed with `yaml.safe_load` only when the first line is `---` and a closing `---`/`...` follows. A mapping gives `title`/`tags` hints and is removed from the body. Anything else is kept in the body untouched. A leading `# Heading` (after the front matter) is the title hint when there's no front matter title, and is removed from the body only when it was used. All other text is kept as written: the pane's markdown-it renderer already has raw HTML off and restricts links.
- **PDF:** `pypdf.PdfReader`. Refuse when a password is needed to open it (an encrypted PDF that opens with an empty password, the common "no printing" kind, is read normally; `cryptography`, already installed through django-oauth-toolkit, handles AES), when there are over 10 pages, or on any `pypdf` error (caught broadly, logged, and shown as "This PDF can't be read."). Each page goes through `extract_text()`. `_paragraphs` joins lines: a line break inside a paragraph becomes a space. A paragraph ends at a blank line; where a line ending in sentence punctuation (or shorter than 60% of the page's longest line: a heading, list item or last line) meets a line starting with a capital, digit or bullet; and between two `Label: value` form-field lines. A trailing hyphen joins a broken word when the next line starts lowercase ("refund-" + "able"), and is kept otherwise ("COVID-" + "19"). These rules were chosen without the user's PDFs (task 8.1); the desktop check by hand tries real ones, and the body stays editable. Line-start characters Markdown reads as structure (`#`, `>`, `-`, `*`, `+`, `1.`/`1)`, backticks) are backslash-escaped. If all the text is whitespace: "This PDF has no text to search."
- **Limits:** the raw file is at most 5 MB, the body at most 200,000 characters. At that length the generated `search_vector` stays well under Postgres's 1 MB `tsvector` limit. The cap is checked here, so a body that's too long is a form message, never a database error.
- **Filename:** the last path part only, control characters removed, cut to 255 characters. The title hint from a filename drops its extension.

The upload module tests can run on bytes alone (no database). Real sample files go in `backend/tests/fixtures/uploads/`: a front matter Markdown file, a one-page text PDF, an image-only PDF, an encrypted PDF and an 11-page PDF.

### 4. Creating it: `services.create_upload`
```
@transaction.atomic
create_upload(*, title: str, tags: list[str], document: Document) -> Filament
```
It builds a `FilamentCreate(title, body=document.body, tags=tags)`, so title and tag validation (normalization, ≤8, ≤50 characters, not blank) is the same shared schema Claude's writes use. It then calls the existing `create_filament(..., source=Filament.Source.UPLOAD)` (which raises `CloseTag` before writing), and stores the `Original`, all in one transaction. The one-tag minimum is checked in the view, not in `FilamentCreate`, because Claude's notes may have no tags.

### 5. The upload page and the prefill
- `GET /upload`: a standalone page like `/guide` (header, then one form). The form is `multipart/form-data` and posts to `/upload` with a CSRF token. Fields: file (`accept=".md,.markdown,.txt,.pdf,text/markdown,text/plain,application/pdf"`), title, tags (comma-separated, parsed by `editing.split_tags`).
- **Prefill:** the file input has `hx-post="/upload" hx-trigger="change" hx-encoding="multipart/form-data"` with `hx-vals='{"step": "read"}'`. The view reads the file (decision 3), saves nothing, and returns the title and tags fields filled in, or the file field's error. Close-tag hints are swapped for the existing tag with the same matcher as step 18 (`schemas.tags.is_close` against existing tag names). Fields the user has already typed in aren't overwritten: the read request sends the current values, and only empty fields are filled.
- **Submit:** a normal (non-HTMX) form POST. The browser re-sends the file, so the read step needs no server-side state, temporary file or session storage. On success: `303 See Other` to `/filaments/<id>`, which opens the shell with the new filament in the pane (phone and desktop both work, since that URL already handles both). On a refusal: the page again with status 422, the message beside its field, and the typed title and tags kept. The file field comes back empty (browsers don't allow refilling it), with the hint "Choose the file again."
- An empty title on submit uses the title hint from the file.
- Without HTMX or JavaScript: no prefill, everything else works.

### 6. Downloading the original
`GET /filaments/<id>/original` (`FilamentOriginalView`, behind `HtmxLoginRequiredMixin`). It looks the original up through the default (live) filament manager, so a soft-deleted note's file is 404. The response is an `HttpResponse` with the bytes, `Content-Type` `application/pdf` or `text/markdown; charset=utf-8`, `Content-Disposition: attachment` with the filename (RFC 6266 `filename*`, via Django's `content_disposition_header`), `X-Content-Type-Options: nosniff`, and `Cache-Control: private, no-store`. It's always `attachment`: nothing uploaded is ever rendered on `myfilaments.dev`, which rules out stored XSS from an uploaded file. The pane links it with the `download` attribute, showing the filename and a human size.

### 7. API, schemas and MCP
- **Schemas (`schemas/filaments.py`):** `FilamentOut.source: Literal["claude", "web", "upload"]` and `original_filename: str | None = None`. No new request shape: uploads don't go through the API.
- **API:** `api/filaments.py` and `queries.py` add `select_related("original")` (with the bytes deferred) and fill `original_filename`. No new route. The one-to-one rule for MCP tools isn't affected.
- **MCP:** `get_filament` still calls `GET /api/filaments/{id}`. `formatting.full_filament` adds `Uploaded from <filename>.` on the line after the summary when `original_filename` is set. Search results are unchanged: a short spoken list doesn't need it. No new errors: an upload can't be made through the API, so nothing new reaches Claude. `update_filament` on an uploaded note works as before. Its `source` and original are untouched, because `services.update_filament` only writes title, body and tags.

### 8. Edge
`edge/Caddyfile` adds `/upload` as an exact path to `@webui`. A separate matcher on `/upload` gets `request_body { max_size 20MB }`, so Caddy answers 413 before an absurdly oversized body reaches Django. `/filaments/<id>/original` is already covered by `/filaments/*`. It's named in the Caddyfile comment, so the allowlist still lists every path on purpose. Django settings: `DATA_UPLOAD_MAX_MEMORY_SIZE` is left as it is (it doesn't count files). The 5 MB check is on `UploadedFile.size` before reading.

### 9. Build order
1. The upload module, Markdown first. Then the model, service, upload page, download, pane link, API field and MCP line. **Markdown upload works end to end at this point.**
2. PDF: check `pypdf` on two or three of the user's real PDFs first, then tune the paragraph rules to them, then add the fixtures and refusals.
3. The edge, then the docs.

## Risks / Trade-offs

- **PDF text quality varies** (columns, headers on every page, odd spacing). → The body stays editable, the original is kept, and the paragraph rules get tuned against real files before they're fixed in tests. Ten pages at most keeps it small enough to fix by hand.
- **iOS file picker and `.md`.** iOS may grey out Markdown files when `accept` lists extensions it doesn't map to a known type. → Check by hand on the phone. If they're greyed out, drop `accept` (the server checks the content anyway).
- **A hostile PDF** (deep object trees, huge streams) could make pypdf slow. → 5 MB and 10 pages first, extraction wrapped in a broad `except`, and gunicorn's worker timeout as a backstop. It's a single-user app behind a login, so only the user can upload.
- **Bigger backups:** each upload adds up to 5 MB to every nightly dump for 35 days. That's acceptable at personal volume. The 200,000-character cap means Markdown files are much smaller.
- **Duplicated text:** the body and the original start out nearly identical for Markdown. That's on purpose, the same trade as dictations: the original is the record and the body is the working copy.
- **The prefill posts the file twice** (once to read, once to submit). That's at most 10 MB of traffic per upload in exchange for no server-side state. Fine at this scale.
- **The "no web create" decision is narrowed, not removed.** If writing notes by hand on the web is wanted later, it's a separate change.
