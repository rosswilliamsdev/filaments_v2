## ADDED Requirements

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
