# Proposal

## Why

The user keeps short documents (mostly Markdown files, sometimes PDFs of a page or two) that belong with their notes. They want to find them the same way: by tag and keyword, from Claude and from the web. Today the only way into Filaments is dictation through Claude, so these documents live somewhere else and can't be searched. Attachments have been PRD open question #6 since the start. Search is the only reason to have them, and retrieval already runs on tags, so the simplest fit is to make each uploaded document a filament.

Phase: **Future** (after Phase 2), per `docs/PRD.md`. It adds to the Phase 2 web UI. It's roadmap step 19.

## What Changes

- **Upload on the web.** A new page at `/upload` takes one `.md` or `.pdf` file. Submitting the form creates a filament and opens it in the detail pane:
  - **body:** the document's text. A Markdown file is used as written, minus any YAML front matter and a leading `# Heading`. A PDF's text is extracted with pypdf and joined into paragraphs.
  - **title:** prefilled from front matter `title:`, else the first `# Heading`, else the filename. Editable in the form.
  - **tags:** prefilled from front matter `tags:` after normalizing. **Required in the form: 1 to 8 tags**, under the usual rules, including step 18's refusal of near-duplicate tags.
  - **source:** a new value, `upload`.
- **The original file is kept.** Each upload stores its file read-only beside the filament (in Postgres, so backups and restores cover it unchanged). The detail pane links to it, and it downloads from `/filaments/<id>/original`, never displayed on the site itself. It's hidden with the filament on soft delete and removed by the 30-day purge.
- **The body stays editable.** The normal editor works on uploaded notes. The original file doesn't change, the same way a dictation doesn't.
- **Refused uploads:**
  - files over 5 MB;
  - PDFs over 10 pages;
  - anything that isn't a PDF or UTF-8 text (checked by content, not by the file extension);
  - PDFs with no text to extract ("This PDF has no text to search.").
- **Claude sees uploads through the existing tools.** Search, ranking, the feed and all ten MCP tools are unchanged, because an upload is an ordinary filament. `get_filament` adds one line naming the original file, and `FilamentOut` gains `original_filename`.
- **Edge.** The allowlist adds the exact path `/upload`. `/filaments/<id>/original` already falls under `/filaments/*`.

## Decisions this change records

- **PRD open question #6 closes.** PDF and Markdown files can be uploaded as notes; images and audio stay out. The non-goal line "[TBD] File/image/audio attachments" changes to match.
- **Conflict with step 15:** the frontend planning doc says "The web UI doesn't create filaments; capture stays with Claude." This change **overturns that for uploads only** (decided by the user, 2026-12-12). Writing a new note by hand on the web stays out of scope.
- **Not a conflict with the hard rules.** Text extraction is parsing, not AI or transcription: there are no server-side LLM calls and no embeddings. Files are stored in Postgres, not S3.
- No item under any planning doc's Deferred Decisions is touched; none are open.

## Capabilities

### New Capabilities
- `document-upload`: the `/upload` form, reading Markdown and PDF files (front matter, title, tags, text extraction), the limits and refusals, storing the original file, and downloading it from the detail pane.

### Modified Capabilities
- `filament-storage`: `source` accepts `upload`; a filament can have one stored original file, which is removed when the purge hard-deletes the filament.
- `shared-schemas`: `FilamentOut.source` includes `upload`; `FilamentOut` gains `original_filename`.
- `filament-api`: `GET /api/filaments/<id>` and list/search results include `original_filename`.
- `mcp-tools`: `get_filament`'s reply names the original file when there is one.
- `web-ui`: the header gets an "Upload" link; the detail pane links to the original file.
- `remote-access`: the edge allowlist adds `/upload`.

## Impact

- **Code:**
  - `schemas/filaments.py`: the `source` literal and `original_filename`.
  - `backend/filaments/`: an `Original` model and migration (including the `source` check constraint), a services function that creates an upload in one transaction, and a new `uploads.py` for reading the files.
  - `backend/ui/`: the upload view, form and template, the download view, and a link in the pane.
  - `backend/api/`: `original_filename` in `FilamentOut`.
  - `mcp_server/formatting.py`: the extra line in `get_filament`.
  - `edge/Caddyfile`: `/upload`.
- **Dependencies:** `pypdf` (pure Python) and `pyyaml` (front matter; already in the lockfile through another package, now a direct dependency of the backend).
- **Data:** one new table, holding at most 5 MB per uploaded note. The nightly `pg_dump` grows by the size of the files.
- **Docs:**
  - `docs/PRD.md`: the non-goals, open question #6, the in-scope list;
  - `docs/backend-planning-doc.md`: "Files and uploads" and the data model;
  - `docs/frontend-planning-doc.md`: the upload form and the step 15 exception;
  - `docs/roadmap.md`: step 19 and its checks by hand;
  - `CLAUDE.md`.
- **Deployment:** rebuild `web` and `mcp`, then restart `edge` (the Caddyfile changes) and curl-test it.
