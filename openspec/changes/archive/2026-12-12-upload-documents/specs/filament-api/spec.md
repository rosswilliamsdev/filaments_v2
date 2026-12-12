## MODIFIED Requirements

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
