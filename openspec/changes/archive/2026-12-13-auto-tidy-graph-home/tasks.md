# Tasks

## 1. MCP server: tidy after every save

- [x] 1.1 `mcp_server/src/filaments_mcp/server.py` `INSTRUCTIONS`: replace the two theme bullets with the tidy rule from the `tag-themes` spec:
  - after every `create_filament`/`update_filament`, tidy without asking: theme "No theme yet" tags, and move themed or loose tags, start or rename themes when clearly better;
  - keep themes stable;
  - use the `list_tags` reply already seen, calling it only if not seen in the conversation;
  - never mention themes, so the reply is only the save result;
  - on "tidy my themes", do it, then say in a sentence what changed.

  Keep the merge rule (read-back and yes). Verify: instructions test checks the new wording and that "only after they say yes" no longer applies to themes (the merge sentence stays).
- [x] 1.2 `rename_theme`: annotations become `SETS_THEME` (non-destructive, idempotent); its description drops "Only after reading the rename back to the user and hearing yes". `set_tag_theme`'s description drops "move other tags only after the user says yes". Verify: the tool-list test for annotations (`rename_theme` non-destructive and idempotent; `merge_tags` still destructive) and description tests.
- [x] 1.3 The end-to-end `live_server` MCP test still passes: twelve tools, `rename_theme` without the destructive hint.

## 2. Web UI: the graph in the empty pane

- [x] 2.1 `ui/graph.py`: extract `drawing_context()` (`graph`, `has_tags`, from `tag_graph()` + `layout()`), and have `_context()` use it. Verify: the existing `test_web_graph.py` passes unchanged.
- [x] 2.2 Move the `<svg>` block from `graph_section.html` into `ui/partials/graph_drawing.html`, with `aria-describedby="theme-list"` only when `describedby` is set (on `/graph`). Verify: `/graph` HTML unchanged apart from whitespace (existing tests).
- [x] 2.3 `FeedView._detail`: with no filament and not missing, add `home_graph = drawing_context()`. `detail_content.html`'s `{% else %}` branch:
  - a `hidden md:block` container with a visually hidden "Tag graph" heading;
  - the drawing, or "No tags yet. Tags appear here as notes are saved.";
  - a "Themes" link to `/graph`.

  Load `js/graph.js` (`defer`) on the shell. Verify: `backend/tests/test_web_graph.py` (or a new `test_web_home_graph.py`):
  - `/` with no filament open has the graph SVG, the node links and the "Themes" link, and no "Select a filament";
  - `/filaments/<id>` has no graph;
  - a missing filament shows not-found and no graph;
  - an HTMX close (`HX-Target: detail-pane` on `/`) returns the graph;
  - an HTMX delete returns the graph, without the deleted note's only tag;
  - no tags gives the empty message;
  - the container is hidden below `md`;
  - the shell loads `graph.js`;
  - the node positions on `/` equal those on `/graph`.
- [x] 2.4 Update tests that assert the placeholder text ("Select a filament to read it.") to expect the graph instead.
- [x] 2.5 `/graph`'s intro text: "Claude puts new tags in a theme" becomes "Claude keeps the themes tidy as notes are saved". Verify: test if one asserts the text.

## 3. Docs

- [x] 3.1 Docs:
  - **roadmap:** step 21 in the table, a settled-decisions section, and the checks by hand;
  - **CLAUDE.md:** status (step 21);
  - **backend planning doc:** the theme instructions and `rename_theme`'s annotation;
  - **frontend planning doc:** the empty pane shows the graph;
  - **design-system:** the dark canvas is also shown in the home pane;
  - **PRD:** if it describes the tidy-on-request rule.
- [x] 3.2 `uv run ruff check . && uv run ruff format .` and the full `uv run --env-file .env pytest` pass.

## 3b. Code review fixes (one round)

- [x] 3b.1 The layout is cached (`ui.graph._cached_layout`, `lru_cache` keyed on the frozen nodes and edges): every home load, close and delete was rerunning a ~150 ms (50 tags) to ~800 ms (300 tags) spring layout. Verify: `test_layout_reused_until_the_graph_changes`.
- [x] 3b.2 Instructions: tidy from a current `list_tags` (call it again unless one came just before the save), so a theme renamed on the web isn't recreated. Verify: `test_instructions`.
- [x] 3b.3 Instructions: at the 12-theme cap, use the closest existing theme silently. Verify: `test_instructions`.
- [x] 3b.4 design.md: the risk of Claude undoing manual placements (moves as well as renames) is recorded as accepted under option B; `rename_theme`'s idempotent hint is justified by MCP's definition.
- [x] 3b.5 At archive (done): rewrite `openspec/specs/tag-themes/spec.md`'s Purpose ("renames or moves only after the user says yes"), which the delta can't change.

## 4. Checks by hand (added to the roadmap)

Tracked in `docs/roadmap.md` → "Waiting on you: checks by hand" (step 21 items).

- [x] 4.1 Deploy with `docker compose --profile public up -d --build` (no edge change). Curl `/` → 302 to login.
- [x] 4.2 Connector: reconnect in the Claude app so it gets the new instructions; `rename_theme` no longer asks for confirmation.
- [x] 4.3 Capture: dictate a note. You hear only "Saved …". Claude may call theme tools afterwards without asking; `/graph` shows the result.
- [x] 4.4 Desktop: sign in and the home pane shows the graph. Open and close a filament (the graph comes back, neighbours highlight on hover); delete one (the graph comes back); click a node (the feed filters, the graph stays).
- [x] 4.5 Phone: `/` at 375px is unchanged, with the feed only and no sideways scroll.
