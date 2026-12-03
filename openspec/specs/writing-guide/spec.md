# writing-guide Specification

## Purpose
One short guide, stored in Filaments, that Claude follows whenever it writes or changes a note, so notes keep the user's voice. Changed only with the user's confirmation, from chat or the web UI.

## Requirements

### Requirement: One stored writing guide
Filaments SHALL store exactly one writing guide: Markdown text of at most 4,000 characters, plus a version that changes on every save. The guide SHALL never be empty. On a fresh install it SHALL hold the default rules (see "The default guide").

#### Scenario: Fresh install
- **WHEN** the database is migrated for the first time
- **THEN** the guide exists and holds the default rules

#### Scenario: Guide too long
- **WHEN** a save sends 4,001 characters
- **THEN** it is rejected with "The guide is too long (4,000 characters max)" and the stored guide is unchanged

#### Scenario: Empty guide
- **WHEN** a save sends only whitespace
- **THEN** it is rejected with "The guide can't be empty"

### Requirement: Reading the guide
`GET /api/guide` SHALL respond 200 with the guide's text and version, behind the service token. The MCP tool `get_writing_guide` SHALL call it and reply with the guide text followed by the version in brackets. It SHALL be marked read-only.

#### Scenario: Claude reads the guide
- **WHEN** Claude calls `get_writing_guide`
- **THEN** the reply is the whole guide text, ending with `[version <version>]`

#### Scenario: No token
- **WHEN** `GET /api/guide` is requested without the service token
- **THEN** the response is 401

### Requirement: Changing the guide without overwriting other changes
`PUT /api/guide` SHALL accept the new text and the version it was based on. If the version is not the current one, it SHALL respond 409 and store nothing. Otherwise it SHALL store the text and respond 200 with the new version. The MCP tool `update_writing_guide(text, version)` SHALL call it, reply `Updated the writing guide.` on success, and on a 409 fail with "The guide changed since you read it. Read it again, then make the change." The tool SHALL be marked destructive.

#### Scenario: Claude adds a rule after the user confirms
- **WHEN** Claude calls `update_writing_guide` with the guide plus a new rule and the version it just read
- **THEN** the guide is saved and the reply is `Updated the writing guide.`

#### Scenario: Edited in the web UI meanwhile
- **WHEN** the user saved the guide in the web UI after Claude read it, and Claude then calls `update_writing_guide` with the older version
- **THEN** the tool fails with "The guide changed since you read it. Read it again, then make the change." and the web UI's text is kept

### Requirement: Claude follows the guide and changes it only with consent
The MCP server's instructions SHALL tell Claude:
- to read the guide with `get_writing_guide` before its first write in a conversation, and follow it;
- to pass the user's words unchanged as `dictation` when a note comes from what they said;
- to change the guide only after reading the change back to the user in one sentence and hearing a yes.

The instructions SHALL keep two rules even if the guide isn't read: notes are written in the first person and never mention Claude.

#### Scenario: Instructions point to the guide
- **WHEN** a client connects to the MCP server
- **THEN** the server instructions name `get_writing_guide`, `dictation`, and the read-back-and-confirm rule for guide changes

### Requirement: The default guide
The guide seeded on a fresh install SHALL contain these rules, in short plain sentences:
- **Cleanup:** remove "um", "uh", filler "like", stutters, false starts and spoken corrections ("scratch that", "I mean"); keep the user's wording otherwise, including hedges such as "kind of", "honestly" and "bugs me"; never reword, smooth or summarise.
- **Voice:** first person, never mention Claude, no sign-offs.
- **Shape:**
  - one dictation is one note, never split;
  - add structure where it helps (headings in long notes, bold, bullets) while sentences stay as said;
  - titles are plain descriptive labels;
  - to-do lists carry their date.
- **Changing a note:** "add to a note" appends the new words at the end and leaves earlier text untouched; the note is woven together only when the user asks.
- **Tags and dates:** reuse existing tags from `list_tags`, at most 8, several on longer notes; dates are YYYY-MM-DD in the user's local time.
- **Deleting:** only when the user explicitly asks.
- **Voice examples:** a section for 2–3 short quotes of how the user talks, empty until a voice check fills it.

#### Scenario: Seeded rules present
- **WHEN** Claude reads the guide on a fresh install
- **THEN** it includes the cleanup rule that keeps hedges, "one dictation is one note", "append by default", and a voice examples section

### Requirement: The guide page in the web UI
`/guide` SHALL need a session like every web UI page. It SHALL show the guide rendered from Markdown with the same safe rendering as filaments, and an Edit control that turns it into one text field with Save and Cancel. Save SHALL send the version shown. A stale version SHALL keep the user's text on screen with the message "The guide was changed elsewhere. Copy your text, then press Cancel to see it." Too long or empty text SHALL be refused with the message next to the field. A Save from a browser whose session has ended SHALL store nothing and SHALL give the form back with the user's text and "You're signed out, so this wasn't saved. Copy your text, then sign in again." instead of redirecting to the login page. After any refused save, leaving the page SHALL still ask first. The header SHALL link to `/guide`.

#### Scenario: User edits the guide
- **WHEN** the signed-in user opens `/guide`, presses Edit, adds a rule and presses Save
- **THEN** the page shows the rendered guide with the new rule, and Claude's next `get_writing_guide` returns it

#### Scenario: Claude changed it meanwhile
- **WHEN** Claude updated the guide after the page was opened, and the user then presses Save
- **THEN** nothing is saved, the user's text stays in the field, and the page says "The guide was changed elsewhere. Copy your text, then press Cancel to see it."

#### Scenario: Session ended while editing
- **WHEN** the user's session has ended and they press Save on the guide
- **THEN** nothing is saved, their text stays in the field with "You're signed out, so this wasn't saved. Copy your text, then sign in again.", and leaving the page asks first

#### Scenario: Signed out
- **WHEN** a signed-out browser opens `/guide`
- **THEN** it is redirected to the login page with `/guide` as `next`
