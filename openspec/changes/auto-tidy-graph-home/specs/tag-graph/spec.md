## ADDED Requirements

### Requirement: The graph on the home page
From 768px wide, the home page's detail pane SHALL show the tag graph whenever no filament is open: on a full load of `/` (including the first page after signing in), after closing a filament, after a phone tag tap closes one, and after deleting one. It SHALL be the same drawing as on `/graph`, built by the same code: the same nodes, edges, colours, labels, layout and node links, and the same neighbour highlighting. With no tags it SHALL say "No tags yet. Tags appear here as notes are saved." Under the drawing, a "Themes" link SHALL go to `/graph`, where themes are edited. The pane SHALL NOT offer theme edits itself. Below 768px nothing SHALL be shown in its place: with no filament open, the feed fills the screen as before. A filament that doesn't exist SHALL still show its not-found message, not the graph.

#### Scenario: After signing in
- **WHEN** the user signs in and lands on `/` on a desktop
- **THEN** the detail pane shows the tag graph and the "Themes" link, and the feed is beside it

#### Scenario: Same picture as /graph
- **WHEN** `/` and `/graph` are loaded with no change in between
- **THEN** both draw the same nodes at the same positions with the same colours and links

#### Scenario: Closing a filament
- **WHEN** a filament is open and the user closes it
- **THEN** the detail pane shows the tag graph

#### Scenario: Deleting a filament
- **WHEN** the user deletes the open filament
- **THEN** the detail pane shows the tag graph, with the deleted filament's tags left out if no other live note has them

#### Scenario: Highlight in the pane
- **WHEN** the graph was swapped into the pane by closing a filament, and the user hovers over a node
- **THEN** its neighbours are highlighted as on `/graph`

#### Scenario: Click a tag in the pane
- **WHEN** the user clicks the `dreams` node in the pane
- **THEN** the browser opens `/?tag=dreams`: the feed filtered by `dreams`, with the graph in the pane

#### Scenario: No tags
- **WHEN** no live filament has a tag
- **THEN** the pane says "No tags yet. Tags appear here as notes are saved."

#### Scenario: Phone
- **WHEN** `/` is viewed below 768px with no filament open
- **THEN** the feed fills the screen, the graph is not shown, and there's no horizontal scrolling

#### Scenario: Filament not found
- **WHEN** the user opens `/filaments/<id>` for a filament that doesn't exist
- **THEN** the pane shows the not-found message, not the graph
