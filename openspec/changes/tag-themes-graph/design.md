# Design

## Context

Tags are the only relation between notes (`Tag` ↔ `Filament` M2M). There are 21 notes and 47 tags, about half of them used once. `journal` is on 8 notes across every topic. The user wants an Obsidian-like picture: coloured, named clusters of concepts joined by the bridges between them.

The constraints shaping this:
- no server-side LLM, so the server can't name clusters;
- no JS framework or Node, with hand-written JS only where HTMX can't do it;
- no auto-linking between notes;
- MCP tools map 1:1 onto `/api/` routes, and the MCP server is a thin client;
- tool replies must be speakable;
- the design system is light-only; `/graph`'s canvas is the one settled exception.

The decisions made while exploring this were:
- nodes are tags (not notes, not concepts pulled from note text);
- Claude curates **themes**;
- new tags are themed **silently**, prompted by the save reply (**option B**: no extra call on every capture);
- tidying is on request, with confirmation.

## Goals / Non-Goals

**Goals:**
- A `/graph` page that reads like the reference: clusters by colour and name, node size by use, bridges visible.
- Cluster membership is stable and owned by Claude or the user, never by a layout algorithm.
- Capture stays one call in the common case; theming adds at most one silent call, only when a new tag appears.

**Non-Goals:**
- Note-to-note links, `[[wiki link]]` resolution or backlinks (a separate later step).
- Physics, dragging or animation. A force simulation in the browser is possible later; this design keeps the server layout.
- Themes in search or filters (`/?theme=…`). Clicking a tag filters by tag only.
- Version-checking theme edits.

## Decisions

### Themes own membership; the layout only draws it
`Theme(name, slot)` plus `Tag.theme` (nullable FK, `on_delete=SET_NULL`) and `Tag.loose` (bool).

*Alternative:* community detection (e.g. Louvain) picks the clusters and Claude only names them. Rejected because clusters shift whenever a note is added, so stored names drift onto the wrong group, and the user can't fix a grouping by hand. With themes, the algorithm decides only *where* things go, never *what belongs together*.

- **Loose is a separate flag, not a reserved theme.** It keeps "no theme on purpose" (`journal`) distinct from "not decided yet" (a brand-new tag). The save reply only nags about the second kind. Without it, every journal capture would say "No theme yet: journal".
- **Colour slot** (0–11) is chosen once, at creation, as the lowest free slot, so colours don't reshuffle when a theme is deleted.
- **The 12-theme cap** matches a palette that stays distinguishable. More would make colours meaningless.
- **Empty themes are deleted** inside the same service calls that empty them (set, merge). No delete-theme tool is needed.
- **Hidden themes are deleted lazily** (found in the code review): a tag keeps its row and theme when its last live note is edited away, deleted or purged, so its theme shows nowhere but would still take one of the 12 places and block its name. `assign_theme` and `rename_theme` delete themes with no tag on a live filament first. If a hidden tag is used again later, it comes back unthemed and Claude themes it.
- **One lock for every theme write** (found in the code review): `assign_theme`, `rename_theme` and `merge_tags` take a transaction-scoped Postgres advisory lock (`pg_advisory_xact_lock`). Row locks can't serialize the first themes (there are no rows), and parallel `set_tag_theme` calls all took slot 0 (IntegrityError, 500). The lock also stops one call deleting a theme another is filling. Theme writes are rare, so serializing them costs nothing.

### Where the code lives
- **`schemas/tags.py`:**
  - `TagWithCount` gains `theme: str | None` and `loose: bool`;
  - new `ThemeAssign(tags: list[str], theme: str | None, loose: bool)`, which validates that exactly one of theme and loose is set, normalizes tags, and caps them at 20;
  - `ThemeAssignOut`, `ThemeRename(theme, new_name)`, `ThemeRenameOut`;
  - a shared `ThemeName` annotated type (trim, 1–40).
- **`schemas/filaments.py`:** `FilamentOut.unthemed_tags: list[str] = []`.
- **`filaments/services.py`:**
  - `assign_theme(tags, theme | None)` and `rename_theme(old, new)`, raising `TagNotFound`, `ThemeNotFound`, `ThemeNameTaken` and `ThemeLimit` (the routes map them to 404/422 with the speakable details in the specs);
  - `merge_tags` gains the theme carry-over;
  - all in one transaction, like every tag write.
- **`filaments/queries.py`:** `tag_counts()` is extended with theme and loose (one query with `select_related`); new `tag_graph()` returns nodes and weighted edges for live filaments. Edges come from one SQL self-join on the M2M through-table, filtered to live filaments. At hundreds of notes that's milliseconds.
- **`api/themes.py`:** a new router at `/api/themes` with `POST /assign` and `POST /rename`. It's a new router rather than more of `api/tags.py` because themes are their own resource; the merge route stays where it is.
- **`mcp_server`:**
  - `set_tag_theme(tags: list[str], theme: str | None = None)` builds `ThemeAssign(loose=theme is None)`, so a missing theme means loose;
  - `rename_theme(theme: str, new_name: str)`;
  - API 404/422 details pass through the existing error translator unchanged (they're already written as speakable sentences);
  - `list_tags` and the create/update formatters are updated;
  - the instructions gain the two theme rules.

### Silent theming is driven by the save reply
The server already knows which tags are unthemed. Putting them in `FilamentOut` lets the MCP formatter add one sentence, and lets the server instructions (not the writing guide, since this isn't about writing) tell Claude what to do. This follows the close-tag pattern: the server signals, Claude fixes it without asking.

*Alternative:* a `theme` argument on `create_filament`. Rejected because it makes Claude think about themes on every capture, and it widens the most important tool.

`set_tag_theme` is annotated non-destructive and idempotent. claude.ai then shouldn't ask for confirmation, which silent use needs. The instructions, not the annotation, stop Claude from silently *moving* already-themed tags. That's an instruction-level guarantee only (see Risks).

### Edge weight
Edge weight is `shared / sqrt(count_a × count_b)` (the Ochiai or cosine coefficient). `journal`–`dreams` (sharing 3 of 8 and 5 notes) scores 0.47. `the-greys`–`dreams` (2 of 3 and 5) scores 0.52. So the topical pair outweighs the hub, which is what the faded-`journal` question was really asking for. Raw counts would make `journal` the centre of the picture.

### Layout: deterministic, seeded by theme, computed per request
Steps:
1. Seed each node in its theme's sector: the canvas is divided into 12 sector anchors indexed by colour slot, and unthemed and loose tags start near the centre.
2. Run a fixed number of force-directed iterations with a fixed random seed. Edge weight sets spring strength, and nodes in the same theme get a weak extra attraction.
3. Fit to the canvas with label margins.
4. Place each theme label at its tags' centroid, nudged outward.

Same input gives the same output, and themes keep their rough place as notes arrive. About 50–300 nodes take well under 100 ms in pure Python, so there's no cache. The layout lives in `ui/graph_layout.py`, a pure function from nodes and edges to positions, unit-tested without the database. It uses `networkx.spring_layout` with `seed`, `pos` (the theme-sector seeds), `weight` and a fixed `iterations`. Same-theme attraction is added as extra weak edges in the layout graph only. *Alternative:* a hand-written force layout of about 80 lines. Rejected because networkx is pure Python and well tested, and a seeded `spring_layout` with initial positions is exactly what's needed; it's a backend-only dependency and never reaches the MCP server or `schemas`. `spring_layout` needs **numpy**, so numpy is a backend dependency too (found during apply; the user chose to add it rather than hand-write the layout).

### Rendering
The template `ui/graph.html` emits the SVG:
- `<g role="group" aria-label="Tag graph" aria-describedby="theme-list">`;
- per edge, a `<line>` with stroke width from the weight;
- per node, an `<a href="/?tag=…" aria-label="dreams, 5 notes">` wrapping a `<circle>` and a `<text>`;
- `data-neighbours` on each node for `graph.js`.

**Dark canvas:** the SVG sits on a dark panel (`graph-bg`, near `#1a1a1a`), the one exception to the light-only design system. The header, theme list and forms keep the light tokens. Theme colours become new design tokens: 12 hues tuned for the dark canvas (node fills, and label text at AA contrast on `graph-bg`), plus grey for unthemed. Theme names use JetBrains Mono, tag labels Inter.

**Loose tags** are drawn at reduced opacity, as are their edges. They take part in the layout like any tag, so they still show bridges.

**Phones:** below 768px the canvas isn't shown (`hidden md:block`) and the theme list is the page. The server still renders both, so there's one template and no user-agent sniffing. `graph.js` (~60 lines) toggles a `.is-dim` class from `data-neighbours` on `pointerenter`/`focusin`.

### Web edits
The theme list renders one small form per theme (rename) and per tag (a select of themes plus "New theme…", "No theme" and "Loose"). They post to `/graph/themes` and `/graph/tags`, which call the same services as the API. Errors use the existing field-error pattern. With HTMX, a successful post returns the whole graph and list (`hx-target="#graph"`), because one move can recolour and reposition many nodes; partial updates aren't worth the complexity. Without JS it's POST, then redirect to `/graph`. Both views use `HtmxLoginRequiredMixin`.

## Risks / Trade-offs

- **[Claude ignores "don't move themed tags silently"]** → It's reversible and low-stakes: the user moves it back on `/graph`. The instructions are tested by the end-to-end MCP check. `rename_theme` is marked destructive as a second guard.
- **[Claude skips the silent theming]** → Tags stay grey, and "No theme yet" in `list_tags` and the graph makes it visible. A later "tidy my themes" pass catches up.
- **[Loose is overused or underused]** → The user can tidy on request and edit on `/graph`. The instructions give `journal`/`todo` as examples.
- **[Theme sprawl]** (many one-tag themes) → The 12-theme cap and its speakable refusal push Claude to reuse themes.
- **[Layout jumps a lot when a note adds a bridge]** → Theme-sector seeding limits it. If it's still jumpy, storing positions is a later option (not designed here).
- **[Large tag sets]** (hundreds) → Labels collide. Accepted for now; the open question about phones and a future "hide tags under n notes" filter cover it.
- **[Last write wins on theme edits]** → Acceptable: themes are cheap to redo and Claude only writes them silently for new tags.

## Migration Plan

1. An additive migration: the `Theme` table, `Tag.theme` and `Tag.loose` (default false). There's no data migration; all tags start unthemed.
2. Deploy with `docker compose --profile public up -d --build`, then `restart edge` (the Caddyfile changed). Curl `/graph` → 302 to login, `/graph/x` → 404, `/api/themes/assign` → 404.
3. Reconnect the connector (twelve tools).
4. In Claude: "tidy my themes". Claude proposes themes for the 47 existing tags, and they're set after the user says yes. This is the one confirmed bulk pass. After it, only new tags are themed silently.

Rollback: the migration is reversible (drop columns and table). Older code ignores the new columns.

## Open Questions

Settled with the user on 2026-12-13: a dark canvas, loose tags faded, list only on phones, `networkx`.

1. **Does `get_filament` mention themes?** Assumed no (the specs leave it out). Raise it if Claude seems to need them when reading.
