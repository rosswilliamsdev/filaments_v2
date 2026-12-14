## ADDED Requirements

### Requirement: The graph drifts while it is shown
Once the tag graph's entrance animation has ended or been skipped, `ui/static/js/graph.js` SHALL keep every dot drifting slowly around its server position, by at most 3 SVG units on each axis, each dot on its own loop (8–12 seconds per axis, random phase), so the dots never move in step. A tag's label SHALL move with its dot, and every edge SHALL stay attached to both of its dots. Theme labels SHALL stay still. The drift SHALL ease in over about 2 seconds so the graph never jumps. It SHALL pause while the page is hidden or the graph is off screen or not displayed (below 768px), and stop for a graph that has left the page. While a tag is highlighted (hovered or focused), its graph SHALL hold still, so a dot never slides out from under the pointer; it SHALL carry on from the same place afterwards. After a theme edit on `/graph` redraws the graph, the redrawn graph SHALL drift without replaying the entrance. Node links and neighbour highlighting SHALL work while it drifts. With `prefers-reduced-motion: reduce` there SHALL be no drift; if that setting turns on while the graph drifts, every dot SHALL return to its server position and stay there. Without JavaScript, the graph SHALL be drawn still.

#### Scenario: Floating after the entrance
- **WHEN** the user loads `/graph` and the entrance animation ends
- **THEN** the dots keep floating very slightly, each on its own path, with their labels and edges following

#### Scenario: Floating after a skip
- **WHEN** the user presses a key during the entrance animation
- **THEN** the graph shows finished and then starts drifting, without a jump

#### Scenario: Theme edit
- **WHEN** the user renames a theme on `/graph`
- **THEN** the redrawn graph appears at once and drifts

#### Scenario: Hover holds it still
- **WHEN** the user hovers a tag on a drifting graph
- **THEN** the graph stops moving while the tag and its neighbours are highlighted, and drifts on from the same place when the pointer leaves

#### Scenario: Not shown, not running
- **WHEN** the user opens `/` on a phone, where the graph isn't displayed
- **THEN** no drift work is done for it

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and the user loads `/graph`
- **THEN** after the 300ms fade the graph stays completely still

#### Scenario: No JavaScript
- **WHEN** `/graph` is loaded with JavaScript turned off
- **THEN** the graph is drawn still
