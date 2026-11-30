## MODIFIED Requirements

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show a header with the app title and a sign-out control, a feed pane with a search box above the feed, and a detail pane. With no filament open, the detail pane SHALL show a placeholder asking the user to select a filament. On wide screens the panes SHALL sit side by side; on narrow screens they SHALL stack in one column with the feed first.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page has the header with "Filaments" and a sign-out button, the feed pane with the search box, and the detail pane placeholder

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

## ADDED Requirements

### Requirement: Open a filament in the detail pane
Each feed card SHALL be one link that opens its filament in the detail pane, without reloading the page or changing the feed's search, filters or scroll position. The detail pane SHALL show the title, the body rendered from Markdown, the tags, and the created date in the home timezone. It SHALL also show the updated date when the filament has been changed since it was created. Tags in the detail pane SHALL add a tag filter to the feed like tags on cards, keeping the filament open.

#### Scenario: Open a card
- **WHEN** the web UI user clicks the card "Shelf brackets" in the feed
- **THEN** the detail pane shows "Shelf brackets" as its heading, the rendered body, its tags and its created date, and the feed is unchanged

#### Scenario: Edited filament shows when it was updated
- **WHEN** a filament Claude saved on Nov 10 was edited on Nov 12
- **THEN** the detail pane shows both dates, created Nov 10 and updated Nov 12

#### Scenario: Never edited
- **WHEN** a filament has not been changed since it was saved
- **THEN** the detail pane shows only the created date

#### Scenario: Tag in the detail pane
- **WHEN** the web UI user clicks the `printing` tag in the open filament
- **THEN** the feed is filtered by `printing` and the filament stays open

#### Scenario: Deleted filaments can't be opened
- **WHEN** a request opens a filament Claude has deleted
- **THEN** the filament is treated as not found

### Requirement: Rendered Markdown is safe
The body SHALL be rendered from Markdown on the server: headings, emphasis, strikethrough, lists, links, block quotes, inline code, code blocks and tables. Raw HTML in a body SHALL be shown as text, never as markup. Links SHALL only keep `http`, `https` and `mailto` targets or relative URLs; other schemes such as `javascript:` SHALL NOT become links. Links to other sites SHALL open in a new tab without giving that tab access to the web UI (`rel="noopener noreferrer"`); relative and `#fragment` links SHALL stay in the same tab. Images SHALL NOT be loaded: each is shown as a link to the image, so opening a note never makes the browser contact another site.

#### Scenario: Markdown renders
- **WHEN** a body has `# Plan`, `**2 kilos**`, a list, a fenced code block and a table
- **THEN** the detail pane shows a heading, bold text, a list, a code block and a table

#### Scenario: HTML in a body is not run
- **WHEN** a body contains `<script>alert(1)</script>` or `<img src=x onerror=alert(1)>`
- **THEN** it is shown as text and no script or image element is added to the page

#### Scenario: Unsafe link dropped
- **WHEN** a body contains `[click](javascript:alert(1))`
- **THEN** the page has no link to `javascript:`

#### Scenario: Remote image not loaded
- **WHEN** a body contains `![receipt](https://example.com/r.png)`
- **THEN** the page shows a "receipt" link to that URL and no image element

### Requirement: The open filament lives in the URL
Opening a filament SHALL push its URL, `/filaments/<id>`, followed by the feed's canonical query (`q` and sorted `tag` parameters), as a new history entry. Opening, refreshing or going back to such a URL SHALL show that filament in the detail pane and the feed with that search and those filters, rendered by the server on a full page load. Searching, filtering and paging while a filament is open SHALL keep it open and keep its path in the URL. A close control SHALL return to the feed URL without the filament.

#### Scenario: Refresh with a filament open
- **WHEN** the web UI user searches "album", opens "Album cover" and refreshes
- **THEN** the URL is `/filaments/<id>?q=album`, the detail pane shows "Album cover", and the feed shows the search for "album"

#### Scenario: Back closes, forward reopens
- **WHEN** they then press back, then forward
- **THEN** back shows the feed for "album" with nothing open, and forward opens "Album cover" again

#### Scenario: Search with a filament open
- **WHEN** a filament is open and the web UI user searches "budget"
- **THEN** the URL becomes `/filaments/<id>?q=budget` and the filament stays open

#### Scenario: Close
- **WHEN** the web UI user closes the open filament at `/filaments/<id>?q=album`
- **THEN** the URL becomes `/?q=album` and the detail pane shows the placeholder

#### Scenario: Close after a new search
- **WHEN** a filament is open at `/filaments/<id>?q=album`, the web UI user searches "shelf", then closes it
- **THEN** the URL becomes `/?q=shelf`, matching the feed on screen

#### Scenario: Card clicked while a search is loading
- **WHEN** the web UI user types a search and clicks a card before the results arrive
- **THEN** the URL, the highlighted card and the detail pane all end on the clicked filament

#### Scenario: Responses are cached separately
- **WHEN** the detail pane is returned on its own for an HTMX request
- **THEN** the response varies on the HTMX request headers and is marked never to be cached (`Cache-Control: no-store`), like every web UI response

### Requirement: The open filament's card is highlighted
The feed card of the open filament SHALL be visibly highlighted and marked `aria-current`. When another filament is opened, the highlight SHALL move to its card. No card SHALL be highlighted when no filament is open.

#### Scenario: Highlight on a full page load
- **WHEN** the web UI user opens `/filaments/<id>` directly
- **THEN** that filament's card in the feed is highlighted and has `aria-current`, and no other card has

#### Scenario: Highlight moves
- **WHEN** "Shelf brackets" is open and the web UI user opens "Album cover"
- **THEN** "Album cover" is highlighted and "Shelf brackets" is not

### Requirement: Filament not found
Opening an id that doesn't exist, isn't a valid id, or belongs to a deleted filament SHALL show "This filament doesn't exist or was deleted" in the detail pane, with a link back to the feed and status 404. The feed SHALL still be shown and work on a full page load.

#### Scenario: Unknown id
- **WHEN** a signed-in user opens `/filaments/<random uuid>`
- **THEN** the status is 404, the detail pane says the filament doesn't exist or was deleted, and the feed is shown

#### Scenario: Deleted while the page was open
- **WHEN** a card is clicked after Claude deleted that filament
- **THEN** the detail pane shows the not-found message instead of an error

#### Scenario: Not an id
- **WHEN** a request opens `/filaments/not-a-uuid`
- **THEN** the status is 404 and no server error occurs

### Requirement: Reading a filament on a phone
At phone width, an open filament SHALL cover the feed, with a "Back to feed" link that returns to the feed URL without the filament. Its tags SHALL be shown as labels there, not links, since the feed they would filter is hidden. The page SHALL NOT scroll horizontally, including for long code lines and tables, which SHALL scroll inside their own box.

#### Scenario: Open on a phone
- **WHEN** the web UI user taps a card at phone width
- **THEN** the filament fills the screen with a "Back to feed" link, and the feed is underneath unchanged

#### Scenario: Back to the feed on a phone
- **WHEN** they tap "Back to feed"
- **THEN** the feed shows again at the same search and filters
