## MODIFIED Requirements

### Requirement: Read shapes
`FilamentOut` SHALL contain `id`, `title`, `body`, `tags` (a list of tag names), `source` (`claude`, `web` or `upload`), `original_filename` (the uploaded file's name, or null when the filament has no original), `created_at` and `updated_at`, and SHALL NOT contain `deleted_at`. `TagWithCount` SHALL contain `name` and `count`. `FilamentList` SHALL contain `items`, `total`, `limit` and `offset`. All shapes SHALL be flat (no nested objects other than lists of `FilamentOut` or of tag names).

#### Scenario: Output omits deletion state
- **WHEN** a filament is serialized as `FilamentOut`
- **THEN** the result has no `deleted_at` field and tags are plain strings

#### Scenario: Uploaded filament
- **WHEN** a filament uploaded from `lease.pdf` is serialized as `FilamentOut`
- **THEN** `source` is `upload` and `original_filename` is `lease.pdf`

#### Scenario: Filament without an original
- **WHEN** a filament Claude saved is serialized as `FilamentOut`
- **THEN** `original_filename` is null
