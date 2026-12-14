## MODIFIED Requirements

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show:
- a header with the app title, a "Graph" link to `/graph`, an "Upload" link to `/upload`, a "Writing guide" link to `/guide` and a sign-out control;
- a feed pane with a search box above the feed;
- a detail pane.

With no filament open, the detail pane SHALL show the tag graph from 768px wide (openspec `tag-graph`, "The graph on the home page"), not a placeholder. From 768px wide the panes SHALL sit side by side. Below 768px the page SHALL be one column with the feed first. The header SHALL start with a "Skip to filaments" link that is visible when focused.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page shows:
  - the header with "Filaments", a "Graph" link, an "Upload" link, a "Writing guide" link and a sign-out button;
  - the feed pane with the search box;
  - the tag graph in the detail pane.

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

#### Scenario: Tablet in portrait
- **WHEN** the page is 768px wide
- **THEN** the feed and the detail pane sit side by side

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
- **THEN** the URL becomes `/?q=album` and the detail pane shows the tag graph

#### Scenario: Close after a new search
- **WHEN** a filament is open at `/filaments/<id>?q=album`, the web UI user searches "shelf", then closes it
- **THEN** the URL becomes `/?q=shelf`, matching the feed on screen

#### Scenario: Card clicked while a search is loading
- **WHEN** the web UI user types a search and clicks a card before the results arrive
- **THEN** the URL, the highlighted card and the detail pane all end on the clicked filament

#### Scenario: Responses are cached separately
- **WHEN** the detail pane is returned on its own for an HTMX request
- **THEN** the response varies on the HTMX request headers and is marked never to be cached (`Cache-Control: no-store`), like every web UI response

### Requirement: Delete a filament
The detail pane SHALL have a "Delete" control that asks "Delete this filament?" with a confirm and a cancel choice. Confirming SHALL soft-delete the filament (purged after 30 days like any deleted filament), close the pane, remove its card from the feed, update the feed's count, announce the deletion, and replace the URL with the feed URL so Back doesn't return to the deleted filament. Cancelling SHALL change nothing. There SHALL be no trash view in the web UI.

#### Scenario: Delete confirmed
- **WHEN** the web UI user opens "Shelf brackets" at `/filaments/<id>?q=shelf`, presses Delete and confirms
- **THEN** the filament is soft-deleted, the pane shows the tag graph, its card is gone, the feed says "Deleted “Shelf brackets”.", and the URL is `/?q=shelf`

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
