## MODIFIED Requirements

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show:
- a header with the app title, a "Graph" link to `/graph`, an "Upload" link to `/upload`, a "Writing guide" link to `/guide` and a sign-out control;
- a feed pane with a search box above the feed;
- a detail pane.

With no filament open, the detail pane SHALL show a placeholder asking the user to select a filament. From 768px wide the panes SHALL sit side by side. Below 768px the page SHALL be one column with the feed first. The header SHALL start with a "Skip to filaments" link that is visible when focused.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page shows:
  - the header with "Filaments", a "Graph" link, an "Upload" link, a "Writing guide" link and a sign-out button;
  - the feed pane with the search box;
  - the detail pane placeholder.

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

#### Scenario: Tablet in portrait
- **WHEN** the page is 768px wide
- **THEN** the feed and the detail pane sit side by side
