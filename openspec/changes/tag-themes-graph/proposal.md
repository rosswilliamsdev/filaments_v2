# Proposal

## Why

Twenty-one notes in, the tags already form recognisable groups: spirit and surrender, dreams and the night, Winnie and gratitude, lyrics and songwriting. But the web UI shows tags only as a flat list. The user wants a picture of those groups, like Obsidian's graph, with named, coloured clusters and the tags that bridge them. Naming a group takes judgment, and the server never runs a model. So Claude names and maintains the groups (**themes**), quietly, as it already maintains tags.

Phase: **Future** (after Phase 2), per `docs/PRD.md`; proposed as roadmap step 20. It builds on step 18 (`tag-deduplication`: `list_tags`, `merge_tags`) and steps 12–16 (the web UI shell).

## What Changes

- **Themes.** A theme is a short name ("Night", "Spirit") that groups tags. Each tag belongs to at most one theme. A tag can also be marked **loose**: it says what kind of note something is (`journal`, `todo`) rather than what it's about, so it deliberately has no theme. Themes and the tag-to-theme mapping are the only new stored data. Nothing links note to note.
- **Claude themes new tags silently.** When `create_filament` or `update_filament` saves a tag that has no theme and isn't loose, the reply names it: `Saved "…" with tags dreams and ocean. No theme yet: ocean.` The server instructions tell Claude to give it an existing theme, a new one, or mark it loose, with the new `set_tag_theme` tool, without asking or telling the user. Most captures reuse themed tags, so they need no extra call.
- **Tidying happens only on request.** When asked ("tidy my themes"), Claude reads the themes in `list_tags`, suggests renames and moves, reads them back, and changes anything only after the user says yes. That uses `rename_theme` and `set_tag_theme`. The instructions limit silent `set_tag_theme` calls to tags that have no theme yet.
- **`list_tags` groups by theme.** Its reply lists each theme with its tags and counts, then the tags with no theme, then the loose tags, so Claude sees the themes whenever it picks tags.
- **Two new MCP tools**, each on its own API route: `set_tag_theme(tags, theme?)` and `rename_theme(theme, new_name)`, making twelve tools.
- **A graph page, `/graph`** (header link "Graph"): tags drawn as nodes sized by how many notes use them, joined when they share a note, coloured and labelled by theme. Loose and unthemed tags are grey. Positions are computed on the server in Python and drawn as inline SVG, so the page works without JavaScript. Every node is a link to the feed filtered by that tag (`/?tag=…`). A small hand-written script highlights a tag's neighbours on hover and focus. There is no new JS framework, no Node, and no physics library.
- **A theme list beside the graph.** It doubles as the text version for screen readers. The user can rename a theme and move a tag to another theme, to no theme, or to loose. Plain forms, with HTMX where it helps.
- **Merging keeps themes.** `merge_tags` keeps `into_tag`'s theme. If `into_tag` has none, it takes `from_tag`'s theme. A theme left with no tags is deleted.
- **Edge allowlist.** `/graph` and its form paths are added to `edge/Caddyfile`.

## Conflicts and open questions

- **PRD non-goal: "no automatic linking between notes".** This change doesn't break it: no note-to-note link is stored or inferred, and edges are just tags two notes already share. But the PRD should say plainly that a tag graph and Claude-curated themes are in scope and auto-linking still isn't.
- **Design system: "Light only … No dark mode."** *Settled (2026-12-13):* the graph canvas is dark, the one exception to light-only, written into `docs/design-system.md`. The header and theme list keep the light tokens.
- **`docs/frontend-planning-doc.md` said "No deferred decisions remain open."** This change reopened it; the answers are recorded there:
  - *Settled:* **loose tags** are drawn faded and still connected, so bridges like `journal` stay visible.
  - *Settled:* **phones** (below 768px) get the theme list only, not the drawing.
  - *Settled:* **layout code** uses `networkx` with `numpy` (new dependencies of `filaments-backend` only).
- *Out of scope, noted:* note 6 already holds Obsidian-style `[[Title]]` links that Claude wrote on request. Making those clickable (and drawing them) is user-requested linking and a separate later step, not part of this change.

## Capabilities

### New Capabilities
- `tag-themes`: what a theme and a loose tag are; the theme rules (names, limits, deleting empty themes); `set_tag_theme` and `rename_theme` (routes and tools); the "No theme yet" line in save replies; the silent-theming and confirm-before-tidying instructions.
- `tag-graph`: the `/graph` page: which tags and edges are drawn, edge weights, colours by theme, deterministic server-side layout, node links into the feed, neighbour highlighting, the theme list and its edits, and the text alternative.

### Modified Capabilities
- `mcp-tools`: twelve tools instead of ten. `list_tags` replies grouped by theme. `create_filament`/`update_filament` replies may end with "No theme yet: …". New server instructions.
- `tag-deduplication`: merging a tag carries its theme as described above.
- `web-ui`: the header gains a "Graph" link.
- `remote-access`: the edge allowlist adds `/graph` and its form paths.

## Impact

- **Code:**
  - `backend/filaments/models.py` + migration: `Theme` (name, colour slot) and `Tag.theme` (nullable FK) / `Tag.loose`.
  - `services.py`: set and rename theme, and the merge rule.
  - `queries.py`: tag counts with themes, and the graph's nodes and edges.
  - `backend/api/`: a themes router.
  - `schemas/`: theme shapes, `TagWithCount.theme`/`loose`, `FilamentOut.unthemed_tags`.
  - `mcp_server`: two tools, `list_tags` and save-reply formatting, instructions.
  - `backend/ui/`: the graph view, layout module, templates, `static/js/graph.js`, header link.
- **Dependencies:** `networkx` and `numpy` (backend only; `networkx.spring_layout` needs numpy).
- **Data:** an additive migration only; existing tags start with no theme. After deploy, one "tidy my themes" pass in Claude, with the user confirming, groups the existing tags.
- **Docs:** PRD (scope and non-goal wording), backend planning doc (model, routes, tools), frontend planning doc (`/graph`, reopened deferred decisions), design-system doc (theme colours), roadmap (step 20 and checks by hand), CLAUDE.md (status, domain rules, edge paths).
- **Deploy:** edge change, so `docker compose --profile public restart edge` and curl the new and blocked paths. Reconnect the connector so Claude sees twelve tools.
