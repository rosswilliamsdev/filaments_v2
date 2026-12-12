# filament-api Specification

## Purpose
The HTTP routes for creating, getting, updating and soft-deleting single filaments under `/api/filaments`: status codes, single-transaction writes through the service module, readable JSON 404s, and a generic JSON 500 for unexpected errors. The MCP server is the API's only caller, so created filaments have source `claude`.
## Requirements
### Requirement: Create a filament
`POST /api/filaments` SHALL accept a `FilamentCreate` body, store the filament with source `claude`, and attach its normalized tags, creating any that don't exist. When `dictation` is sent, it SHALL store it as the filament's first dictation. It SHALL respond 201 with the filament as `FilamentOut`. The filament, its tags and its dictation SHALL be written in one transaction.

#### Scenario: Claude saves a note
- **WHEN** Claude posts title "Album cover ideas", body "Matte sleeve, hand-drawn type" and tags ["Music", "design"]
- **THEN** the response is 201 with a new id, source `claude`, tags `design` and `music`, and both timestamps set

#### Scenario: Claude saves a dictated note
- **WHEN** Claude posts a filament with `dictation` "um so matte sleeve, like, hand-drawn type"
- **THEN** the response is 201, the dictation is stored exactly as sent, and the response doesn't include it

#### Scenario: Existing tag is reused
- **WHEN** a tag `music` already exists and Claude creates a filament tagged "Music"
- **THEN** the filament is linked to the existing `music` tag and no second tag is created

#### Scenario: Caller sends a source
- **WHEN** a create request includes `"source": "web"`
- **THEN** the filament is stored with source `claude`

#### Scenario: Nine tags
- **WHEN** Claude posts a filament with 9 distinct tags
- **THEN** the response is 422, the error is located on `tags` with "Tag limit is 8; got 9", and nothing is stored

#### Scenario: Blank body
- **WHEN** Claude posts a filament whose body is only whitespace
- **THEN** the response is 422 with an error located on `body`

#### Scenario: Tag write fails
- **WHEN** attaching tags fails after the filament row is inserted
- **THEN** the filament row is not kept

### Requirement: Get a filament
`GET /api/filaments/{id}` SHALL respond 200 with the filament as `FilamentOut`, including `original_filename`. List and search results SHALL include `original_filename` for each filament as well. The API SHALL NOT serve the original file's bytes.

#### Scenario: Existing filament
- **WHEN** Claude gets a filament that exists
- **THEN** the response is 200 with its title, body, tags, source and timestamps, and no `deleted_at`

#### Scenario: Uploaded filament
- **WHEN** Claude gets a filament uploaded from `lease.pdf`
- **THEN** the response has source `upload` and `original_filename` `lease.pdf`

#### Scenario: Search results name the original
- **WHEN** Claude searches and an uploaded filament is among the results
- **THEN** that result's `original_filename` is set and the other results' are null

### Requirement: Update a filament
`PATCH /api/filaments/{id}` SHALL accept a `FilamentUpdate` body, change only the fields sent, and respond 200 with the updated `FilamentOut`. A tag list SHALL replace the filament's tags, and `tags: []` SHALL remove them all. A `dictation` SHALL be added as the filament's newest dictation, and earlier ones are left as they are. `updated_at` SHALL change whenever an update is applied, including one that only changes tags. The update SHALL run in one transaction.

#### Scenario: Title only
- **WHEN** Claude patches a filament with `{"title": "Album cover, v2"}`
- **THEN** the title changes and the body and tags are unchanged

#### Scenario: Replace tags
- **WHEN** a filament tagged `music` and `design` is patched with `{"tags": ["Art"]}`
- **THEN** its only tag is `art`

#### Scenario: Tags-only update moves updated_at
- **WHEN** a filament is patched with only `{"tags": ["music"]}`
- **THEN** its `updated_at` is later than before

#### Scenario: Addition with dictation
- **WHEN** a filament with one dictation is patched with a new `body` and `dictation`
- **THEN** the body changes and the filament has two dictations, the earlier one unchanged

#### Scenario: Dictation without a body
- **WHEN** Claude patches a filament with only `{"dictation": "also on wifi"}`
- **THEN** the response is 422 with "Send the new body with the dictation" and nothing changes

#### Scenario: Empty update
- **WHEN** Claude patches a filament with `{}`
- **THEN** the response is 422 with "Send at least one of title, body or tags"

### Requirement: Delete a filament
`DELETE /api/filaments/{id}` SHALL soft-delete the filament and respond 200 with the filament as it was, so the caller can name what was deleted. A soft-deleted filament SHALL then behave as missing for every route.

#### Scenario: Delete then get
- **WHEN** Claude deletes a filament titled "Album cover ideas"
- **THEN** the response is 200 with title "Album cover ideas", and a following get on the same id returns 404

#### Scenario: Delete twice
- **WHEN** Claude deletes a filament that is already soft-deleted
- **THEN** the response is 404

### Requirement: Missing filaments return a readable 404
Get, update and delete SHALL respond 404 with `{"detail": "No filament with that id"}` when the id does not exist, belongs to a soft-deleted filament, or is not a valid UUID.

#### Scenario: Soft-deleted filament
- **WHEN** Claude gets, patches or deletes a soft-deleted filament
- **THEN** the response is 404 with "No filament with that id"

#### Scenario: Malformed id
- **WHEN** Claude gets `/api/filaments/not-a-uuid`
- **THEN** the response is 404 with a JSON `detail`, not an HTML page

### Requirement: Unexpected errors return a generic JSON 500
Any unhandled exception in an API route SHALL produce a 500 response with a JSON `detail` containing a short generic message and no traceback or exception text. The full traceback SHALL be written to the log.

#### Scenario: Server fault during create
- **WHEN** the service raises an unexpected exception while Claude creates a filament
- **THEN** the response is 500 with a generic `detail`, and the traceback is logged

### Requirement: Timestamps are returned in the home timezone
Every API response containing a filament SHALL give `created_at` and `updated_at` as ISO 8601 datetimes in the home timezone (`FILAMENTS_TIMEZONE`) with their UTC offset. Stored values SHALL remain UTC.

#### Scenario: Chicago time with offset
- **WHEN** the home timezone is `America/Chicago` and Claude gets a filament created at 17:53:10 UTC on 2026-11-22
- **THEN** `created_at` is `2026-11-22T11:53:10-06:00` (to the second)

#### Scenario: Same instant
- **WHEN** a returned local timestamp is converted back to UTC
- **THEN** it equals the stored UTC value

