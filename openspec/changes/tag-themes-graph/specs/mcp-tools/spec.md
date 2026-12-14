## MODIFIED Requirements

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
  - explicitly non-destructive, so they never need confirmation: `create_filament` and `set_tag_theme` (which is also idempotent);
  - destructive: `update_filament`, `delete_filament`, `merge_tags`, `rename_theme` and `update_writing_guide`.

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
