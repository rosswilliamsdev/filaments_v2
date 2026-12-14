## Why

The tag graph is the one picture in the app. Today it appears all at once. Drawing it in, theme by theme with its edges following, makes the graph's structure easier to read and makes opening it a small pleasure. Phase: after Phase 2 (polish on steps 20–21).

## What Changes

- The tag graph (on `/graph` and in the home page's empty detail pane) gets an entrance animation of about 5 seconds, run by `ui/static/js/graph.js` (no framework, the browser's Web Animations API):
  - **Dots**: they appear one theme at a time (slot order, then unthemed, then loose). Their start times are spread over 1500ms with jitter 0.7. Each dot flickers in while it scales up from 0 with a back overshoot of 1.7 (1090ms) and sends out one ripple ring. Theme labels fade in with their theme's first dot.
  - **Lines**: they start 1400ms before the last dot lands. Each edge draws itself (stroke-dashoffset, outCubic, 1930ms) from the endpoint that appeared first toward the other, in the order their second endpoint appears, with start times spread over 1650ms. Nothing pulses when a line arrives.
  - **Reduced motion** (`prefers-reduced-motion: reduce`): the whole graph fades in over 300ms and nothing else moves.
- The animation plays every time the graph appears: on a full load of `/graph` or `/`, and every time HTMX swaps the graph into the home pane (closing or deleting a filament, a phone tag tap). It does not replay when a theme edit on `/graph` redraws a graph that was already showing.
- Any pointer press, wheel or key press during the animation skips to the finished graph. Node links work throughout.
- Without JavaScript the graph is drawn in full, as today.
- `graph.js` loads without `defer`, so it can hide the graph before the first paint and the finished graph never flashes up before the animation.
- **Docs conflict, resolved by the user**: `docs/design-system.md` (Motion: "no entrance animations, no bouncing") and `docs/frontend-planning-doc.md` ("Motion: 150ms, minimal"; "Motion budget: subtle polish only, at 150ms") forbid this. The user chose to make the tag graph the one documented exception; both docs are updated to say so.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `tag-graph`: adds a requirement for the graph's entrance animation (when it plays, skipping it, reduced motion, no-JS).

## Impact

- `backend/ui/static/js/graph.js`: the animation (sequencing, the ripple elements it adds, skip, reduced motion), next to the existing neighbour highlighting.
- `backend/ui/templates/ui/base.html`: `graph.js` without `defer`.
- `backend/ui/tailwind/source.css`: the pre-paint hiding rule, `transform-box` for scaling the dots, the ripple style.
- `docs/design-system.md`, `docs/frontend-planning-doc.md`: the motion exception. `docs/roadmap.md`: step 22 and its checks by hand. `CLAUDE.md`: project status.
- No server, API, MCP, schema or edge change. No new dependency.
