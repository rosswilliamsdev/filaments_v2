# Proposal

## Why

Step 20 shipped themes and the tag graph, and both work. Two things still get in the way:

- **Themes drift.** Only *new* tags get a theme without asking. Moving a tag that already has a theme, or renaming a theme, waits for the user to say "tidy my themes" and confirm. The user doesn't want to manage this. On 2026-12-13 they decided (option B) that Claude should re-tidy the themes on every save and edit, without asking.
- **The graph is a page away.** The home screen's detail pane says "Select a filament to read it." whenever nothing is open, including on every sign-in. The user wants the graph there instead, so the first screen they see is the map of their notes.

Phase: **Future**, proposed as roadmap step 21. It builds on step 20 (`tag-themes`, `tag-graph`) and steps 13–16 (the feed, the detail pane, the mobile layout).

## What Changes

- **Claude tidies themes after every save, without asking.** After each `create_filament` or `update_filament`, Claude:
  - themes the tags the reply lists as "No theme yet", as today;
  - may also move tags that already have a theme or are loose, start a theme, or rename a theme, when that clearly makes the groups better.

  It doesn't ask first and doesn't mention themes to the user, so a capture still sounds like one "Saved …" reply.
- **This replaces step 20's confirm-first rule.** Moving a themed or loose tag and renaming a theme no longer need a read-back and a yes. "Tidy my themes" still works on request: Claude does it, then says in a sentence what changed.
- **`rename_theme` becomes non-destructive** (and idempotent), like `set_tag_theme`. Otherwise claude.ai would ask for confirmation, which silent use can't have. Its description and `set_tag_theme`'s drop "only after the user says yes".
- **`merge_tags` is unchanged.** It deletes a tag, can't be undone, and still needs a read-back and a yes.
- **The graph on the home screen.** At `/`, from 768px wide, the detail pane shows the tag graph whenever no filament is open: on first load, after signing in, after closing a filament and after deleting one. It replaces "Select a filament to read it." It's the same drawing as `/graph`: the same layout, colours and links, with neighbour highlighting from `graph.js`. A "Themes" link under it goes to `/graph`, where the theme list and its edit forms stay.
- **Phones are unchanged.** Below 768px the feed fills the screen when nothing is open, as it does today.
- **`/graph` stays** as the full page with the theme list.

## Conflicts and open questions

- **This reverses a step 20 decision.** Step 20's design ("tidying is on request, with confirmation") and the `tag-themes` spec ("Claude themes new tags silently and tidies only with a yes") are replaced. The user decided this on 2026-12-13, with silent re-tidying weighed against the confirm-first rule. Step 20's design listed "Claude ignores 'don't move themed tags silently'" as a risk. That's now the intended behaviour.
- **No server-side LLM, so web edits aren't tidied.** A tag added in the web editor or by an upload stays unthemed until Claude's next save, which tidies everything. The user can also place it on `/graph`.
- **More tool calls per capture.** A save can now be followed by a few `set_tag_theme` and `rename_theme` calls. Claude already calls `list_tags` before choosing tags, so usually no extra read is needed. The capture stays one spoken "Saved …".
- **Churn.** Re-tidying on every save could keep renaming and reshuffling themes. Theme colours follow a fixed slot and the layout is seeded by slot, so a rename never recolours or moves a cluster. The instructions also tell Claude to change things only when the grouping is clearly better, not for small gains.
- **The dark canvas on the home page.** `docs/design-system.md` makes the `/graph` canvas the one exception to light-only. This change puts the same canvas in the home pane. That widens the exception without adding a new one.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `tag-themes`: renaming is non-destructive and needs no yes. The requirement "Claude themes new tags silently and tidies only with a yes" becomes "Claude tidies themes after every save".
- `mcp-tools`: `rename_theme` moves from destructive to non-destructive in the tool annotations.
- `web-ui`: with no filament open, the detail pane shows the tag graph, not a placeholder. This covers the shell, close and delete scenarios.
- `tag-graph`: the graph also appears in the home page's detail pane.

## Impact

- **Code:**
  - `mcp_server/src/filaments_mcp/server.py`: the instructions, the `set_tag_theme` and `rename_theme` descriptions, and `rename_theme`'s annotations.
  - `backend/ui/`:
    - the graph context shared by `/graph` and the pane (`ui/graph.py`);
    - the detail pane's empty state, in `detail_content.html` and a new graph partial;
    - the views that render the empty pane: `FeedView`, plus the close and delete paths;
    - `graph.js` loaded on the shell.
- **Dependencies, data, routes:** none. There's no migration, no new path, and no edge change.
- **Docs:** roadmap (step 21 and its checks by hand), CLAUDE.md (status), backend planning doc (theme instructions), frontend planning doc (the empty pane), design-system (the dark canvas also in the home pane).
- **Deploy:** `docker compose --profile public up -d --build`. Then reconnect the connector so Claude gets the new instructions and annotations.
