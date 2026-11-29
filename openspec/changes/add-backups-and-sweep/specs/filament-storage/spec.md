## ADDED Requirements

### Requirement: Soft-deleted filaments are purged after 30 days
The system SHALL provide a `purge_deleted_filaments` management command. It SHALL permanently delete every filament whose `deleted_at` is more than 30 days before the time it runs, along with that filament's tag links. It SHALL NOT delete active filaments, filaments soft-deleted 30 days ago or less, or any tags (tags with no remaining filaments stay in the table, hidden by the tag list). It SHALL print how many filaments it deleted. With `--dry-run` it SHALL print how many it would delete and change nothing. Running it twice in a row SHALL be safe.

#### Scenario: Old deletion purged
- **WHEN** a filament tagged `music` was soft-deleted 31 days ago and the command runs
- **THEN** the filament row and its link to `music` are gone, the `music` tag still exists, and the command prints "Purged 1 filament"

#### Scenario: Recent deletion kept
- **WHEN** a filament was soft-deleted 29 days ago and the command runs
- **THEN** the filament is still in the unfiltered (`all_objects`) query with `deleted_at` set

#### Scenario: Active filaments untouched
- **WHEN** the command runs while there are active filaments created years ago
- **THEN** none of them are deleted

#### Scenario: Dry run
- **WHEN** two filaments were soft-deleted 40 days ago and the command runs with `--dry-run`
- **THEN** it prints "Would purge 2 filaments" and both rows remain

#### Scenario: Nothing to purge
- **WHEN** no filament was soft-deleted more than 30 days ago
- **THEN** the command prints "Purged 0 filaments" and exits successfully
