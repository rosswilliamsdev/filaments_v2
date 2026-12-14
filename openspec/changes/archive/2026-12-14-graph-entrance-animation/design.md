## Context

The tag graph is server-rendered SVG (`ui/partials/graph_drawing.html`): `<line class="graph-edge" data-a data-b>` elements in a `<g>`, then one `<g class="graph-node slot-N [graph-loose]" data-tag>` per tag (an `<a>` wrapping a `<circle>` and a `<text>`), then the `.graph-theme-label slot-N` texts. `graph.js` (deferred, listeners on `document`) does neighbour highlighting by toggling opacity on `.graph-node`/`.graph-edge`. The graph enters the DOM in three ways: a full page load (`/graph`, `/`), an HTMX swap into `#detail-pane` (closing or deleting a filament, a phone tag tap), and an HTMX swap of `#graph-section` after a theme edit on `/graph`.

The user gave the animation as a parameter set (dots: order theme, flicker, spread 1500, duration 1090, overshoot 1.7, jitter 0.7, ripple ring; lines: start −1400 after dots, follow, draw, spread 1650, duration 1930, outCubic, no pulse; reduced motion: 300ms fade; total about 5173ms). They chose to make the graph the one exception to the motion rules, to replay it on every appearance, and to skip it on any input.

## Goals / Non-Goals

**Goals:** the user's parameters, faithfully; end state identical to the static graph; no flash before the animation starts; works with the existing highlighting and HTMX swaps; no-JS and reduced motion handled.

**Non-Goals:** animating changes between two graphs (moving nodes after an edit); a setting to turn it off (beyond reduced motion); animating the theme list; any server change.

## Decisions

**Web Animations API, not CSS keyframes.** Each element needs its own computed delay (theme group, jitter, follow order), and skipping means `finish()` on every animation. WAAPI does both directly. CSS would need generated per-element delays in inline styles plus a separate skip path. The global reduced-motion CSS rule (`animation-duration: 0ms`) doesn't touch WAAPI, so `graph.js` checks `matchMedia` itself.

**What animates what.** The neighbour highlight changes `opacity` on `.graph-node` and `.graph-edge`, and `.graph-loose` sets opacity on the node `<g>`. To leave both alone, the entrance animates the children: the `<circle>` (transform scale with `transform-box: fill-box; transform-origin: center`, plus the flicker in opacity), the `<text>` (opacity, fading in as the dot settles), and edges by `stroke-dashoffset` on the `<line>`, with the dash set to the line's measured length inside the same keyframes (not `pathLength`, whose support on `<line>` is uneven). All of them use `fill: "backwards"`, so they hold their start state during their delay and go back to their own static styles when they finish.

**Timing.**
- Dot order: node `<g>`s are grouped by slot (`slot-N` class); unthemed nodes (no slot, not loose) come next, then loose ones. Within a group they keep document order, which is the server's order. With n dots, gap = 1500 / (n − 1). Dot i starts at i·gap + (random − 0.5)·0.7·gap, clamped at 0. The jitter is relative to the gap, so the theme-by-theme order holds while the start times still look uneven.
- Dot motion (1090ms): scale 0 → 1 with a back-out curve at overshoot 1.7 (`cubic-bezier(0.34, 1.7, 0.64, 1)`, close enough to the classic `easeOutBack` with s = 1.7). Opacity keyframes flicker 0 → 1 → 0.3 → 1 → 0.6 → 1 over the first 60% (linear steps). The label fades in over the last 40%. The ripple is a `<circle>` put first in the node's `<g>` (behind the dot, outside its link) with `pointer-events: none` and `aria-hidden`. Its style is `.graph-node .graph-ripple`, so it outranks `.graph-node circle`, the dot's fill. It scales from 1 to 3 (transform, `vector-effect: non-scaling-stroke` keeps the ring thin; animating `r` isn't supported everywhere) as its opacity goes 0.6 → 0 over 900ms, starting when the dot is 45% grown. It is removed when its animation ends.
- Lines: dotsEnd = latest dot start + 1090. L0 = dotsEnd − 1400. Each edge's "arrival" is the start time of its later endpoint. Edges are sorted by arrival, and edge k of m starts at L0 + k·1650/(m − 1). Each edge's dash is one line-length long with a long gap. Starting from an offset just past the line's length (plus its round cap) hides it. A positive offset grows it from (x1, y1), a negative one from (x2, y2), so the line's attributes never change. An edge never starts before its later endpoint does. outCubic = `cubic-bezier(0.33, 1, 0.68, 1)`.
- The total comes from the data (about 5s for a typical graph). The user's 5173ms came from their sample and isn't hard-coded.

**Avoiding the flash.** `graph.js` loses `defer` (it's small and parses in the head). As its last statement (so a setup error leaves nothing hidden) it sets `data-graph-motion` on `<html>` (in both modes: reduced motion also animates, with a fade). CSS: `[data-graph-motion] [data-graph]:not([data-graph-ready]) { visibility: hidden }`. When the graph is ready (DOMContentLoaded for full loads, `htmx:afterSwap` for swaps), the script creates every animation (each holding its `backwards` start state) and then sets `data-graph-ready` in the same task, so the browser paints nothing in between. Creating the animations is wrapped in `try/finally` that always sets `data-graph-ready`, so a script error can never leave the graph hidden. Without JS, the attribute is never set and nothing is hidden.

**Which swaps replay.** An `htmx:beforeSwap` listener notes whether the swap target already holds a `[data-graph]`. If it does (a theme edit's `#graph-section` swap), the new graph is marked ready with no animation. Only a swap that will happen counts (`shouldSwap`): `beforeSwap` also fires for responses that aren't swapped, and a history restore fires `afterSwap` without a `beforeSwap`, so a stale flag would skip an animation. Otherwise (the detail pane held a filament), it animates. HTMX's `historyCacheSize: 0` means Back/Forward is a full load, which animates. That matches "every time it appears".

**Skip.** While a graph animates, `pointerdown`, `wheel` and `keydown` (captured on `document`) call `finish()` on all its animations and remove the ripples. `pointerover`/`focusin` don't count, so hovering the pane doesn't kill the animation, and highlighting works during it because it animates other properties on other elements. The skipping click itself goes through, so clicking a node opens it.

**Reduced motion.** One animation: the `<svg>`'s opacity from 0 to 1 over 300ms, `ease-in-out`, using the same ready gate.

## Risks / Trade-offs

- [A large graph has many animations at once] → a few hundred WAAPI animations on transforms and opacity are cheap. Edges animate `stroke-dashoffset`, which repaints; acceptable for one dark canvas of at most a few hundred edges.
- [Five seconds on every pane close could get tiresome] → the user chose it; any input skips it, and it's one line to change to "first appearance only" later.
- [The script is no longer deferred] → it's small and only registers listeners before the body exists; any work on the DOM waits for DOMContentLoaded.
- [No JS test runner (no Node)] → the pytest tests check what the server controls (the script tag isn't deferred; the CSS gate is keyed on a JS-set attribute, so a no-JS page shows everything). The motion itself is checked by hand (roadmap step 22).

## Migration Plan

Deploy with `docker compose --profile public up -d --build` (no edge change). Roll back by reverting the commit.

## Open Questions

None.
