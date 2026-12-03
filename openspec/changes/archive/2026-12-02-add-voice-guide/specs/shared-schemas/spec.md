# Spec Delta

## MODIFIED Requirements

### Requirement: Creating a filament
`FilamentCreate` SHALL accept:
- `title`: required, trimmed, 1–200 characters after trimming;
- `body`: required, must contain non-whitespace, stored as sent;
- `tags`: optional, default none;
- `dictation`: optional; when sent it must contain non-whitespace, is at most 20,000 characters, and is kept exactly as sent (not trimmed).

It SHALL NOT accept `source`; the server sets it.

#### Scenario: Valid capture
- **WHEN** Claude sends title "Album cover ideas", body "Matte sleeve, hand-drawn type" and tags ["Music", "design"]
- **THEN** validation passes with tags `music` and `design`

#### Scenario: Dictation kept as sent
- **WHEN** Claude sends a dictation "  um so, like, matte sleeve\n"
- **THEN** validation passes and the dictation is exactly "  um so, like, matte sleeve\n"

#### Scenario: Blank dictation
- **WHEN** Claude sends a dictation of only whitespace
- **THEN** the request is rejected with a validation error on `dictation`

#### Scenario: Blank body
- **WHEN** Claude sends a title and a body of only whitespace
- **THEN** the request is rejected with a validation error on `body`

#### Scenario: Title over 200 characters
- **WHEN** Claude sends a 201-character title
- **THEN** the request is rejected with a validation error on `title`

#### Scenario: Caller tries to set source
- **WHEN** a request includes `"source": "web"`
- **THEN** the field is ignored and does not reach the server's write logic

### Requirement: Updating a filament only changes the fields sent
`FilamentUpdate` SHALL treat every field as optional, and an omitted field SHALL mean "leave unchanged".
- `tags: []` SHALL clear all tags, and a tag list SHALL replace the whole set.
- `dictation` follows the same rules as in `FilamentCreate`, and SHALL be accepted only together with `body`. Otherwise the update is rejected with "Send the new body with the dictation".
- `title`, `body`, `tags` or `dictation` sent as `null` SHALL be rejected.
- An update that sends none of `title`, `body` or `tags` SHALL be rejected with the message "Send at least one of title, body or tags".

The schema SHALL report which fields were sent.

#### Scenario: Change only the title
- **WHEN** Claude sends `{"title": "Album cover, v2"}`
- **THEN** only `title` is reported as sent, and body and tags are left unchanged

#### Scenario: Clear tags
- **WHEN** Claude sends `{"tags": []}`
- **THEN** `tags` is reported as sent with an empty list

#### Scenario: Body with dictation
- **WHEN** Claude sends a `body` and a `dictation`
- **THEN** both are reported as sent

#### Scenario: Dictation alone
- **WHEN** Claude sends only `{"dictation": "also on wifi"}`
- **THEN** the request is rejected with "Send the new body with the dictation"

#### Scenario: Null title
- **WHEN** Claude sends `{"title": null}`
- **THEN** the request is rejected with a validation error on `title`

#### Scenario: Empty update
- **WHEN** Claude sends `{}`
- **THEN** the request is rejected with "Send at least one of title, body or tags"

## ADDED Requirements

### Requirement: Guide and dictation shapes
The shared package SHALL define the guide's read shape (text, version), its update shape (text: non-blank, at most 4,000 characters; version: required), and the dictation list item (filament id, title, body, dictation text, received time) with its list parameters (`limit` 1–20, default 5; `offset` ≥ 0). The API and the MCP tools SHALL both use these shapes.

#### Scenario: Guide update too long
- **WHEN** an update sends 4,001 characters of text
- **THEN** validation fails on `text` with "The guide is too long (4,000 characters max)"

#### Scenario: Dictation list limit
- **WHEN** a request asks for `limit` 21
- **THEN** validation fails on `limit`
