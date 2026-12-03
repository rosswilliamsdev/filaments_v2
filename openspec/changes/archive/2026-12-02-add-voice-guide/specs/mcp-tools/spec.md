# Spec Delta

## MODIFIED Requirements

### Requirement: Six tools map one-to-one onto API routes
The MCP server SHALL expose exactly these nine tools, each calling one API route with the service token:
- `create_filament` (POST `/api/filaments`)
- `search_filaments` (GET `/api/filaments`)
- `get_filament` (GET `/api/filaments/{id}`)
- `update_filament` (PATCH `/api/filaments/{id}`)
- `delete_filament` (DELETE `/api/filaments/{id}`)
- `list_tags` (GET `/api/tags`)
- `get_writing_guide` (GET `/api/guide`)
- `update_writing_guide` (PUT `/api/guide`)
- `list_dictations` (GET `/api/dictations`)

The server SHALL NOT access the database or import Django.

#### Scenario: Tool list
- **WHEN** a client lists the server's tools
- **THEN** it sees exactly the nine tools above, marked as follows:
  - read-only: `search_filaments`, `get_filament`, `list_tags`, `get_writing_guide` and `list_dictations`;
  - explicitly non-destructive, so saving never needs confirmation: `create_filament`;
  - destructive: `update_filament`, `delete_filament` and `update_writing_guide`.

#### Scenario: Token sent
- **WHEN** any tool calls the API
- **THEN** the request carries `Authorization: Bearer <FILAMENTS_API_TOKEN>`

### Requirement: Saving a note
`create_filament` SHALL accept an optional `dictation`, described as "The user's words exactly as received, before any cleanup. Leave out for notes the user didn't dictate." It SHALL validate its input with the shared `FilamentCreate` schema and create the filament. It SHALL reply with one speakable sentence naming the title and tags, followed by the id in brackets. The reply SHALL NOT repeat the dictation.

#### Scenario: Claude saves a dictated note
- **WHEN** Claude calls `create_filament` with title "Album cover ideas", a body, tags ["Music", "design"] and the user's dictation
- **THEN** the reply begins `Saved "Album cover ideas" with tags design and music.` and ends with the new id in brackets, and the dictation is stored with the note

#### Scenario: Note without tags
- **WHEN** Claude saves a note with no tags
- **THEN** the reply begins `Saved "<title>" with no tags.`

#### Scenario: Too many tags
- **WHEN** Claude calls `create_filament` with 9 distinct tags
- **THEN** the tool fails with "tags: Tag limit is 8; got 9" and no API request is sent

### Requirement: Reading, editing and deleting a note
`get_filament` SHALL reply with the title, local date and time, tags and the full body. `update_filament` SHALL accept an optional `dictation` (the words of this addition or change, exactly as received). It SHALL send only the fields Claude provided, validated with `FilamentUpdate`, and reply `Updated "<title>".` naming what changed. `delete_filament` SHALL reply `Deleted "<title>".`

#### Scenario: Read in full
- **WHEN** Claude gets a note
- **THEN** the reply includes the whole body, not an excerpt

#### Scenario: Change only the tags
- **WHEN** Claude calls `update_filament` with only `tags` ["art"]
- **THEN** only tags are sent, and the reply is `Updated "<title>": tags are now art.`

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
