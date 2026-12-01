## MODIFIED Requirements

### Requirement: Web UI pages need a session
Every web UI page SHALL require a signed-in Django session. A signed-out visitor SHALL be redirected to `/accounts/login/` with the page they asked for as `next`, and returned to it after signing in. A signed-out HTMX `GET` SHALL instead get a response that makes the browser load the login page as a whole page (`HX-Redirect`), never the login form swapped into part of the page. A signed-out HTMX request with any other method (a save or a delete) SHALL get status 401 and change nothing, so the page and any unsaved text stay as they are. The web UI SHALL NOT accept the API's service token or an OAuth access token in place of a session.

#### Scenario: Signed out
- **WHEN** a signed-out visitor opens `/`
- **THEN** they are redirected to `/accounts/login/?next=/`

#### Scenario: Sign in and come back
- **WHEN** they sign in on that page
- **THEN** they land on `/` and see the shell

#### Scenario: Bearer token is not a session
- **WHEN** a request for `/` carries `Authorization: Bearer <service token>` and no session
- **THEN** it is redirected to the login page like any signed-out visitor

#### Scenario: Session expired while the page was open
- **WHEN** the web UI user types in the search box after their session has ended
- **THEN** the browser goes to the login page (with `next` set to the feed URL), and after signing in they are back on that feed

#### Scenario: Session expired while editing
- **WHEN** a save is sent after the session has ended
- **THEN** the response is 401 without a redirect, the filament is unchanged, and the editor keeps the text and says it is signed out

### Requirement: Shared design tokens and assets
Every web UI page, including the login page, SHALL be styled by one built stylesheet whose colours, fonts, type scale, radii, shadows and motion come from a single token definition matching `docs/design-system.md`. Fonts, HTMX and the web UI's own script SHALL be served from the site's own static files at pinned versions; pages SHALL NOT load scripts, styles or fonts from other origins. The UI SHALL be light only.

#### Scenario: Shell loads its assets
- **WHEN** a signed-in user opens `/`
- **THEN** the page links the built stylesheet, HTMX and the editor script from `/static/`, and every asset it references is served with status 200

#### Scenario: No third-party requests
- **WHEN** any web UI page or the login page is rendered
- **THEN** none of its `<script>`, `<link>` or `@font-face` URLs point to another origin

## ADDED Requirements

### Requirement: Edit a filament in place
The detail pane SHALL have an "Edit" control that, without leaving the page or changing the URL, shows the open filament's title, tags and Markdown body as editable fields in the same pane, and a "Done" control that returns to the rendered view showing what was saved. Tags SHALL be edited as one text field of comma-separated names. The web UI SHALL NOT create filaments.

#### Scenario: Start editing
- **WHEN** the web UI user opens "Shelf brackets" and presses Edit
- **THEN** the pane shows a title field with "Shelf brackets", a tags field with its tags separated by commas, and a body field with the raw Markdown, and the URL is unchanged

#### Scenario: Done
- **WHEN** they change the body, wait for "Saved" and press Done
- **THEN** the pane shows the rendered new body

#### Scenario: Deleted before editing
- **WHEN** Edit is pressed for a filament Claude has deleted
- **THEN** the pane shows that it doesn't exist or was deleted

### Requirement: Auto-save
Each field SHALL be saved about 1 second after the user stops typing in it, and when it loses focus, with no Save button. A save SHALL change only the field it carries, validated by the shared rules used by the API. A value equal to the stored one SHALL NOT count as an edit. The pane SHALL show "Saving…" while a save is in flight and "Saved" after it succeeds, as a polite live region. After a save, the filament's feed card SHALL show the new title, excerpt and tags.

#### Scenario: Title saved
- **WHEN** the web UI user changes the title to "Shelf brackets v2" and stops typing
- **THEN** about a second later the filament's title is "Shelf brackets v2", the indicator says "Saved", and the card in the feed shows the new title

#### Scenario: Tags normalized
- **WHEN** they set the tags field to `Printing, shelf brackets, printing`
- **THEN** the filament's tags are `printing` and `shelf-brackets`, and the pane shows those normalized names

#### Scenario: Clearing tags
- **WHEN** they empty the tags field
- **THEN** the filament has no tags

#### Scenario: Unchanged value
- **WHEN** a save carries the same text the filament already has
- **THEN** nothing is written and the filament's updated date doesn't move

### Requirement: Refused edits stay on screen
A save the shared rules refuse SHALL change nothing and SHALL show the reason next to its field in plain words, without replacing what the user typed. A refused save SHALL NOT be retried automatically.

#### Scenario: Too many tags
- **WHEN** the tags field has nine different tags
- **THEN** the tags are unchanged, "Tag limit is 8; got 9" shows by the tags field, and the field still holds the nine names

#### Scenario: Empty title
- **WHEN** the title field is emptied
- **THEN** the title is unchanged and "Title can't be empty" shows by the title field

#### Scenario: Empty body
- **WHEN** the body field is emptied
- **THEN** the body is unchanged and "Body can't be empty" shows by the body field

### Requirement: Failed saves are retried and never lost silently
When a save can't reach the server or the server fails, the edit SHALL stay on screen, the indicator SHALL say "Not saved, retrying", and the save SHALL be retried, 5 attempts in all with growing gaps. After the fifth failure the indicator SHALL say "Not saved" with a Retry control. While any field has unsaved changes, leaving the page SHALL ask for confirmation first. Opening another filament, closing the pane or pressing Done SHALL first send pending saves, and SHALL ask for confirmation if a save has failed.

#### Scenario: Server unreachable
- **WHEN** the server PC is unreachable while the web UI user edits the body
- **THEN** the text stays in the field and the indicator says "Not saved, retrying"

#### Scenario: Gives up after five tries
- **WHEN** the fifth attempt fails
- **THEN** the indicator says "Not saved" with a Retry button, and the text is still in the field

#### Scenario: Comes back
- **WHEN** the server is reachable again and they press Retry
- **THEN** the edit is saved and the indicator says "Saved"

#### Scenario: Navigating away with a failed save
- **WHEN** a save has failed and they click another card
- **THEN** they are asked whether to leave without saving, and choosing to stay keeps the editor and its text

### Requirement: Edits made elsewhere are not overwritten
Each save SHALL carry the version of the filament it edited, and the editor SHALL only be given a newer version by a save that wrote. If the filament changed since that version (for example Claude updated it), the save SHALL be refused with status 409, nothing SHALL be overwritten, and the pane SHALL say "Changed elsewhere. Copy your text, then reload." with a reload control. If the filament was deleted meanwhile, the save SHALL change nothing and the pane SHALL say so, keeping the text on screen. The API and MCP tools SHALL keep working without a version.

#### Scenario: Claude edits while the editor is open
- **WHEN** the editor is open, Claude updates the filament's body, and the web UI user then changes the title
- **THEN** the save is refused, Claude's body and the old title are kept, and the pane says "Changed elsewhere"

#### Scenario: The user's own saves don't conflict
- **WHEN** the web UI user edits the title, then the body, then the tags, each saving in turn
- **THEN** every save succeeds

#### Scenario: A stale editor stays stale
- **WHEN** Claude changes the body while the editor is open, and the web UI user's next save happens to match the stored title
- **THEN** nothing is written, and the editor's later body save is still refused rather than overwriting Claude's body

#### Scenario: Signing in again in another tab
- **WHEN** the session ended mid-edit and the web UI user signs in again in another tab
- **THEN** the editor's next retry is accepted and saves the text

#### Scenario: Deleted while editing
- **WHEN** Claude deletes the filament and the web UI user then edits it
- **THEN** nothing is changed and the pane says it was deleted elsewhere, with the text still in the field

### Requirement: Delete a filament
The detail pane SHALL have a "Delete" control that asks "Delete this filament?" with a confirm and a cancel choice. Confirming SHALL soft-delete the filament (purged after 30 days like any deleted filament), close the pane, remove its card from the feed, update the feed's count, announce the deletion, and replace the URL with the feed URL so Back doesn't return to the deleted filament. Cancelling SHALL change nothing. There SHALL be no trash view in the web UI.

#### Scenario: Delete confirmed
- **WHEN** the web UI user opens "Shelf brackets" at `/filaments/<id>?q=shelf`, presses Delete and confirms
- **THEN** the filament is soft-deleted, the pane shows the placeholder, its card is gone, the feed says "Deleted “Shelf brackets”.", and the URL is `/?q=shelf`

#### Scenario: Delete cancelled
- **WHEN** they press Delete, then Cancel
- **THEN** the filament is still there and still open

#### Scenario: Scrolling on after a delete
- **WHEN** 25 filaments exist, the first 20 are loaded, and the web UI user deletes one of them, then scrolls to the end
- **THEN** the next page shows the remaining 4, none skipped

#### Scenario: Last filament deleted
- **WHEN** they delete the only filament matching the search
- **THEN** the feed shows its no-results state

#### Scenario: Already deleted
- **WHEN** they confirm deleting a filament Claude already deleted
- **THEN** the pane shows that it doesn't exist or was deleted, with status 404

### Requirement: Reopening the current view adds no history entry
Opening the filament that is already open at the same feed query (clicking its card again, Done, or reload after a conflict) SHALL replace the current history entry rather than push a duplicate.

#### Scenario: Done
- **WHEN** the web UI user presses Done at `/filaments/<id>?q=shelf`
- **THEN** the URL stays `/filaments/<id>?q=shelf`, and one Back goes to the page before it
