# tag-themes Specification

## Purpose
Named groups of tags kept by Claude and the user: each tag in one theme or marked loose, at most 12 themes with fixed colours, new tags themed by Claude without asking when a save reply says "No theme yet", and renames or moves only after the user says yes.
## Requirements
### Requirement: Themes group tags
A theme SHALL be a named group of tags. Each tag SHALL be in at most one theme. A tag SHALL instead be markable **loose**: deliberately in no theme, for tags that say what kind of note something is rather than what it's about (e.g. `journal`, `todo`). A tag is *unthemed* when it has no theme and isn't loose. A loose tag SHALL NOT have a theme. Theme names SHALL be trimmed, 1–40 characters, kept as written (e.g. "Night"), and unique ignoring case. There SHALL be at most 12 themes. A theme SHALL be deleted when its last tag leaves it. A theme none of whose tags is on a live filament shows nowhere (not in `list_tags` or `/graph`), so before any theme is created or renamed such themes SHALL be deleted (their tags keep no theme): they never count toward the 12 or block a name. Theme writes SHALL be serialized, so parallel calls (Claude makes them) never fail or pick the same colour slot. Each theme SHALL keep a colour slot, chosen when it's created as the lowest slot no other theme holds, so a theme's colour doesn't change when other themes come and go.

#### Scenario: One theme per tag
- **WHEN** `dreams` is in "Night" and is put in "Spirit"
- **THEN** `dreams` is in "Spirit" only

#### Scenario: Empty theme removed
- **WHEN** the only tag in "Music" is moved to another theme
- **THEN** the theme "Music" no longer exists

#### Scenario: Themes with no live notes don't count
- **WHEN** 12 themes exist, the notes behind 3 of them are deleted, and Claude sets a tag's theme to a new name
- **THEN** the 3 hidden themes are deleted and the new theme is created

#### Scenario: Parallel first themes
- **WHEN** no theme exists and Claude sets four tags to four new themes in parallel calls
- **THEN** all four succeed, each theme with its own colour slot

#### Scenario: Colours stay put
- **WHEN** "Night" holds colour slot 2 and the theme in slot 1 is deleted
- **THEN** "Night" keeps slot 2, and the next new theme gets slot 1

### Requirement: Set the theme of tags
`POST /api/themes/assign` SHALL accept `tags` (1–20 names, normalized with the tag rules) and either a `theme` name or `loose: true`. Every tag MUST already exist. With a `theme`, it SHALL put each tag in that theme, creating the theme when no theme has that name (ignoring case) and using the existing theme's own spelling when one does. With `loose`, it SHALL clear each tag's theme and mark it loose. It SHALL run in one transaction and respond with the theme (or loose) and the tags. The MCP tool `set_tag_theme(tags, theme?)` SHALL call it, treating a missing `theme` as loose. It SHALL be marked non-destructive and idempotent, so calling it never needs the user's confirmation. It SHALL reply `Put ocean and fear in Night.` or `Marked journal as loose.`

#### Scenario: Existing theme
- **WHEN** Claude calls `set_tag_theme` with tags ["ocean"] and theme "night", and a theme "Night" exists
- **THEN** `ocean` is in "Night" and the reply is `Put ocean in Night.`

#### Scenario: New theme
- **WHEN** Claude calls `set_tag_theme` with tags ["lyrics", "songwriting"] and theme "Music", and no such theme exists
- **THEN** the theme "Music" is created with both tags

#### Scenario: Loose
- **WHEN** Claude calls `set_tag_theme` with tags ["journal"] and no theme
- **THEN** `journal` has no theme, is loose, and the reply is `Marked journal as loose.`

#### Scenario: Unknown tag
- **WHEN** Claude calls `set_tag_theme` with tags ["oceans"] and no tag `oceans` exists
- **THEN** the tool fails with "There's no tag oceans" and nothing changes

#### Scenario: Too many themes
- **WHEN** 12 themes exist and Claude sets a tag's theme to a 13th name
- **THEN** the tool fails with "There are already 12 themes; use one of them" and nothing changes

#### Scenario: Name too long
- **WHEN** Claude sets a theme name of 41 characters
- **THEN** the tool fails with "theme: Theme names are at most 40 characters" and no API request is sent

### Requirement: Rename a theme
`POST /api/themes/rename` SHALL accept `theme` and `new_name` (theme name rules). The theme MUST exist, matched ignoring case. Another theme MUST NOT already have `new_name`, but a change of case alone is allowed. The MCP tool `rename_theme(theme, new_name)` SHALL call it, be marked destructive, and reply `Renamed Night to The Deep.` Its description and the server instructions SHALL say to read the rename back and call it only after the user says yes.

#### Scenario: Rename
- **WHEN** Claude renames "Night" to "The Deep"
- **THEN** the theme's tags and colour are unchanged and its name is "The Deep"

#### Scenario: Name taken
- **WHEN** Claude renames "Night" to "spirit" and a theme "Spirit" exists
- **THEN** the tool fails with "There's already a theme Spirit; move the tags instead" and nothing changes

#### Scenario: Unknown theme
- **WHEN** Claude renames "Nite"
- **THEN** the tool fails with "There's no theme Nite"

### Requirement: Save replies name unthemed tags
`FilamentOut` SHALL include `unthemed_tags`: the filament's tags that are unthemed, sorted. When it isn't empty, the `create_filament` and `update_filament` replies SHALL add `No theme yet: <tags>.` after the existing sentence and before the id. Loose tags and themed tags SHALL NOT be named. Web edits and uploads SHALL show nothing about themes.

#### Scenario: A new tag on capture
- **WHEN** Claude saves a note tagged `dreams` (in "Night") and `ocean` (new)
- **THEN** the reply is `Saved "<title>" with tags dreams and ocean. No theme yet: ocean.` followed by the id

#### Scenario: All tags themed or loose
- **WHEN** Claude saves a note tagged `journal` (loose) and `dreams` (in "Night")
- **THEN** the reply has no "No theme yet" sentence

### Requirement: Claude themes new tags silently and tidies only with a yes
The MCP server's instructions SHALL tell Claude:
- when a reply says "No theme yet", to call `set_tag_theme` for those tags right away: put each in the existing theme from `list_tags` that fits best, start a new theme when none fits, or mark it loose when it names a kind of note rather than a topic. Don't ask the user and don't mention themes to them;
- to move a tag that already has a theme or is loose, or to rename a theme, only when the user asks (e.g. "tidy my themes"): read the proposed changes back in a sentence or two and make them only after the user says yes.

#### Scenario: Silent theming
- **WHEN** `create_filament` replies "… No theme yet: ocean."
- **THEN** the instructions direct Claude to call `set_tag_theme` for `ocean` and tell the user only the "Saved …" result

#### Scenario: Tidy on request
- **WHEN** the user asks Claude to tidy their themes
- **THEN** the instructions direct Claude to list the proposed renames and moves and call `rename_theme` or `set_tag_theme` only after the user agrees

