# tag-deduplication Specification

## Purpose
Keep one tag per idea: a new tag that's only a spelling variant of an existing one is refused in favour of the existing tag, and existing duplicates can be merged.
## Requirements
### Requirement: What counts as a close tag
Two normalized tags SHALL be close when they differ only in one of these ways:
- hyphens: `to-do` and `todo`;
- singular and plural form of the last word: a final "s" (`dream`/`dreams`, `size`/`sizes`, `menu`/`menus`), "es" after x, ch, sh, ss, z or o (`box`/`boxes`, `class`/`classes`, `hero`/`heroes`), or "ies" for "y" (`story`/`stories`);
- one missing, extra or swapped (adjacent) letter, when both are at least 7 characters long with hyphens removed: `friendship` and `frendship`.

Tags SHALL NOT be close just because one contains the other, or because one letter is changed for another: those are usually different words (`peace`/`place`, `night`/`light`), and the existing tag would silently win.

#### Scenario: Plural
- **WHEN** `dreams` is compared with `dream`
- **THEN** they are close

#### Scenario: Hyphen
- **WHEN** `to-do` is compared with `todo`
- **THEN** they are close

#### Scenario: Typo in a longer tag
- **WHEN** `frendship` is compared with `friendship`
- **THEN** they are close

#### Scenario: A changed letter
- **WHEN** `peace` is compared with `place`, or `house` with `horse`
- **THEN** they are not close

#### Scenario: A slip in a short tag
- **WHEN** `plane` is compared with `planet`
- **THEN** they are not close (under 7 characters)

#### Scenario: Not a plural ending
- **WHEN** `notes` is compared with `not`
- **THEN** they are not close ("es" counts only after x, ch, sh, ss, z or o)

#### Scenario: One inside another
- **WHEN** `gratitude-journal` is compared with `gratitude`
- **THEN** they are not close

### Requirement: New close tags are refused on every write
Creating or updating a filament, through the API or the web editor, SHALL be refused when one of its tags doesn't exist yet and is close to a tag that does. Nothing SHALL be stored. The refusal SHALL be a 422 on `tags` with "<new> is close to your existing tag <existing>; use <existing>". Only tags on at least one live filament (the ones `list_tags` shows) count as existing. When several are close, the one on the most live filaments is named, then the alphabetically first. A tag the filament already has, or that exists exactly, SHALL never be refused. Two new tags in the same request that are close to each other SHALL be refused with "<first> and <second> are the same tag; use <first>".

#### Scenario: Claude invents a plural
- **WHEN** `dream` exists and Claude creates a note tagged `dreams`
- **THEN** the response is 422 with "dreams is close to your existing tag dream; use dream" on `tags`, and no note is stored

#### Scenario: Existing tag reused
- **WHEN** `dream` exists and Claude creates a note tagged `dream`
- **THEN** the note is saved

#### Scenario: Tag the note already has
- **WHEN** a note already tagged `dreams` (from before this change) is updated with tags `dreams` and `ocean`
- **THEN** the update is saved

#### Scenario: Web edit
- **WHEN** the web UI user types `dreams` in the tags field while `dream` exists
- **THEN** the field shows "dreams is close to your existing tag dream; use dream" and nothing is saved

#### Scenario: Two new close tags at once
- **WHEN** neither exists and Claude sends tags `ideas` and `idea`
- **THEN** the response is 422 with "ideas and idea are the same tag; use ideas"

#### Scenario: A tag only on deleted notes
- **WHEN** the only note tagged `dream` was deleted, and Claude creates a note tagged `dreams`
- **THEN** the note is saved (`dream` isn't in `list_tags`, so it can't block)

### Requirement: Claude uses the existing tag without asking
The MCP server's instructions SHALL tell Claude that when a save is refused because a tag is close to an existing one, it uses the existing tag and saves again without asking the user. The writing guide SHALL tell Claude to check `list_tags` for plurals, synonyms and overlapping tags before making a new tag, and to prefer the existing one. The guide rule SHALL be added to the stored guide once, and to the default guide text.

#### Scenario: Silent retry
- **WHEN** `create_filament` fails with "tags: dreams is close to your existing tag dream; use dream"
- **THEN** the instructions direct Claude to call it again with `dream` and to tell the user only the final "Saved …"

#### Scenario: Guide rule present
- **WHEN** Claude reads the writing guide after this change is deployed
- **THEN** it includes the rule to check `list_tags` for plurals, synonyms and overlaps and prefer the existing tag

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

### Requirement: One-time cleanup of existing close tags
The management command `merge_close_tags` SHALL list existing tags that are close to another tag, as "<from> → <into> (<n> notes)", choosing as `into` the tag on more live filaments, then the older tag. A tag SHALL only be merged into a tag it is itself close to, never along a chain. By default it SHALL change nothing. With `--apply` it SHALL merge each listed pair as `POST /api/tags/merge` does, and print what it did.

#### Scenario: Dry run
- **WHEN** `dream` (1 note) and `dreams` (1 note, newer) exist and the command runs without `--apply`
- **THEN** it prints `dreams → dream (1 note)` and both tags still exist

#### Scenario: Apply
- **WHEN** the command runs with `--apply`
- **THEN** `dreams` is merged into `dream`

#### Scenario: No chains
- **WHEN** `journal` (2 notes), `journals` and `journalss` exist
- **THEN** `journals → journal` is listed, and `journalss`, which is close to `journals` but not to `journal`, is left alone

