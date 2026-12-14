## MODIFIED Requirements

### Requirement: Merge one tag into another
`POST /api/tags/merge` SHALL accept `from_tag` and `into_tag`, both normalized; both MUST exist and differ. It SHALL move every filament (live and soft-deleted) from `from_tag` to `into_tag`, keeping one link when a filament has both, delete `from_tag`, and respond with both names and how many live filaments changed. `into_tag` SHALL keep its theme, or its loose mark. When it has neither, it SHALL take `from_tag`'s theme or loose mark. A theme left with no tags SHALL be deleted. It SHALL run in one transaction. The MCP tool `merge_tags(from_tag, into_tag)` SHALL call it, be marked destructive, and reply `Merged "<from>" into "<into>": <n> note(s) changed.` Its description and the server instructions SHALL say to read the merge back and call it only after the user says yes.

#### Scenario: Merge
- **WHEN** Claude merges `dreams` into `dream`, and one note has `dreams`
- **THEN** that note is tagged `dream`, the tag `dreams` no longer exists, and the reply is `Merged "dreams" into "dream": 1 note changed.`

#### Scenario: Note had both
- **WHEN** a note has both `dreams` and `dream`, and `dreams` is merged into `dream`
- **THEN** the note has `dream` once and its tag count drops by one

#### Scenario: Theme carried over
- **WHEN** `dreams` is in "Night", `dream` has no theme, and `dreams` is merged into `dream`
- **THEN** `dream` is in "Night"

#### Scenario: Target keeps its theme
- **WHEN** `dreams` is in "Night", `dream` is in "Spirit", and `dreams` is merged into `dream`
- **THEN** `dream` stays in "Spirit", and "Night" is deleted if it has no other tags

#### Scenario: Unknown tag
- **WHEN** Claude merges `dreamz` into `dream` and `dreamz` doesn't exist
- **THEN** the tool fails with "There's no tag dreamz" and nothing changes

#### Scenario: Same tag
- **WHEN** Claude merges `dream` into `dream`
- **THEN** the tool fails with "Those are the same tag"
