# Spec Delta

## MODIFIED Requirements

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
