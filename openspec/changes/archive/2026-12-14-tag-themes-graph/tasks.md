# Tasks

## 0. Decide the open questions first

- [x] 0.1 (Settled 2026-12-13: dark canvas, loose faded, list only on phones, networkx; recorded in design.md and the frontend planning doc.) With the user, settle design.md's open questions 1–4 (dark canvas, loose tags in the drawing, phones, networkx vs hand-written). Record each answer in design.md and `docs/frontend-planning-doc.md` → Deferred Decisions. Update this task list if an answer changes the work (e.g. a `networkx` dependency, design-system tokens for a dark page).

## 1. Shapes and dependency

- [x] 1.0 Add `networkx` (and `numpy`, which `spring_layout` needs) to `backend/pyproject.toml` and run `uv sync` (lockfile updated). Verify: `uv run python -c "import networkx"`, and the backend image builds.

- [x] 1.1 `schemas/tags.py`:
  - a `ThemeName` type (trimmed, 1–40, "Theme names are at most 40 characters");
  - `ThemeAssign` (1–20 tags, normalized; exactly one of `theme`/`loose`);
  - `ThemeAssignOut`, `ThemeRename`, `ThemeRenameOut`;
  - `TagWithCount` gains `theme` and `loose`;
  - all exported from `schemas`.

  Verify: `schemas/tests` cases (normalizes " Ocean " to `ocean`; 21 tags refused; neither or both of theme/loose refused; a 41-character name refused).
- [x] 1.2 `schemas/filaments.py`: `FilamentOut.unthemed_tags: list[str] = []`, sorted. Verify: schema test.

## 2. Model and services

- [x] 2.1 `Theme(name, slot)` with a case-insensitive unique name, unique `slot` 0–11, `Tag.theme` (nullable FK, `SET_NULL`), `Tag.loose` (default false), a check that a loose tag has no theme, and an additive, reversible migration. Verify: model tests for the constraints.
- [x] 2.2 `services.assign_theme(tags, theme | None)`:
  - create-or-reuse a theme matched ignoring case;
  - pick the lowest free slot;
  - enforce the 12-theme limit;
  - mark tags loose, or clear loose;
  - delete themes left empty;
  - run in one transaction;
  - raise `TagNotFound` and `ThemeLimit`.

  Verify: `backend/tests/test_themes.py`, covering an existing theme, a new theme, case reuse, loose, an unknown tag (nothing changed), the limit, an emptied theme deleted, and slot reuse after a delete.
- [x] 2.3 `services.rename_theme(old, new)`: raise `ThemeNotFound` and `ThemeNameTaken` (a case-only change is allowed); keep the slot. Verify: tests from the spec.
- [x] 2.4 `services.merge_tags`: carry over the theme or loose mark as the spec says, and delete an emptied theme. Verify: extend `test_tag_dedup.py` with "theme carried over" and "target keeps its theme".
- [x] 2.5 `queries.tag_counts()` returns theme and loose; `FilamentOut.unthemed_tags` is filled for create, update and get responses. Verify: query test; API create/update responses list only unthemed, non-loose tags.
- [x] 2.6 `queries.tag_graph()` returns nodes (name, count, theme, slot, loose) and edges (a, b, shared, Ochiai weight) from live filaments only. Verify: tests for an edge from a shared note, no edge across soft-deleted notes, a tag only on deleted notes left out, and the weight (3 shared of 8 and 5 → 0.474).

## 3. API

- [x] 3.1 `api/themes.py`: `POST /api/themes/assign` (200; 404 "There's no tag <name>"; 422 limit or name) and `POST /api/themes/rename` (200; 404 "There's no theme <name>"; 422 "There's already a theme <name>; move the tags instead"), behind the token, registered in `api/api.py`. Verify: API tests for each status and for 401 without the token.
- [x] 3.2 `GET /api/tags` includes theme and loose. Verify: extend the existing tags API test.

## 4. MCP server

- [x] 4.1 Add the `set_tag_theme(tags, theme=None)` tool (non-destructive, idempotent) and `rename_theme(theme, new_name)` (destructive), with descriptions taken from the shared models and the replies from the spec. Verify: `mcp_server/tests` for the tool list (twelve, with annotations), each reply, and the 404/422 messages passed through speakably.
- [x] 4.2 The `list_tags` reply is grouped by theme (themes by most-used tag, then "No theme yet:", then "Loose:"). The `create_filament`/`update_filament` replies add "No theme yet: …" before the id. Verify: formatter tests from the spec scenarios.
- [x] 4.3 `INSTRUCTIONS`: theme "No theme yet" tags silently (existing theme, a new theme, or loose for kinds of note); move themed or loose tags and rename themes only after a read-back and a yes. Verify: instructions test; extend the end-to-end `live_server` MCP test with a save that returns "No theme yet", then `set_tag_theme`, then a `list_tags` showing the theme.

## 5. Graph layout

- [x] 5.1 `ui/graph_layout.py`: a pure function from nodes and edges to positions and theme-label positions. It seeds by theme sector (slot), runs `networkx.spring_layout` (fixed `seed` and `iterations`, `pos` = the seeds, weighted by edge weight, plus weak same-theme layout-only edges), and fits to the canvas with label margins. Verify: unit tests without the database: the same input gives the same output; every node and label inside the canvas; two themes with no edges between them end up farther apart than their own members; 300 nodes under 200 ms.

## 6. Web UI

- [x] 6.1 The `graph-bg` dark canvas token and theme colour tokens (12 slots plus grey, tuned for the dark canvas) in `ui/tailwind/source.css`. Record them in `docs/design-system.md` as the one dark exception. Verify: extend `test_web_mobile.py`'s contrast check: every label colour reaches 4.5:1 on `graph-bg`.
- [x] 6.2 `GraphView` at `/graph` (`HtmxLoginRequiredMixin`) and `ui/templates/ui/graph.html`:
  - the inline SVG (a group labelled "Tag graph" and described by the theme list; edges; node links `/?tag=…` with accessible names; `data-neighbours`; theme labels);
  - the theme list;
  - the empty state;
  - loose tags and their edges at reduced opacity;
  - the canvas hidden below 768px (theme list only).

  Verify: `backend/tests/test_web_graph.py`, covering signed-out redirect, empty state, nodes and edges present, deleted notes left out, node hrefs and aria-labels, theme colours and the grey for unthemed, and the list order.
- [x] 6.3 Edit forms. POST `/graph/themes` (rename) and `/graph/tags` (move to a theme, a new theme, no theme, or loose) call the services. Without HTMX: redirect to `/graph`. With HTMX: return the graph and list. A refusal returns 422 with the message beside the field and nothing changed. Signed-out posts get 401 (existing mixin). Verify: web tests for rename, move, name taken, limit, and signed-out.
- [x] 6.4 `ui/static/js/graph.js`: highlight the neighbours on `pointerenter`/`focusin`, clear it on leave/`focusout`, and do nothing if the SVG is missing. Load it with `defer` on `/graph` only. Verify: by hand (in section 8).
- [x] 6.5 Header "Graph" link before "Upload", 44px target below 768px. Verify: extend the shell test.

## 7. Edge and docs

- [x] 7.1 `edge/Caddyfile`: allow `/graph`, `/graph/themes` and `/graph/tags` exactly. Verify: the Caddyfile test, if there is one, or curl checks in 8.1.
- [x] 7.2 Docs:
  - **PRD:** themes and the tag graph in scope, auto-linking still a non-goal, ten → twelve tools;
  - **backend planning doc:** model, routes, tools;
  - **frontend planning doc:** `/graph`, the settled deferred decisions;
  - **design-system:** theme colours;
  - **roadmap:** step 20 plus its checks by hand;
  - **CLAUDE.md:** status, domain rules for themes, edge paths, twelve tools.
- [x] 7.3 `uv run ruff check . && uv run ruff format .` and the full `uv run --env-file .env pytest` pass.

## 7b. Code review fixes (one round)

- [x] 7b.1 Themes with no tag on a live note no longer count toward the 12 or block a name (deleted before a create or rename). Verify: `test_themes.py` hidden-theme tests.
- [x] 7b.2 Every theme write takes one advisory lock: parallel first themes no longer fail, and a theme can't be deleted while another call fills it. Verify: `test_themes_concurrency.py` (fails without the lock).
- [x] 7b.3 The Move form sends existing themes as `theme:<name>`, so a theme named like a choice (`__loose__`) still works. Verify: web test.
- [x] 7b.4 The graph's edge query lost a redundant third join of the tag links. Verify: the join-count test (fails with the old filter).

## 8. Checks by hand (added to the roadmap)

Tracked in `docs/roadmap.md` → "Waiting on you: checks by hand" (Step 20 items), where they're ticked off; checked here once listed there.

- [x] 8.1 Deploy: `docker compose --profile public up -d --build`, then `docker compose --profile public restart edge`. Curl the edge: `/graph` → 302 to login; `/graph/x` → 404; `/api/themes/assign`, `/api/`, `/admin/`, `/o/introspect/` → 404.
- [x] 8.2 Connector: reconnect in the Claude app so it sees twelve tools.
- [x] 8.3 First tidy: ask Claude to "tidy my themes". It proposes themes and loose tags for the existing tags, and sets them only after your yes. `/graph` then shows coloured, named clusters.
- [x] 8.4 Capture: dictate a note that needs a new tag. The reply you hear is only "Saved …", and the new tag shows in a theme on `/graph`.
- [x] 8.5 Desktop: hover and tab across nodes (neighbours highlight); click a tag (the feed filters); rename a theme and move a tag from the list; reload (same layout).
- [x] 8.6 Phone and screen reader: `/graph` at 375px shows only the theme list, with no sideways scroll and tappable tags and forms. VoiceOver or NVDA reads the theme list and the node names.
