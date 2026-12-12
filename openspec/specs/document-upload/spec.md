# document-upload Specification

## Purpose
How a Markdown or PDF file uploaded on the web becomes a filament (source `upload`): the `/upload` form and its prefill from front matter, the required tags, reading Markdown and extracting PDF text, the limits and refusals, and the original file kept read-only and served only as a download.
## Requirements
### Requirement: Upload a document as a filament
The web UI SHALL have an upload page at `/upload` with a file field, a title field and a tags field (one comma-separated text field, like the editor's). Submitting it with a usable file, a title and at least one valid tag SHALL create one filament with source `upload`, the document's text as its body, the given title and tags, and the file stored as its original. The filament, its tags and its original SHALL be written in one transaction. On success the browser SHALL go to `/filaments/<id>`, with the new filament open in the detail pane. The page SHALL need a session like every other web UI page, and SHALL work without JavaScript (prefilling, below, needs HTMX).

#### Scenario: Upload a Markdown file
- **WHEN** the web UI user uploads `shelf.md` with title "Shelf plans" and tags "woodwork, home"
- **THEN** a filament "Shelf plans" with source `upload`, tags `woodwork` and `home`, and the file's text as its body is created, and the browser opens `/filaments/<id>` showing it

#### Scenario: Nothing saved when part of the upload fails
- **WHEN** the upload's tags are refused
- **THEN** no filament, tag or original file is stored

#### Scenario: Signed out
- **WHEN** a signed-out browser opens `/upload`
- **THEN** it is redirected to the login page with `/upload` as `next`

#### Scenario: Signed out while picking a file
- **WHEN** the session has expired and the web UI user picks a file on the open upload page
- **THEN** the browser goes to the login page with `/upload` as `next`, instead of nothing happening

#### Scenario: Upload from Claude is not possible
- **WHEN** Claude uses any MCP tool
- **THEN** none of them accepts a file; uploads happen only in the web UI

### Requirement: Tags are required for an upload
The upload form SHALL refuse a submission with no tags, with the message "Add at least one tag." beside the tags field. The tags SHALL otherwise follow the normal rules: normalized, at most 8 after removing duplicates, each at most 50 characters, and a new tag that's a spelling variant of an existing one refused with the step 18 message naming the existing tag. A refused form SHALL keep the title and tags the user typed.

#### Scenario: No tags
- **WHEN** the web UI user submits a file and title with the tags field empty
- **THEN** the form shows "Add at least one tag." and nothing is saved

#### Scenario: Nine tags
- **WHEN** the web UI user submits nine distinct tags
- **THEN** the form shows the 8-tag limit message beside the tags field and nothing is saved

#### Scenario: Near-duplicate tag
- **WHEN** the tag `dream` exists and the web UI user submits the tag `dreams`
- **THEN** the form shows that `dreams` is close to the existing tag `dream`, and nothing is saved

#### Scenario: Notes from Claude still need no tags
- **WHEN** Claude creates a note with no tags through `create_filament`
- **THEN** it is saved as before; the one-tag minimum applies only to uploads

### Requirement: Prefill from the file
When the user picks a file, the form SHALL read it and fill the title and tags fields without saving anything:
- **title:** the front matter's `title:`; else the first line, if it's a level-1 heading (`# …`); else the filename without its extension. Cut to 200 characters.
- **tags:** the front matter's `tags:` (a YAML list or one comma-separated string), normalized. A prefilled tag that's a spelling variant of an existing tag SHALL be replaced by the existing tag. Tags that fail the tag rules SHALL be prefilled as written, so the normal message explains them when the user submits.

A PDF SHALL prefill only the title, from the filename. The user SHALL be able to change both fields before submitting. If the user submits with the title field empty, the prefill title SHALL be used.

#### Scenario: Front matter with title and tags
- **WHEN** the web UI user picks a file starting with `---`, `title: Lease notes`, `tags: [Housing, rental_docs]`, `---`
- **THEN** the title field shows "Lease notes" and the tags field shows "housing, rental-docs"

#### Scenario: Heading as title
- **WHEN** the picked file has no front matter and starts with `# Shelf plans`
- **THEN** the title field shows "Shelf plans" and the tags field stays empty

#### Scenario: Filename as title
- **WHEN** the picked file `garden-layout.md` has no front matter and no leading heading
- **THEN** the title field shows "garden-layout"

#### Scenario: Prefilled tag swapped for the existing one
- **WHEN** the tag `dream` exists and the picked file's front matter has `tags: [dreams]`
- **THEN** the tags field shows "dream"

#### Scenario: Empty title on submit
- **WHEN** the web UI user clears the title field and submits `shelf.md` that starts with `# Shelf plans`
- **THEN** the filament is saved with the title "Shelf plans"

### Requirement: Markdown files become the body as written
A file that is valid UTF-8 text (a leading byte-order mark is allowed and removed) with no NUL bytes SHALL be treated as Markdown, whatever its extension. Its body SHALL be the file's text with:
- a leading YAML front matter block (the first line `---`, up to the next line `---` or `...`) removed when it parses as a YAML mapping;
- a leading level-1 heading removed when it was used as the title.

Everything else SHALL be kept exactly, including links, images and `[[wikilinks]]`, which the pane renders under the existing safe Markdown rules. Front matter that doesn't parse as a YAML mapping SHALL be kept in the body and SHALL NOT prefill anything. A file whose body would be empty SHALL be refused with "This file has no text."

#### Scenario: Front matter removed from the body
- **WHEN** a file with front matter `title:` and `tags:` and the text "Deposit is $1,200." is uploaded
- **THEN** the body is "Deposit is $1,200." with no front matter

#### Scenario: Broken front matter kept
- **WHEN** a file starts with `---`, then `title: [unclosed`, then `---`
- **THEN** the body keeps those lines and the title is prefilled from the filename

#### Scenario: Not UTF-8
- **WHEN** the web UI user uploads a Latin-1 text file containing "café" as byte `0xE9`
- **THEN** the form says "This file isn't UTF-8 text." and nothing is saved

#### Scenario: Only front matter
- **WHEN** the uploaded file contains only a front matter block
- **THEN** the form says "This file has no text." and nothing is saved

### Requirement: PDF text is extracted
A file starting with `%PDF-` SHALL be treated as a PDF. Its text SHALL be extracted page by page with pypdf. Within a page, lines SHALL be joined into paragraphs, with a blank line between paragraphs and between pages. A paragraph SHALL end at a blank line; where a line that ends a sentence (or stops well short of the page's longest line) is followed by a line starting with a capital, digit or bullet; and between two consecutive form-field lines (`Label: value`). A word hyphenated across a line break SHALL be rejoined when the next line starts with a lowercase letter. Characters at the start of a paragraph that Markdown would read as structure (`#`, `>`, `-`, `*`, `+`, a number followed by `.` or `)`, backticks, `~~~` and a link reference like `[1]:`) SHALL be escaped, NUL characters (which pypdf emits for unmapped glyphs and Postgres can't store) SHALL be dropped, so the body renders as the document's text. The form SHALL refuse a PDF:
- with more than 10 pages ("PDFs can have at most 10 pages.");
- that needs a password to open ("This PDF is password-protected."). A PDF encrypted only to restrict printing or copying (it opens with an empty password) SHALL be read like any other;
- that pypdf can't read ("This PDF can't be read.");
- whose extracted text is empty or whitespace ("This PDF has no text to search.").

#### Scenario: One-page PDF
- **WHEN** the web UI user uploads a one-page PDF whose text is "Lease terms" and "Deposit: $1,200"
- **THEN** the filament's body contains both lines, and searching for "deposit" finds it

#### Scenario: Scanned PDF
- **WHEN** the web UI user uploads a PDF that contains only page images
- **THEN** the form says "This PDF has no text to search." and nothing is saved

#### Scenario: Too many pages
- **WHEN** the web UI user uploads an 11-page PDF
- **THEN** the form says "PDFs can have at most 10 pages." and nothing is saved

#### Scenario: Password needed
- **WHEN** the web UI user uploads a PDF that asks for a password to open
- **THEN** the form says "This PDF is password-protected." and nothing is saved

#### Scenario: Encrypted only against printing
- **WHEN** the web UI user uploads a PDF that opens without a password but restricts printing
- **THEN** its text is extracted and the filament is saved

#### Scenario: Wrapped lines become one paragraph
- **WHEN** a PDF's text "The deposit is refund-" wraps onto "able on request."
- **THEN** the body has one paragraph, "The deposit is refundable on request."

#### Scenario: Form fields stay apart
- **WHEN** a PDF has the lines "Deposit: $1,200" and "Rent: $900"
- **THEN** each is its own paragraph

#### Scenario: Numbered line stays text
- **WHEN** a PDF line reads "1. The tenant pays rent monthly"
- **THEN** the body renders it as that text, not as a numbered list

### Requirement: Upload limits and file types
The form SHALL refuse:
- a file over 5 MB ("Files can be at most 5 MB.");
- a document whose body would be over 200,000 characters ("This document is too long: at most 200,000 characters of text."), so the search vector always fits Postgres's 1 MB `tsvector` limit;
- a submission with no file ("Choose a file.");
- a file that is neither a PDF nor UTF-8 text ("Upload a Markdown or PDF file."). The kind is decided by the file's content, never by its name or by the type the browser reports.

The edge SHALL refuse request bodies over 20 MB on `/upload` without contacting Django; the gap above 5 MB is deliberate, so a realistic oversized file still reaches Django and gets the readable message. Each refusal SHALL be shown beside the file field, with status 422 for form errors, and SHALL keep the title and tags the user typed.

#### Scenario: File too large
- **WHEN** the web UI user uploads a 6 MB Markdown file
- **THEN** the form says "Files can be at most 5 MB." and nothing is saved

#### Scenario: Too much text
- **WHEN** the web UI user uploads a 1 MB Markdown file of English text
- **THEN** the form says the document is too long and nothing is saved

#### Scenario: Image renamed to .md
- **WHEN** the web UI user uploads a PNG file named `notes.md`
- **THEN** the form says "Upload a Markdown or PDF file." and nothing is saved

#### Scenario: Plain text file
- **WHEN** the web UI user uploads `todo.txt` containing UTF-8 text
- **THEN** it is accepted and treated as Markdown

### Requirement: The original file is kept and can be downloaded
Each uploaded filament SHALL keep its original file unchanged: the bytes, the filename (only the last path part, with control characters removed, at most 255 characters), the kind (`markdown` or `pdf`) and the size. The original SHALL NOT change when the body, title or tags are edited, by the web UI or by Claude. `GET /filaments/<id>/original` SHALL return it as a download (`Content-Disposition: attachment` with the original filename, `X-Content-Type-Options: nosniff`, type `application/pdf` or `text/markdown; charset=utf-8`), and SHALL need a session. It SHALL return 404 for a filament with no original, a deleted filament or an unknown id. The original SHALL never be shown inline on the site.

#### Scenario: Download the original
- **WHEN** the signed-in web UI user opens `/filaments/<id>/original` for an upload of `lease.pdf`
- **THEN** the browser downloads `lease.pdf`, byte for byte as uploaded

#### Scenario: Body edited, original unchanged
- **WHEN** the web UI user edits an uploaded note's body and then downloads the original
- **THEN** the download is the file as it was uploaded

#### Scenario: Note without an original
- **WHEN** a browser opens `/filaments/<id>/original` for a note Claude saved
- **THEN** the response is 404

#### Scenario: Deleted note
- **WHEN** a browser opens `/filaments/<id>/original` for an upload that has been deleted
- **THEN** the response is 404

#### Scenario: Signed out
- **WHEN** a signed-out browser opens `/filaments/<id>/original`
- **THEN** it is redirected to the login page and no file is sent

