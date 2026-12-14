# mcp-tools Specification

## Purpose
The MCP server Claude talks to: tools mapped one-to-one onto the API, input validated with the shared schemas, replies and errors short enough to be read aloud, and a stdio entry point for local use. The same tools are served over Streamable HTTP at `/mcp` for claude.ai, with every request checked by OAuth introspection.
## Requirements
### Requirement: Tools map one-to-one onto API routes
The MCP server SHALL expose exactly these twelve tools, each calling one API route with the service token:
- `create_filament` (POST `/api/filaments`)
- `search_filaments` (GET `/api/filaments`)
- `get_filament` (GET `/api/filaments/{id}`)
- `update_filament` (PATCH `/api/filaments/{id}`)
- `delete_filament` (DELETE `/api/filaments/{id}`)
- `list_tags` (GET `/api/tags`)
- `merge_tags` (POST `/api/tags/merge`)
- `set_tag_theme` (POST `/api/themes/assign`)
- `rename_theme` (POST `/api/themes/rename`)
- `get_writing_guide` (GET `/api/guide`)
- `update_writing_guide` (PUT `/api/guide`)
- `list_dictations` (GET `/api/dictations`)

The server SHALL NOT access the database or import Django.

#### Scenario: Tool list
- **WHEN** a client lists the server's tools
- **THEN** it sees exactly the twelve tools above, marked as follows:
  - read-only: `search_filaments`, `get_filament`, `list_tags`, `get_writing_guide` and `list_dictations`;
  - explicitly non-destructive, so they never need confirmation: `create_filament`, `set_tag_theme` and `rename_theme` (the last two also idempotent);
  - destructive: `update_filament`, `delete_filament`, `merge_tags` and `update_writing_guide`.

#### Scenario: Token sent
- **WHEN** any tool calls the API
- **THEN** the request carries `Authorization: Bearer <FILAMENTS_API_TOKEN>`

### Requirement: Saving a note
`create_filament` SHALL accept an optional `dictation`, described as "The user's words exactly as received, before any cleanup. Leave out for notes the user didn't dictate." It SHALL validate its input with the shared `FilamentCreate` schema and create the filament. It SHALL reply with one speakable sentence naming the title and tags; then, when the note has unthemed tags, `No theme yet: <tags>.`; then the id in brackets. The reply SHALL NOT repeat the dictation.

#### Scenario: Claude saves a dictated note
- **WHEN** Claude calls `create_filament` with title "Album cover ideas", a body, tags ["Music", "design"] and the user's dictation, and both tags have themes
- **THEN** the reply begins `Saved "Album cover ideas" with tags design and music.` and ends with the new id in brackets, and the dictation is stored with the note

#### Scenario: A tag without a theme
- **WHEN** Claude saves a note tagged `design` (themed) and `typography` (new)
- **THEN** the reply is `Saved "<title>" with tags design and typography. No theme yet: typography.` followed by the id in brackets

#### Scenario: Note without tags
- **WHEN** Claude saves a note with no tags
- **THEN** the reply begins `Saved "<title>" with no tags.`

#### Scenario: Too many tags
- **WHEN** Claude calls `create_filament` with 9 distinct tags
- **THEN** the tool fails with "tags: Tag limit is 8; got 9" and no API request is sent

### Requirement: Finding notes
`search_filaments` SHALL accept optional `query`, `tags`, `date_from`, `date_to` (YYYY-MM-DD, the user's local days), `limit` (default 10) and `offset`, validate them with `FilamentListParams`, and list matches with one line per note: number, quoted title, local date and time (e.g. "Tue Nov 24, 11:30 PM"), tags, a body excerpt of about 200 characters, and the id in brackets. The reply SHALL start with how many notes were found and end with "Showing A–B of Y." (the positions shown) unless every match is on the page. Parameter descriptions SHALL come from the shared schemas.

#### Scenario: No query lists newest first
- **WHEN** Claude calls `search_filaments` with no arguments
- **THEN** the newest notes are listed first

#### Scenario: Search by keyword and tag
- **WHEN** Claude searches query "cover" with tags ["music"]
- **THEN** only matching notes are listed, each with its excerpt and id

#### Scenario: Nothing found
- **WHEN** a search matches nothing
- **THEN** the reply is "No notes matched." with no list

#### Scenario: More results than shown
- **WHEN** 25 notes match and the limit is 10
- **THEN** the reply ends with "Showing 1–10 of 25."

#### Scenario: Last page
- **WHEN** 25 notes match and Claude asks with offset 20
- **THEN** the reply numbers them 21 to 25 and ends with "Showing 21–25 of 25."

#### Scenario: Long body
- **WHEN** a matching note's body is 1,000 characters
- **THEN** its line shows roughly the first 200 characters, cut at a word boundary and marked with "…"

#### Scenario: Bad date
- **WHEN** Claude sends `date_from` "next tuesday"
- **THEN** the tool fails with a readable message naming `date_from`

### Requirement: Reading, editing and deleting a note
`get_filament` SHALL reply with the title, local date and time, tags and the full body. When the note was uploaded, the reply SHALL also include the line `Uploaded from <filename>.` before the body. `update_filament` SHALL accept an optional `dictation` (the words of this addition or change, exactly as received). It SHALL send only the fields Claude provided, validated with `FilamentUpdate`, and reply `Updated "<title>".` naming what changed. When the note then has unthemed tags, the reply SHALL add `No theme yet: <tags>.` before the id. Updating an uploaded note SHALL keep its source and original file. `delete_filament` SHALL reply `Deleted "<title>".`

#### Scenario: Read in full
- **WHEN** Claude gets a note
- **THEN** the reply includes the whole body, not an excerpt

#### Scenario: Read an uploaded note
- **WHEN** Claude gets a note uploaded from `lease.pdf`
- **THEN** the reply includes `Uploaded from lease.pdf.` and the whole body

#### Scenario: Change only the tags
- **WHEN** Claude calls `update_filament` with only `tags` ["art"], and `art` has a theme
- **THEN** only tags are sent, and the reply is `Updated "<title>": tags are now art.`

#### Scenario: New tag on update
- **WHEN** Claude calls `update_filament` with tags ["art", "collage"] and `collage` is new
- **THEN** the reply includes `No theme yet: collage.` before the id

#### Scenario: Append a dictated addition
- **WHEN** Claude calls `update_filament` with the body plus the new words at the end and `dictation` "also it's slow on wifi"
- **THEN** the body is replaced, the dictation is stored as the note's newest, and the reply says the body changed

#### Scenario: Dictation without a body
- **WHEN** Claude calls `update_filament` with only `dictation`
- **THEN** the tool fails with "Send the new body with the dictation" and no API request is sent

#### Scenario: Nothing to update
- **WHEN** Claude calls `update_filament` with only an id
- **THEN** the tool fails with "Send at least one of title, body or tags"

#### Scenario: Delete
- **WHEN** Claude deletes a note titled "Album cover ideas"
- **THEN** the reply is `Deleted "Album cover ideas".`

### Requirement: Listing tags
`GET /api/tags` SHALL give each tag's name, count, theme (or none) and whether it's loose. `list_tags` SHALL reply with the tags grouped by theme. Each theme gives its name followed by its tags and counts, most used first. Themes are ordered by their most-used tag. Then `No theme yet:` and the unthemed tags, then `Loose:` and the loose tags, each line left out when empty. With no tags it SHALL reply "No tags yet."

#### Scenario: Tags with counts
- **WHEN** Claude lists tags and `music` has 5 notes and `art` 2, both in "Making"
- **THEN** the reply has a line `Making: music (5), art (2)`

#### Scenario: Grouped by theme
- **WHEN** `dreams` (5) and `ocean` (1) are in "Night", `journal` (8) is loose and `todo` (1) has no theme
- **THEN** the reply has the lines `Night: dreams (5), ocean (1)`, `No theme yet: todo (1)` and `Loose: journal (8)`

### Requirement: Errors are short and speakable
Tool failures SHALL be raised as tool errors with plain-language messages and no stack traces, JSON or HTTP jargon: validation failures as "<field>: <message>" (joined with "; " when several), the API's own missing-filament 404 as "No note with that id.", any other 404 (a wrong `FILAMENTS_API_URL`) as "The notes server address looks wrong. Check FILAMENTS_API_URL.", a non-JSON success response as the 500 message, 401 as "The notes server rejected my credentials. Check FILAMENTS_API_TOKEN.", 500 as "The notes server hit an error. It has been logged.", and any transport failure (refused, timed out, dropped or reset connection) as "I can't reach the notes server right now." Any other exception SHALL be masked from the client and logged to stderr.

#### Scenario: Unknown id
- **WHEN** Claude gets a note that doesn't exist or was deleted
- **THEN** the tool fails with "No note with that id."

#### Scenario: API down
- **WHEN** the API is not running and Claude calls any tool
- **THEN** the tool fails with "I can't reach the notes server right now."

#### Scenario: Wrong API address
- **WHEN** `FILAMENTS_API_URL` lacks `/api` and Claude lists tags
- **THEN** the tool fails with "The notes server address looks wrong. Check FILAMENTS_API_URL.", not "No note with that id."

#### Scenario: Unexpected bug
- **WHEN** a tool raises an unexpected exception containing internal details
- **THEN** the client sees a generic failure without those details, and the traceback is written to stderr

### Requirement: Stdio entry point
`python -m filaments_mcp` SHALL run the server over stdio, writing only protocol messages to stdout and all logs to stderr. It SHALL read `FILAMENTS_API_URL` (default `http://127.0.0.1:8000/api`) and `FILAMENTS_API_TOKEN`, and exit with an error on stderr naming the setting when the token is missing or the URL doesn't start with `http://` or `https://`.

#### Scenario: Local client connects
- **WHEN** a client launches `python -m filaments_mcp` and lists tools over stdio
- **THEN** it receives the six tools and stdout contains nothing but protocol messages

#### Scenario: Missing token
- **WHEN** the server starts without `FILAMENTS_API_TOKEN`
- **THEN** it exits with a non-zero status and an error naming `FILAMENTS_API_TOKEN` on stderr

### Requirement: HTTP transport requires OAuth on every request
`python -m filaments_mcp --http` SHALL serve the same six tools over Streamable HTTP at `/mcp`. Every request SHALL carry a bearer token that Django's introspection endpoint reports as active, with scope `notes` and `aud` containing `<FILAMENTS_PUBLIC_URL>/mcp`; tokens SHALL be checked on every request, without caching. The server SHALL publish RFC 9728 protected-resource metadata naming `FILAMENTS_PUBLIC_URL` as the authorization server, and SHALL answer a missing or invalid token with `401` and a `WWW-Authenticate` header pointing to that metadata. HTTP mode SHALL refuse to start unless `FILAMENTS_PUBLIC_URL` is `https` and the introspection client ID and secret are set. It SHALL accept requests only for the public host (or the Docker service name), and requests carrying an `Origin` header only from the public origin, `https://claude.ai` or `https://claude.com`.

#### Scenario: No token
- **WHEN** a client calls `/mcp` without a token
- **THEN** the response is 401 with `WWW-Authenticate` naming the protected-resource metadata URL

#### Scenario: Discovery
- **WHEN** a client requests the protected-resource metadata
- **THEN** it lists `https://myfilaments.dev` as the authorization server and the resource as `https://myfilaments.dev/mcp`

#### Scenario: Valid token
- **WHEN** Claude calls `create_filament` with an active token, scope `notes` and the right audience
- **THEN** the note is saved and the speakable reply comes back

#### Scenario: Token for another resource
- **WHEN** a token is active but its `aud` is a different URL
- **THEN** the request is refused with 401

#### Scenario: Revoked token
- **WHEN** a token is revoked in Django and used again
- **THEN** the very next request is refused with 401

#### Scenario: Misconfigured HTTP mode
- **WHEN** `--http` starts without the introspection credentials or with an `http://` public URL
- **THEN** it exits with an error naming the missing or invalid setting
