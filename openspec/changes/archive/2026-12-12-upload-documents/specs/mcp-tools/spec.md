## MODIFIED Requirements

### Requirement: Reading, editing and deleting a note
`get_filament` SHALL reply with the title, local date and time, tags and the full body. When the note was uploaded, the reply SHALL also include the line `Uploaded from <filename>.` before the body. `update_filament` SHALL accept an optional `dictation` (the words of this addition or change, exactly as received). It SHALL send only the fields Claude provided, validated with `FilamentUpdate`, and reply `Updated "<title>".` naming what changed. Updating an uploaded note SHALL keep its source and original file. `delete_filament` SHALL reply `Deleted "<title>".`

#### Scenario: Read in full
- **WHEN** Claude gets a note
- **THEN** the reply includes the whole body, not an excerpt

#### Scenario: Read an uploaded note
- **WHEN** Claude gets a note uploaded from `lease.pdf`
- **THEN** the reply includes `Uploaded from lease.pdf.` and the whole body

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
