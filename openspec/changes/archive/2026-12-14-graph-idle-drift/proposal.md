## Why

Once the tag graph has drawn itself in (step 22), it sits completely still. The user wants it to feel alive: the dots should always be floating around, very slightly. Phase: after Phase 2 (polish on steps 20–22).

## What Changes

- After the entrance animation ends (or is skipped), every dot on the tag graph (on `/graph` and in the home page's empty detail pane) drifts slowly around the position the server gave it: at most about 3 SVG units (2–3 screen pixels) on each axis, with each dot on its own slow loop (8–12 seconds per axis, random phase), so no two move together.
- Each tag's label moves with its dot, and edges stay attached to both ends. Theme labels stay still.
- The drift eases in over 2 seconds, so the graph never jumps when it starts.
- It runs from `ui/static/js/graph.js` on one `requestAnimationFrame` loop, so the browser pauses it while the tab is hidden. It stops for graphs that leave the page.
- A theme edit on `/graph` redraws the graph without replaying the entrance; the drift starts again at once.
- **Reduced motion** (`prefers-reduced-motion: reduce`): no drift. If the setting turns on while the graph drifts, the dots go back to their places and stop.
- Without JavaScript the graph is drawn still, as today.
- **Docs conflict, resolved by the user**: `docs/design-system.md` (Motion: "Transitions only") and `docs/frontend-planning-doc.md` allow one exception, the step 22 entrance. The user chose to add the idle drift as a second, documented exception.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `tag-graph`: adds a requirement for the idle drift (when it runs, what moves, reduced motion, no-JS).

## Impact

- `backend/ui/static/js/graph.js`: the drift loop, started when a graph's entrance animations settle.
- `docs/design-system.md`, `docs/frontend-planning-doc.md`: the second motion exception. `docs/roadmap.md`: step 23 and its check by hand. `CLAUDE.md`: project status.
- No server, template, CSS, API, MCP, schema or edge change. No new dependency.
