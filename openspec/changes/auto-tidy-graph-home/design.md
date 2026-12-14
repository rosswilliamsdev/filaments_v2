# Design

## Context

Step 20 added themes and the tag graph:
- Claude names and maintains themes, a group of tags each with a fixed colour slot;
- `/graph` draws the tags as a server-laid-out SVG on a dark canvas;
- new tags are themed silently, prompted by "No theme yet" in the save reply;
- moving a themed or loose tag and renaming a theme need a read-back and a yes.

The user has now decided (2026-12-13, option B) to drop that last rule: Claude re-tidies after every save and edit, without asking. They also want the graph to be the home screen's resting state.

The constraints shaping this:
- **No server-side LLM.** Only Claude can judge a theme.
- **Voice mode later.** A capture must still end in one short spoken confirmation.
- **No JS framework.** Hand-written JS only where HTMX can't do it.
- **One empty-pane code path.** Every response that shows an empty detail pane builds its context with `FeedView._detail(feed, None, False)`: the full page, close, a phone tag tap, and delete (`FilamentDeleteView`). The template shows the placeholder in `detail_content.html`'s `{% else %}` branch.

## Goals / Non-Goals

**Goals:**
- Themes stay tidy with no effort from the user and no confirmation prompts.
- A capture still sounds like one "Saved …".
- The graph is what the user sees on the home screen whenever no filament is open.

**Non-Goals:**
- Tidying after web edits or uploads (there's no LLM on the server).
- Theme editing in the home pane (it stays on `/graph`).
- Showing the graph on phones' home screen.
- Making the pane's graph react to the feed's search or tag filters (e.g. highlighting filtered tags). It's a possible later refinement.
- Changing `merge_tags` (it still needs a yes).

## Decisions

### Tidying is driven by the instructions, not the reply
The server instructions say: after every `create_filament` or `update_filament`, tidy the themes without asking. Claude:
- themes "No theme yet" tags;
- moves tags (themed or loose) where another theme fits clearly better;
- starts or renames themes when a group has clearly outgrown its name.

Claude should keep themes stable, not change things for small gains, never mention themes, and end with only the save result. When the user asks to tidy, Claude does the same, then says in one sentence what changed.

Claude already calls `list_tags` before choosing tags. That reply plus the save reply is enough for the tidy. Otherwise, the instructions have Claude call `list_tags` again before tidying, for example on an `update_filament` late in a conversation. Themes can change on `/graph` in the meantime, and `set_tag_theme` with a name that no longer exists would start a duplicate theme. That was found in the code review, which first had "only if not seen in this conversation". When a new theme is refused at the 12-theme cap, the instructions say to use the closest existing theme, silently (also from the review).

*Alternative:* a nudge in every save reply ("Tidy the themes."). Rejected because it adds a sentence to every reply that isn't for the user, and replies are meant to be speakable. The "No theme yet" sentence stays, because it carries data (which tags) and not just an instruction.

*Alternative:* tidy only when "No theme yet" appears. Rejected because that's today's behaviour and the user chose a full tidy.

### `rename_theme` is non-destructive
claude.ai asks for confirmation before destructive tools, and silent tidying can't have that. Renaming keeps every tag and the colour slot, and can be undone by renaming back, so `destructiveHint: false` is honest. It also gets `idempotentHint: true`. MCP defines that as "calling it again with the same arguments has no additional effect". A repeated rename fails, because the old name is gone, but changes nothing more. It uses the same `SETS_THEME` annotations as `set_tag_theme`.

The tool descriptions lose "only after the user says yes" and "move other tags only after the user says yes".

`merge_tags` stays destructive with its read-back rule: it removes a tag and can't be undone.

### Churn is held down by what already exists
- A rename keeps the slot, so the colour and the cluster's area stay put.
- The layout is seeded by slot, so moving one tag moves one node.
- The instructions' "only when clearly better" is the remaining guard.

If the themes still churn, the fallback is a rule such as "rename at most once a conversation", added to the instructions later.

### The graph in the empty pane reuses `/graph`'s pieces
- **`ui/graph.py`** gains `drawing_context()`: just the SVG data (`graph`, `has_tags`), built by `tag_graph()` plus `layout()`. `_context()` (for `/graph`) calls it and adds the theme list. There's one builder, so the two drawings can't drift.
- **`ui/templates/ui/partials/graph_drawing.html`**: the `<svg>` block moves out of `graph_section.html` into this partial, which both `graph_section.html` and the pane include. A `describedby` variable sets `aria-describedby="theme-list"` on `/graph` only. The pane has no theme list, so it doesn't point at one. Each node's link already gives its name and count (the nodes are links with names like "dreams, 5 notes"), so the drawing has a text equivalent without the list.
- **`FeedView._detail`**: when there's no filament and it isn't a missing one, it adds `drawing_context()` under `home_graph`. Every empty-pane response goes through it (full page, close, phone tag tap, delete), so no view needs its own change. The missing-filament path doesn't build the graph.
- **`detail_content.html`**: the `{% else %}` branch becomes a `hidden md:block` container holding a visually hidden heading "Tag graph", the drawing (or "No tags yet. Tags appear here as notes are saved."), and a "Themes" link to `/graph`. Below 768px it stays hidden, as the placeholder was.
- **Node links** are plain `<a href="/?tag=<name>">`, as on `/graph`: a full page load that filters the feed and shows the graph again. *Alternative:* HTMX links that filter the feed in place and keep the pane. Rejected for now because it's more code for a small gain, and full loads are fast. It's noted as a possible refinement.
- **`graph.js`** is loaded with `defer` on the shell as well as `/graph`. Its listeners sit on `document`, so the graph works after HTMX swaps it into the pane, with no rebinding.
- **Sizing:** the SVG scales to the pane's width (`w-full h-auto`, viewBox 960×640) and sits in the pane's padding, centred vertically when there's room.

### Cost
`tag_graph()` is one query plus the self-join, so it runs on every home load, close and delete. The spring layout is the expensive part: about 150 ms at 50 tags and 800 ms at 300, measured in the code review. So `ui/graph.py` caches `layout()` with `functools.lru_cache(maxsize=4)`, keyed on the frozen nodes and edges. The layout is deterministic, so a cached result is exactly what a recomputation would give. Any change to tags, themes or note tags changes the key. Each worker process keeps its own cache. Phones get the drawing in the HTML but don't show it (`hidden md:block`). That's the same trade-off `/graph` made (one template, no user-agent sniffing).

## Risks / Trade-offs

- **[Claude reshuffles themes too often]** → Colour slots and the seeded layout keep the picture steady. The instructions ask for changes only when clearly better. The user can fix things on `/graph`. If it's still a problem, tighten the instructions.
- **[Claude undoes a placement the user made on `/graph`]** (a rename, or a tag moved by hand, changed back on the next save without a word; theme edits are last-write-wins) → Accepted under option B, and raised again in the code review. "Keep themes stable" is the only guard. If it becomes a problem, a later step could add a "placed by you" flag that Claude leaves alone. Not designed here.
- **[Extra tool calls slow captures]** → They come after the save, so the note is already safe. In voice mode, a slow tidy delays the spoken reply. Accepted by the user.
- **[Claude skips the tidy]** → Nothing breaks: themes just stay as they were, as in step 20.
- **[Keyboard users tab through many nodes in the pane]** → The skip link goes to the feed, and the nodes come after the feed in tab order. Accepted. The theme list on `/graph` is the shorter route.
- **[The dark canvas sits inside a light pane]** → The same treatment as `/graph`, where the canvas is already a rounded dark panel on the light page.

## Migration Plan

1. There's no migration and no edge change.
2. Deploy with `docker compose --profile public up -d --build`.
3. Reconnect the connector, so Claude gets the new instructions and `rename_theme`'s annotation.
4. Rollback: redeploy the previous image. Nothing stored changes shape.

## Open Questions

None. The user settled the tidy rule (option B) on 2026-12-13, and the pane's behaviour follows their description. Phones and `/graph` are unchanged.
