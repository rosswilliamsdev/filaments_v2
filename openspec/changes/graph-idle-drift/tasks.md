## 1. Docs

- [x] 1.1 `docs/design-system.md` Motion: add the idle drift as the second exception
- [x] 1.2 `docs/frontend-planning-doc.md`: note the second exception next to the first
- [x] 1.3 `docs/roadmap.md`: step 23 (`graph-idle-drift`) and its check by hand; `CLAUDE.md` project status

## 2. Drift (`graph.js`)

- [x] 2.1 Per-dot parameters (amplitude 3, periods 8–12s per axis, random phases) and base edge endpoints read when drift starts
- [x] 2.2 One `requestAnimationFrame` loop over drifting graphs: translate node `<g>`s, rewrite edge endpoints, 2s smoothstep ramp, drop disconnected graphs, stop when empty
- [x] 2.3 Start after the entrance settles (`Promise.allSettled` of its animations), at once after a theme-edit redraw, never under reduced motion; reset and stop if reduced motion turns on
- [x] 2.4 Code review fixes: pause graphs that are off screen or not displayed (IntersectionObserver), hold still while a tag is highlighted, a per-graph clock capped at 100ms a frame

## 3. Tests and checks

- [x] 3.1 pytest: the rendered graph carries no `transform` on node groups (no-JS is still); `graph.js` guards the drift's start and every frame with `if (reducedMotion.matches` (a source check; the behaviour is 3.2)
- [ ] 3.2 Check in a browser: drift after the entrance and after a skip, edges stay attached, labels follow, theme rename keeps drifting, reduced motion still, hover and click still work
- [x] 3.3 `uv run ruff check . && uv run ruff format .` and the full `pytest`
