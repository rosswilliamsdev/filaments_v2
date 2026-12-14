# tag-graph Specification

## Purpose
The `/graph` page: tags drawn as a graph on a dark canvas, joined when they share a live note, coloured and labelled by theme, laid out on the server so it works without JavaScript; nodes open the feed, neighbours highlight on hover, and a theme list beside it (the text alternative) renames themes and moves tags. The same drawing fills the home page's empty detail pane (step 21).
## Requirements
### Requirement: The graph page
`/graph` SHALL show the tags of live filaments as a graph:
- **Nodes:** every tag on at least one live filament, with area growing with its number of live filaments.
- **Edges:** an edge joins two tags that share at least one live filament, weighted by how many they share divided by the square root of the product of their counts. A tag on many notes therefore doesn't outweigh a rarer, closer pair. Stroke width and pull in the layout follow the weight.
- **Colour:** the drawing sits on a dark canvas. Each themed tag uses its theme's colour slot; unthemed tags are grey; loose tags use their own colour (grey) at reduced opacity, as do their edges, and still take part in the layout.
- **Labels:** each tag is labelled with its name, and each theme with its name near its tags.

Soft-deleted filaments SHALL NOT count. The page SHALL need a session like every web UI page. With no tags, it SHALL say "No tags yet. Tags appear here as notes are saved."

#### Scenario: Shared note makes an edge
- **WHEN** one live note is tagged `dreams` and `ocean`
- **THEN** the graph shows nodes `dreams` and `ocean` joined by an edge

#### Scenario: Deleted notes don't count
- **WHEN** the only note tagged `fashion` is soft-deleted
- **THEN** `fashion` is not drawn

#### Scenario: Theme colour and label
- **WHEN** `dreams` and `ocean` are in "Night"
- **THEN** both nodes use Night's colour and the label "Night" is drawn near them

#### Scenario: Unthemed is grey
- **WHEN** `ocean` has no theme
- **THEN** its node is grey

#### Scenario: Loose is faded but connected
- **WHEN** `journal` is loose and shares notes with `dreams` and `winnie`
- **THEN** `journal` and its edges are drawn faded, and its edges to `dreams` and `winnie` are still drawn

#### Scenario: Phones get the list
- **WHEN** `/graph` is viewed below 768px wide
- **THEN** the drawing is not shown, the theme list is, and there's no horizontal scrolling

#### Scenario: Readable labels on the dark canvas
- **WHEN** any tag or theme label is drawn
- **THEN** its colour has at least 4.5:1 contrast with the canvas background

### Requirement: The layout is computed on the server and is stable
Node positions SHALL be computed on the server in Python (with `networkx`, seeded) and sent as inline SVG; the page SHALL show the whole graph without JavaScript. The same tags, themes and edges SHALL always produce the same positions. Each theme's tags SHALL start from that theme's own area of the canvas (chosen by colour slot), so themes stay roughly in place as notes are added. No node label SHALL be drawn outside the canvas.

#### Scenario: Same data, same picture
- **WHEN** `/graph` is loaded twice with no change in between
- **THEN** both responses draw every node at the same position

#### Scenario: Works without JavaScript
- **WHEN** `/graph` is loaded with JavaScript turned off
- **THEN** every node, edge and label is shown and every node link works

### Requirement: Nodes open the feed
Every node SHALL be a link to the feed filtered by that tag (`/?tag=<name>`), reachable by keyboard, with an accessible name giving the tag and its count (e.g. "dreams, 5 notes").

#### Scenario: Click a tag
- **WHEN** the user clicks the `dreams` node
- **THEN** the browser opens `/?tag=dreams`

### Requirement: Highlight a tag's neighbours
`ui/static/js/graph.js`, a small hand-written script with no framework, SHALL highlight a node, its edges and the nodes it shares notes with, and fade the rest, while the node is hovered or keyboard-focused. At rest the canvas SHALL be soft (tag names in `graph-text`, edges faint); the highlighted tags' names SHALL brighten to `graph-text-strong` and their edges strengthen. It SHALL clear the highlight when the pointer or focus leaves. The page SHALL work fully without it.

#### Scenario: Hover
- **WHEN** the user hovers over `ocean`, which shares notes with `dreams` and `fear`
- **THEN** `ocean`, `dreams`, `fear` and their joining edges brighten and every other node and edge is faded

#### Scenario: Keyboard
- **WHEN** the user tabs to the `ocean` node
- **THEN** the same highlight is shown

### Requirement: The theme list and its edits
Beside the graph, `/graph` SHALL list each theme in colour-slot order: name, colour swatch, and its tags with counts, each tag a link to the feed. The unthemed tags and the loose tags SHALL follow, under "No theme yet" and "Loose". This list SHALL be the graph's text alternative. From the list the user SHALL be able to:
- rename a theme (same rules and messages as `rename_theme`);
- move a tag to another theme, to a new theme, to no theme, or to loose (same rules as `set_tag_theme`).

Each edit SHALL be a plain form that works without JavaScript. With HTMX, it SHALL update the graph and list in place. A refused edit SHALL show its message beside the field and change nothing. Theme edits SHALL save the latest write: Claude's and the user's edits aren't version-checked.

#### Scenario: Rename from the web
- **WHEN** the user renames "Night" to "The Deep"
- **THEN** the list and the graph label show "The Deep"

#### Scenario: Move a tag
- **WHEN** the user moves `ocean` from "Night" to "Spirit"
- **THEN** `ocean` is drawn in Spirit's colour and listed under "Spirit"

#### Scenario: Name taken
- **WHEN** the user renames "Night" to "spirit" while "Spirit" exists
- **THEN** "There's already a theme Spirit; move the tags instead" shows beside the name field and nothing changes

#### Scenario: Screen reader
- **WHEN** a screen reader user opens `/graph`
- **THEN** the drawing is a group labelled "Tag graph" and described by the theme list, each node link is announced by its accessible name, and the list gives every theme, tag and count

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

### Requirement: The graph draws itself in
When the tag graph appears, `ui/static/js/graph.js` SHALL animate it in. The page SHALL also work fully without the animation.
- **Dots** SHALL appear theme by theme: themes in colour-slot order, then unthemed tags, then loose tags. Start times are spread over 1500ms with jitter. Each dot SHALL flicker in while it scales up from nothing with a slight overshoot (1090ms) and send out one ripple ring that grows and fades. A theme's label SHALL fade in when that theme's dots begin.
- **Edges** SHALL begin 1400ms before the last dot lands. Each edge SHALL draw itself from the endpoint that appeared first toward the other (1930ms, easing out), and edges SHALL start in the order their second endpoint appears, spread over 1650ms.
- The whole animation SHALL take about 5 seconds and end on exactly the static graph: same positions, colours, opacities and labels. It SHALL leave no extra elements behind.

The animation SHALL play on a full load of `/graph` or `/` and every time HTMX swaps the graph into the home page's detail pane. It SHALL NOT replay when a theme edit on `/graph` redraws a graph that was already showing. A pointer press, wheel or key press during the animation SHALL end it at once on the finished graph. Node links and neighbour highlighting SHALL work throughout. With `prefers-reduced-motion: reduce`, the whole graph SHALL instead fade in over 300ms with no other motion. Without JavaScript, the whole graph SHALL be drawn at once. The finished graph SHALL NOT flash up before the animation starts.

#### Scenario: Opening /graph
- **WHEN** the user loads `/graph`
- **THEN** the dots appear theme by theme, each flickering and scaling in with a ripple, the edges then draw between them, and after about 5 seconds the graph matches the static drawing

#### Scenario: Back to the home pane
- **WHEN** a filament is open on a desktop and the user closes it
- **THEN** the graph swapped into the pane plays the animation again

#### Scenario: Theme edit doesn't replay
- **WHEN** the user renames a theme on `/graph` after the graph has finished drawing
- **THEN** the redrawn graph appears at once with the new name, without animating

#### Scenario: Skip
- **WHEN** the user presses a key or clicks during the animation
- **THEN** the graph shows finished at once, and a click on a node still opens the feed filtered by that tag

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and the user loads `/graph`
- **THEN** the whole graph fades in over 300ms, and nothing scales, flickers, ripples or draws

#### Scenario: No JavaScript
- **WHEN** `/graph` is loaded with JavaScript turned off
- **THEN** every node, edge and label is shown at once

### Requirement: The graph drifts while it is shown
Once the tag graph's entrance animation has ended or been skipped, `ui/static/js/graph.js` SHALL keep every dot drifting slowly around its server position, by at most 2 SVG units on each axis, each dot on its own loop (14–20 seconds per axis, random phase), so the dots never move in step. Every edge SHALL stay attached to both of its dots. Tag labels and theme labels SHALL stay still (text moved by fractions of a pixel shimmers). The drift SHALL ease in over about 2 seconds so the graph never jumps. It SHALL pause while the page is hidden or the graph is off screen or not displayed (below 768px), and stop for a graph that has left the page. While a tag is highlighted (hovered or focused), its graph SHALL hold still, so a dot never slides out from under the pointer; it SHALL carry on from the same place afterwards. After a theme edit on `/graph` redraws the graph, the redrawn graph SHALL drift without replaying the entrance. Node links and neighbour highlighting SHALL work while it drifts. With `prefers-reduced-motion: reduce` there SHALL be no drift; if that setting turns on while the graph drifts, every dot SHALL return to its server position and stay there. Without JavaScript, the graph SHALL be drawn still.

#### Scenario: Floating after the entrance
- **WHEN** the user loads `/graph` and the entrance animation ends
- **THEN** the dots keep floating very slightly, each on its own path, with their edges following and their labels still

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
