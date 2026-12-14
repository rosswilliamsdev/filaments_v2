## Context

The graph SVG (`ui/partials/graph_drawing.html`, viewBox 960×640) holds `<line class="graph-edge" data-a data-b x1 y1 x2 y2>` edges, then one `<g class="graph-node" data-tag>` per tag wrapping an `<a>` with the `<circle>` and its `<text>` label, then the theme labels. `graph.js` already animates the entrance (step 22) with the Web Animations API: transforms on the `<circle>`, opacity on circle and text, `stroke-dasharray/offset` on edges, all without `fill: forwards`. Neighbour highlighting changes opacity on `.graph-node`/`.graph-edge`.

## Goals / Non-Goals

**Goals:** a barely-there, continuous float of every dot; edges and labels follow; never a jump (start, tab return, redraw); no cost when hidden; reduced motion respected.

**Non-Goals:** physics or interaction (dots reacting to the pointer or to each other); moving theme labels; a setting beyond reduced motion; any server change.

## Decisions

**Translate the node `<g>`, rewrite edge endpoints.** Each frame sets a `transform="translate(dx dy)"` attribute on the node's `<g>`, which moves the dot, its label, its focus ring and any ripple together. The entrance animations live on the `<circle>`/`<text>` children and highlighting uses opacity, so nothing collides. Edges can't follow a transform on another element, so each frame rewrites the line's `x1 y1 x2 y2` from the server values (read once, when drift starts) plus its endpoints' offsets. CSS alone can't keep edges attached, which is why this is JS.

**Motion.** Per dot and axis: `offset = A · ramp(t) · sin(2π t / P + φ)`, A = 3 SVG units, P uniform in 8–12s (x and y drawn separately, so each dot traces a slow Lissajous loop), φ uniform in 0–2π. `ramp` is a smoothstep from 0 to 1 over the first 2s of drift, so the first frame equals the static graph. Each graph keeps its own clock (`elapsed`), advanced by the frame interval capped at 100ms, so a resumed tab or graph carries on from where it stopped rather than jumping.

**When it starts.** After `animate(svg)` the script waits for `Promise.allSettled` of that graph's entrance animations' `finished` promises (a skip finishes them; a cancel rejects, which `allSettled` absorbs), then starts drift. Edges are measured by the entrance from their attributes, and drift starts only after those animations end, so the dash maths never sees a moved line. A redraw after a theme edit (`still`) starts drift at once. Under reduced motion it never starts.

**One loop, only for graphs on screen.** A module-level `Map` of drifting graphs and one `requestAnimationFrame` loop; the loop drops graphs no longer `isConnected` (HTMX swapped them out). An `IntersectionObserver` marks each graph visible or not: below 768px the graph is `display:none` (never intersecting), and on `/graph` it can be scrolled away. The loop advances only visible graphs and stops when none is visible; the observer restarts it. `requestAnimationFrame` doesn't run in hidden tabs either. (Found in code review: without this, phones ran the loop for a graph nobody could see.)

**Hold still under the pointer.** While a graph has `data-highlighting` (a tag hovered or focused), its clock doesn't advance, so a dot can't slide out from under a resting pointer and flicker the highlight or make a click miss. (Found in code review.) On each frame, if reduced motion has turned on, every graph is reset (transform removed, edge attributes restored) and the loop stops.

**Hit targets.** At ±3 units the dot never leaves its own previous footprint far, so clicks and hover still land; highlighting keeps working because it only touches opacity.

## Risks / Trade-offs

- [Rewriting edge attributes every frame repaints the canvas] → a few hundred lines on one SVG at 60fps is cheap; the loop stops when hidden or off-page.
- [Constant motion can bother some people] → it's tiny and slow, and reduced motion turns it off entirely.
- [No JS test runner (no Node)] → pytest checks what the server controls (the graph markup carries no transform, so no-JS is still); the motion itself is checked by hand (roadmap step 23).

## Migration Plan

Deploy with `docker compose --profile public up -d --build` (no edge change). Roll back by reverting the commit.

## Open Questions

None.
