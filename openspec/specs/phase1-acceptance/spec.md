# phase1-acceptance Specification

## Purpose
The phone dictation checks that define a working Phase 1 (capture, keyword and tag search, edit, delete, tag limit) and the 7-day log that shows no notes were lost.
## Requirements
### Requirement: Every Phase 1 flow works by dictation from the phone
`docs/acceptance.md` SHALL list six checks, each done by dictating into a Claude chat on the phone with the Filaments connector on: capture a note, find it by keyword, find it by tag, edit it, delete it, and hit the tag limit. For each, it SHALL say what to dictate and what kind of reply passes. A check passes only if it can be finished without reading anything on screen beyond Claude's reply. A reply that would make no sense read aloud (a raw id, JSON, a traceback) is a failure.

#### Scenario: Capture
- **WHEN** Ross dictates "Save a note: buy 1 kilo of PLA for the shelf brackets, and check the printer nozzle. Tag it shopping and printing."
- **THEN** Claude confirms in one short sentence that the note was saved with those tags, and no id is read out as part of the sentence

#### Scenario: Find by keyword
- **WHEN** Ross asks "What did I say about shelf brackets?"
- **THEN** Claude finds the note just saved and summarizes it

#### Scenario: Find by tag
- **WHEN** Ross asks "Show my notes tagged shopping"
- **THEN** the note is in the results

#### Scenario: Edit
- **WHEN** Ross says "Change that note to say 2 kilos instead of 1"
- **THEN** Claude confirms the change, and searching again shows the new text

#### Scenario: Delete
- **WHEN** Ross says "Delete that note"
- **THEN** Claude confirms, and a keyword search no longer finds it

#### Scenario: Validation failure is speakable
- **WHEN** Ross asks for a note with ten tags
- **THEN** Claude either cuts it to 8 tags or relays a plain-language error such as "Tag limit is 8; got 10", and nothing is half-saved

### Requirement: A week of use is logged so lost notes can be found
`docs/acceptance.md` SHALL hold a 7-day log with one row per day: date, notes dictated, notes found again that evening, and issues. Each evening Ross asks Claude which notes were saved that day and compares the answer with what was dictated. A note counts as lost when Claude said it was saved but that evening search doesn't find it. A note also counts as lost when Claude's reply was unclear and the note isn't in the store. Step 11 is done when seven days in a row are logged with every dictated note found again.

#### Scenario: Clean day
- **WHEN** Ross dictated 3 notes during the day and all 3 are in the evening "notes I saved today" answer
- **THEN** the row reads 3 / 3 with no issues, and the day counts toward the seven

#### Scenario: Lost note
- **WHEN** Claude said a note was saved but the evening search can't find it
- **THEN** the row records it as lost, the doc's failure steps are followed (check `logs/django.log` and the MCP logs for that time), and the seven-day count starts over once the cause is fixed

#### Scenario: Outage during capture
- **WHEN** a dictation fails because the server is unreachable and Claude says so
- **THEN** it's logged as an issue rather than a lost note, because Ross knew it wasn't saved, and the uptime monitor should have alerted

