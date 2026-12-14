## 1. Docs

- [x] 1.1 `docs/design-system.md` Motion: add the tag graph's entrance animation as the one exception (what it is, reduced-motion fade, skip on input)
- [x] 1.2 `docs/frontend-planning-doc.md`: note the exception next to "Motion: 150ms, minimal" and the motion budget
- [x] 1.3 `docs/roadmap.md`: step 22 (`graph-entrance-animation`) and its checks by hand; `CLAUDE.md` project status

## 2. Page and styles

- [x] 2.1 `base.html`: load `graph.js` without `defer`
- [x] 2.2 `source.css`: the pre-paint gate (`[data-graph-motion] [data-graph]:not([data-graph-ready])` hidden), `transform-box: fill-box; transform-origin: center` on node circles, the `.graph-ripple` style (no fill, slot-coloured stroke, no pointer events)

## 3. Animation (`graph.js`)

- [x] 3.1 Set `data-graph-motion` on `<html>`; find graphs to animate on DOMContentLoaded and on `htmx:afterSwap`, skipping swaps whose target already held a graph (`htmx:beforeSwap`); always set `data-graph-ready` (try/finally)
- [x] 3.2 Dot order and timing (theme groups, then unthemed, then loose; spread 1500, jitter 0.7 relative to the gap between dots) and dot animations (flicker, back-out scale, label fade, ripple ring that removes itself); theme labels fade in with their group
- [x] 3.3 Edges: follow order, draw from the earlier endpoint (dash the measured line length; positive offset grows from x1, negative from x2; outCubic), start 1400ms before the dots end, spread 1650ms, 1930ms each; no fill forwards, so the line is plain when done
- [x] 3.4 Skip on `pointerdown`/`wheel`/`keydown`: finish every running animation and remove the ripples
- [x] 3.5 Reduced motion: a 300ms fade of the whole SVG only

## 4. Tests and checks

- [x] 4.1 pytest: `graph.js` is loaded without `defer` on `/graph` and `/`; the rendered graph markup has no `data-graph-ready` and nothing in it is hidden without the JS-set `data-graph-motion` (no-JS shows all); the built CSS gate is keyed on `data-graph-motion`
- [ ] 4.2 Check in a browser: `/graph` load, pane close and delete replay, a theme edit doesn't replay, skip by click and key, highlighting during the animation, reduced motion, end state matches the static graph, no flash
- [x] 4.3 `uv run ruff check . && uv run ruff format .` and the full `pytest`
