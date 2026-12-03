# Proposal

## Why

Claude smooths out how the user talks when it saves a dictated note. There's no shared definition of "cleans up the spoken text" (PRD, Capture via Claude). The rules that do exist are split between claude.ai memory (which only works in the Claude app and is mixed in with unrelated rules) and the connector's built-in instructions. The user wants Claude to keep their voice and get better at it over time, without any extra work on their part. Their exact words are the best evidence of that voice, and today they're thrown away at every capture.

Phase: **Future** (after Phase 2), per `docs/PRD.md`. It improves the Phase 1 capture path and adds to the Phase 2 web UI. It's roadmap step 17.

## What Changes

- **Original dictation kept.** `create_filament` and `update_filament` take an optional `dictation`: the user's words exactly as received. Each one is stored as its own dated record on the filament, never edited, and **not** searched. Notes Claude writes itself (a recipe, a summary) and notes from before this change have none.
- **Writing guide.** One short Markdown document stored in Filaments. Claude reads it before writing and follows it. It's seeded with the rules decided on 2026-12-02:
  - cleanup level 2: remove "um"/"uh", filler "like", stutters and false starts; keep the user's wording, hedges included; never reword or summarise;
  - first person, never mention Claude, no sign-offs;
  - date to-do lists; tag longer notes generously; reuse tags, at most 8; dates as YYYY-MM-DD;
  - delete only when asked;
  - one dictation is one note, never split;
  - "add to a note" appends, and the note is woven together only when the user asks;
  - structure (headings, bold, bullets) where it helps, with sentences kept at level 2;
  - titles are plain descriptive labels;
  - 2–3 short voice examples, quoted from the user's dictations.
- **Changing the guide from chat.** The user says "remember…". Claude reads the change back and saves it only after the user confirms. A change made in the web UI in the meantime is never overwritten (version check).
- **Voice check on request.** A read-only tool lists recent notes next to the user's original dictations. Claude compares them, then suggests guide changes and new example quotes for the user to approve.
- **MCP tools: six → nine.** The three new tools are `get_writing_guide`, `update_writing_guide` and `list_dictations`. Each maps one-to-one onto a new API route. The server instructions tell Claude to:
  - read the guide before its first write in a conversation;
  - pass the user's words through unchanged as `dictation`;
  - change the guide only after a confirmed read-back.
- **Web UI.**
  - A read-only "What I said" section, folded away under an open filament, lists each original with its date and time.
  - A new `/guide` page shows the guide and lets the user edit it.
  - The header links to the guide.
  - The edge allowlist adds `/guide`.
- **Rules leave claude.ai memory.** The four filament rules in claude.ai memory move into the guide, and the user deletes them from memory (a check by hand).

## Capabilities

### New Capabilities
- `writing-guide`: the stored guide Claude writes by. Covers its content and size limit, reading it and changing it (API, MCP tools, version check, confirmed changes), the `/guide` web page, and the seeded rules.
- `original-dictations`: keeping the user's exact words with each capture and addition. Covers storage, the read-only rule, exclusion from search, the `list_dictations` route and tool used for voice checks, and the "What I said" section in the web UI.

### Modified Capabilities
- `mcp-tools`:
  - nine tools instead of six;
  - `create_filament` and `update_filament` accept `dictation`;
  - the server instructions point Claude at the guide.
- `filament-api`: create and update accept `dictation`; an update that sends `dictation` must also send `body`.
- `shared-schemas`: `FilamentCreate` and `FilamentUpdate` gain `dictation`; there are new guide and dictation shapes.
- `web-ui`: the detail pane shows "What I said"; the header links to the guide.
- `remote-access`: the edge allowlist adds `/guide`.

## Impact

- **Code:**
  - `schemas/` gains the `dictation` field and a new `schemas/guide.py`.
  - `backend/filaments/` gains `Dictation` and `WritingGuide` models, migrations (including a seeded guide) and services.
  - `backend/api/` gains guide and dictation routes.
  - `mcp_server/` gains three tools, new instructions and formatting.
  - `backend/ui/` gains the guide page and the "What I said" section.
  - `edge/Caddyfile` adds `/guide`.
- **Data:** two new tables. Dictations are deleted along with their filament when the 30-day purge hard-deletes it. Backups already cover the whole database.
- **Docs:** the PRD's capture flow, the backend planning doc (data model, API, MCP tools), roadmap step 17, and CLAUDE.md.
- **No conflict with the hard rules.** All judgment stays in Claude, and the server only stores text: no server-side AI, no embeddings.
- **Deployment:** the `web` and `mcp` images are rebuilt and the edge is restarted (the Caddyfile changes). Claude picks up the new tools when the connector reconnects.
- **Not decided here:** the backend planning doc's Deferred Decisions are untouched.
