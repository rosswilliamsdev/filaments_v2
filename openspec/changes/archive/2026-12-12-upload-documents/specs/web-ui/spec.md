## MODIFIED Requirements

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show:
- a header with the app title, an "Upload" link to `/upload`, a "Writing guide" link to `/guide` and a sign-out control;
- a feed pane with a search box above the feed;
- a detail pane.

With no filament open, the detail pane SHALL show a placeholder asking the user to select a filament. From 768px wide the panes SHALL sit side by side. Below 768px the page SHALL be one column with the feed first. The header SHALL start with a "Skip to filaments" link that is visible when focused.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page shows:
  - the header with "Filaments", an "Upload" link, a "Writing guide" link and a sign-out button;
  - the feed pane with the search box;
  - the detail pane placeholder.

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

#### Scenario: Tablet in portrait
- **WHEN** the page is 768px wide
- **THEN** the feed and the detail pane sit side by side

### Requirement: Open a filament in the detail pane
Each feed card SHALL be one link that opens its filament in the detail pane, without reloading the page or changing the feed's search, filters or scroll position. The detail pane SHALL show the title, the body rendered from Markdown, the tags, and the created date in the home timezone. It SHALL also show the updated date when the filament has been changed since it was created. When the filament was uploaded, the pane SHALL show an "Original file" link naming the file and its size, which downloads it from `/filaments/<id>/original`. Tags in the detail pane SHALL add a tag filter to the feed like tags on cards, keeping the filament open.

#### Scenario: Open a card
- **WHEN** the web UI user clicks the card "Shelf brackets" in the feed
- **THEN** the detail pane shows "Shelf brackets" as its heading, the rendered body, its tags and its created date, and the feed is unchanged

#### Scenario: Edited filament shows when it was updated
- **WHEN** a filament Claude saved on Nov 10 was edited on Nov 12
- **THEN** the detail pane shows both dates, created Nov 10 and updated Nov 12

#### Scenario: Never edited
- **WHEN** a filament has not been changed since it was saved
- **THEN** the detail pane shows only the created date

#### Scenario: Uploaded filament links its original
- **WHEN** the web UI user opens a filament uploaded from `lease.pdf` (120 KB)
- **THEN** the pane shows an "Original file" link reading "lease.pdf (120 KB)" that downloads the file

#### Scenario: No original, no link
- **WHEN** the web UI user opens a filament Claude saved
- **THEN** the pane shows no "Original file" link

#### Scenario: Tag in the detail pane
- **WHEN** the web UI user clicks the `printing` tag in the open filament
- **THEN** the feed is filtered by `printing` and the filament stays open

#### Scenario: Deleted filaments can't be opened
- **WHEN** a request opens a filament Claude has deleted
- **THEN** the filament is treated as not found
