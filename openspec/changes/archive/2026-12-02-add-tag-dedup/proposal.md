# Proposal

## Why

Search relies on tags, but near-duplicates split notes across tags. Today's tags already include `dream`/`dreams`. The only defence is a rule that Claude should reuse tags from `list_tags`, and it can skip that. The user wants these duplicates never created in the first place, without being asked about tags.

Phase: **Future** (after Phase 2), per `docs/PRD.md`; roadmap step 18. It builds on step 17 (`add-voice-guide`), which must be archived first. This change edits that change's MCP tool list and the writing guide.

## What Changes

- **New tags close to an existing tag are refused.** Every filament write (API create and update, and web edits) refuses a tag that would be new but is close to a tag that already exists. The 422 names the existing tag, e.g. "dreams is close to your existing tag dream; use dream". Nothing is saved, and the existing tag always wins: there's no override.
  - "Close" is narrow: the same word apart from singular/plural, hyphens, or a missing, extra or swapped letter in tags of 7+ characters. A changed letter never counts (`peace`/`place` are different words).
  - One tag inside another (`gratitude-journal` next to `gratitude`) is allowed.
  - Tags the note already has are never refused.
- **Claude re-saves silently.** The server instructions tell Claude that when a save is refused for a close tag, it uses the existing tag and saves again without asking.
- **A writing-guide rule.** Before inventing a tag, Claude checks `list_tags` for plurals, synonyms and overlaps, and prefers the existing tag. It's added to the live guide by a data migration and to the default text.
- **Merging tags.** A new route, `POST /api/tags/merge`, and a new MCP tool, `merge_tags(from_tag, into_tag)`, move every note from one tag to another and remove the old tag. Claude reads the merge back and acts only after the user says yes. The tool count goes from nine to ten.
- **One-time cleanup.** A management command, `merge_close_tags`, lists today's close pairs by default (a dry run). With `--apply` it merges each pair onto the tag with more notes (the older tag on a tie). It's run once after the deploy, with the user's OK.

## Capabilities

### New Capabilities
- `tag-deduplication`: what "close" means; refusing close new tags on every write path; merging tags (route, tool, command); the writing-guide rule.

### Modified Capabilities
- `mcp-tools`: ten tools instead of nine; the server instructions say how to handle a refused close tag.

## Impact

- **Code:**
  - `schemas/tags.py`: a pure `close_tag` matcher and the merge shapes.
  - `backend/filaments/services.py`: the check in `_tags_for`, and `merge_tags`.
  - `backend/api/tags.py`: the merge route.
  - The `merge_close_tags` command.
  - A data migration that adds the guide rule.
  - `filaments/default_guide.py`.
  - `mcp_server`: the tool, its instructions and formatting.
  - The web editor shows the refusal as a field error; nothing new is needed there beyond the message.
- **Data:** the cleanup merges existing pairs, which changes tag links. Run it after a backup, as a dry run first.
- **Docs:** the PRD and backend planning doc (tag rules, routes, tools), the roadmap (step 18 plus checks by hand), CLAUDE.md's domain rules.
- **Deploy:** no edge change; the merge route is under `/api/`, which stays private.
- **Phase 1 tag normalization is unchanged**: this only adds a check after it.
