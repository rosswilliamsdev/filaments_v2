## RENAMED Requirements

- FROM: `### Requirement: Claude themes new tags silently and tidies only with a yes`
- TO: `### Requirement: Claude tidies themes after every save`

## MODIFIED Requirements

### Requirement: Rename a theme
`POST /api/themes/rename` SHALL accept `theme` and `new_name` (theme name rules). The theme MUST exist, matched ignoring case. Another theme MUST NOT already have `new_name`, but a change of case alone is allowed. The MCP tool `rename_theme(theme, new_name)` SHALL call it and reply `Renamed Night to The Deep.` It SHALL be marked non-destructive and idempotent, so calling it never needs the user's confirmation. Its description SHALL NOT tell Claude to ask the user first.

#### Scenario: Rename
- **WHEN** Claude renames "Night" to "The Deep"
- **THEN** the theme's tags and colour are unchanged and its name is "The Deep"

#### Scenario: Name taken
- **WHEN** Claude renames "Night" to "spirit" and a theme "Spirit" exists
- **THEN** the tool fails with "There's already a theme Spirit; move the tags instead" and nothing changes

#### Scenario: Unknown theme
- **WHEN** Claude renames "Nite"
- **THEN** the tool fails with "There's no theme Nite"

#### Scenario: No confirmation
- **WHEN** a client lists the tools
- **THEN** `rename_theme` is marked not destructive and idempotent

### Requirement: Claude tidies themes after every save
The MCP server's instructions SHALL tell Claude, after every `create_filament` or `update_filament`, to tidy the themes without asking the user:
- to put each tag a reply lists as "No theme yet" in the existing theme from `list_tags` that fits best, start a new theme when none fits, or mark it loose when it names a kind of note (e.g. `journal`, `todo`) rather than a topic;
- also to move tags that already have a theme or are loose, start themes and rename themes, with `set_tag_theme` and `rename_theme`, when that clearly makes the groups better, keeping themes stable rather than changing them for small gains;
- to work from a current `list_tags` reply (one from just before the save will do; otherwise call `list_tags` again, since themes can change on the web), so it never recreates a theme the user renamed;
- when a new theme is refused because there are already 12, to use the existing theme that fits best instead;
- not to mention themes to the user, so the reply to a capture is only the save result.

When the user asks Claude to tidy their themes, the instructions SHALL tell it to do the same without asking, then say in a sentence what changed. `set_tag_theme`'s description SHALL NOT tell Claude to ask before moving a tag. Merging tags SHALL still need a read-back and a yes.

#### Scenario: New tag themed silently
- **WHEN** `create_filament` replies "… No theme yet: ocean."
- **THEN** the instructions direct Claude to call `set_tag_theme` for `ocean` and tell the user only the "Saved …" result

#### Scenario: Themed tag moved silently
- **WHEN** Claude saves a note and `list_tags` shows `fear` in "Music" while every note with `fear` is about dreams, in "Night"
- **THEN** the instructions allow Claude to move `fear` to "Night" without asking, and the user hears only the "Saved …" result

#### Scenario: Tidy on request
- **WHEN** the user asks Claude to tidy their themes
- **THEN** the instructions direct Claude to make the renames and moves without asking and then say what changed in a sentence

#### Scenario: Merging still asks
- **WHEN** a tidy finds two tags that mean the same thing
- **THEN** the instructions still require Claude to read the merge back and hear yes before calling `merge_tags`

#### Scenario: Themes changed on the web
- **WHEN** Claude saw "Night" in `list_tags` earlier in a conversation, the user renamed it to "The Deep" on `/graph`, and Claude then updates a note
- **THEN** the instructions direct Claude to call `list_tags` again before tidying, so it uses "The Deep" and doesn't start a new "Night"

#### Scenario: Theme cap reached
- **WHEN** there are 12 themes and a new tag fits none of them well
- **THEN** the instructions direct Claude to put it in the existing theme that fits best, and the user still hears only the save result
