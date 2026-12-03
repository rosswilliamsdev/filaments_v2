# original-dictations Specification

## Purpose
Keep the user's exact words with every note made from dictation, so their voice is on record. Used to check how well Claude keeps it, and shown read-only in the web UI.

## Requirements

### Requirement: Dictations are stored with their filament
A filament SHALL have zero or more dictations, oldest first. Each holds the text exactly as sent (up to 20,000 characters, never blank) and when it was received. A dictation SHALL be added only by creating or updating a filament through the API with `dictation`. Dictations SHALL never be edited or removed on their own. They SHALL go away only when their filament is hard-deleted. Web UI edits SHALL never add one.

#### Scenario: Capture with dictation
- **WHEN** Claude creates a filament with `dictation` "so um the feed kind of feels slow"
- **THEN** the filament has one dictation with exactly that text and the time it was received

#### Scenario: Addition with dictation
- **WHEN** Claude updates that filament with a new body and `dictation` "also it's slow on wifi"
- **THEN** the filament has two dictations, the first unchanged and the new one second

#### Scenario: Not dictated
- **WHEN** Claude creates a filament without `dictation`
- **THEN** the filament has no dictations

#### Scenario: Blank
- **WHEN** Claude sends a `dictation` of only whitespace
- **THEN** the request is rejected with "Dictation can't be empty" on `dictation` and nothing is stored

#### Scenario: Too long
- **WHEN** Claude sends a `dictation` of 20,001 characters
- **THEN** the request is rejected with "Dictation is too long (20,000 characters max); save the note without it" on `dictation`, and nothing is stored

#### Scenario: Purge
- **WHEN** the 30-day purge hard-deletes a filament
- **THEN** its dictations are deleted with it

### Requirement: Dictations are not searched
Keyword search SHALL match only titles, bodies and tag names, never dictation text. Search results and `FilamentOut` SHALL NOT include dictations.

#### Scenario: Word only in the dictation
- **WHEN** a filament's dictation contains "wifi" but its title, body and tags don't
- **THEN** searching for "wifi" does not find it

### Requirement: Listing dictations for a voice check
`GET /api/dictations` SHALL list the most recently received dictations, newest first. It SHALL accept `limit` (1–20, default 5) and `offset`, and SHALL skip soft-deleted filaments. Each item SHALL give the filament's id, title and current body, and the dictation's text and time. The MCP tool `list_dictations(limit, offset)` SHALL call it. It SHALL be marked read-only and SHALL reply with one block per item: the title, the date and time, "What you said:" with the dictation, "The note:" with the body, and the filament id in brackets. With none, it SHALL reply "No dictations saved yet."

#### Scenario: Claude runs a voice check
- **WHEN** the user asks Claude to check how it's been keeping their voice, and Claude calls `list_dictations`
- **THEN** each block shows what the user said beside what the note now says, so Claude can compare them and suggest guide changes for the user to approve

#### Scenario: Nothing yet
- **WHEN** no filament has a dictation
- **THEN** the reply is "No dictations saved yet."

#### Scenario: Deleted note
- **WHEN** a filament with a dictation is soft-deleted
- **THEN** its dictation no longer appears in the list

### Requirement: "What I said" in the web UI
When an open filament has dictations, the detail pane SHALL show a closed "What I said" section below the body. Opened, it SHALL list each dictation oldest first, with its date and time in the home timezone, as plain text with line breaks kept (not rendered as Markdown). The section SHALL be read-only, including while the filament is being edited. A filament with no dictations SHALL show no such section.

#### Scenario: Open the section
- **WHEN** the web UI user opens a filament captured from dictation and then opens "What I said"
- **THEN** they see the exact words they dictated with the date and time, and nothing there can be edited

#### Scenario: Note with an addition
- **WHEN** the filament has a capture and a later addition
- **THEN** "What I said" lists both, oldest first, each with its own date and time

#### Scenario: Not dictated
- **WHEN** the web UI user opens a filament with no dictations
- **THEN** there is no "What I said" section
