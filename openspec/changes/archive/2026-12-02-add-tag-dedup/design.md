# Design

## Context

See proposal.md, Why. The code today:
- Tags are normalized in `schemas/tags.py` (pure Python, no Django).
- Every filament write gets its `Tag` rows from `services._tags_for(names)`, which does a get-or-create per name: API create, API update and the web editor's `save_web_edit` all go through it inside their transaction.
- 422s from the API are Ninja's `{"detail": [{loc, msg}]}`, which the MCP client turns into "tags: …".
- The web editor shows a field error from a 422.
- Step 17 (`add-voice-guide`, deployed, not yet archived) added the writing guide and nine MCP tools.

## Goals / Non-Goals

**Goals:**
- A near-duplicate tag is never created, by Claude or the web UI.
- Claude recovers from a refusal without involving the user.
- Existing duplicates can be merged, once in bulk and later on request.

**Non-Goals:**
- **Detecting synonyms** (`inner-work`/`self-reflection`). That's Claude's judgment under the guide rule, and `merge_tags` fixes what slips through.
- **Language-aware stemming** (Postgres `english` dictionary, Snowball). It's too eager for tags: `organization`/`organ`.
- **An override for intentionally close tags.** The user chose "existing tag wins".
- **A merge control in the web UI.** Not asked for; Claude's tool and the command cover it.

## Decisions

### A pure, conservative matcher in `schemas/tags.py`
`tag_key(tag)` builds the comparison key:
1. remove hyphens;
2. take every singular the end could be the plural of (`_forms`): the word itself, minus a final `s`, minus `es` after x/ch/sh/ss/z/o, and `ies` → `y`.

`is_close(a, b)` is true if `a != b` and either:
- the hyphen-free forms share a singular; or
- both are at least 7 characters and one missing, extra or swapped adjacent letter turns one into the other. It's a small hand-written function: two short strings, no dependency.

Changed from the first draft after code review, which showed the first draft refusing real words:
- **A changed letter no longer counts.** It made `peace`/`place`, `night`/`light` and `house`/`horse` "close", and Claude would have silently retagged.
- **The slip rule's minimum went from 5 to 7 characters**, so `plane`/`planet` stay apart.
- **Plurals now try every candidate singular**, so `sizes`, `menus` and `taxis` are caught. The first draft's single key turned `sizes` into `siz`, and skipped words ending in us/is.

**Why in `schemas`:** it's pure, it sits beside normalization, and it's testable without a database.
**Rejected: fuzzy ratios (difflib) and a containment rule.** Both flag legitimate specific tags, which the user ruled out when choosing "narrow".

Known false positives are accepted, since the existing tag wins anyway:
- `news`/`new`: the plural rule;
- `heath`/`health`: the typo rule.

Both are rare in a personal tag set.

### The check lives in `_tags_for`, the one place every write gets its tags
`_tags_for(names, *, keep=())`:
1. Split the names into those that exist exactly, those in `keep` (the filament's current tags), and new ones.
2. Load all tag names with their live-filament counts once (a few dozen rows).
3. For each new name, earlier new names in the same request count as existing. A close match raises `CloseTag(new, existing)`.

The existing tag named is the one with the most live filaments, then the alphabetically first. Only tags on at least one live filament count: what `list_tags` shows. A tag left only on deleted notes is invisible to Claude and the user, so it mustn't block a name (code review).

How each write path uses it:
- **`create_filament`:** passes no `keep`.
- **`update_filament`:** passes the filament's current tag names.
- **API (`backend/api/filaments.py`):** catches `CloseTag` and raises the same 422 shape Ninja uses (`{"detail": [{"loc": ["body", "data", "tags"], "msg": …, "type": "close_tag"}]}`), so the MCP client's existing formatter says "tags: dreams is close to your existing tag dream; use dream". Raising inside the transaction rolls back the filament row on create.
- **Web editor (`FilamentEditView.post`):** catches `CloseTag` into the existing 422 field-error path ("invalid" state with the message).

**Rejected: checking in the Pydantic schema.** It has no database access.
**Rejected: a DB constraint.** Similarity can't be expressed as one.
**Race:** two parallel creates of `dream` and `dreams` could both pass. That's a single user, so it's accepted.

### Instructions, not a tool, for the silent retry
`INSTRUCTIONS` gains: "If a save is refused because a tag is close to an existing one, use the existing tag and save again. Don't ask the user." The error text itself ends "use <existing>", so it works even without the instruction.

### The guide rule: a data migration that appends once
Migration `0004_guide_tag_rule` adds a line to the stored guide, under `## Tags and dates` after the list_tags line:

> Before making a new tag, check list_tags for plurals, synonyms and overlapping tags (dream / dreams, inner-work / self-reflection). Use the existing tag.

- It skips if the line is already there.
- If the heading is missing (the user rewrote the guide), it appends a `## Tags` section instead.
- It stays within 4,000 characters, or skips and logs if that would overflow.
- It keeps its own frozen copy of the line. The reverse migration removes the line.
- `default_guide.py` gets the same line.

### Merging: a route, a tool, a command, one service
`services.merge_tags(from_name, into_name) -> int`, run atomically:
1. Validate that both tags exist and differ (`TagMergeError` with a speakable message).
2. Find the filaments (all, `all_objects`) linked to `from`.
3. Add `into` to each through the join table, skipping ones that have it already.
4. Delete `from`; its links cascade.
5. Return the number of **live** filaments changed.

`updated_at` isn't touched, because a merge isn't an edit of the note. The tag count can only stay the same or drop, so the 8-tag limit holds.

Shapes in `schemas/tags.py`:
- `TagMerge{from_tag: str, into_tag: str}`, both normalized with `normalize_tag`;
- `TagMergeOut{from_tag, into_tag, changed}`.

Route `POST /api/tags/merge`:
- 200 with `TagMergeOut`;
- 404 `{"detail": "There's no tag <name>"}`;
- 422 for the same tag ("Those are the same tag").

The MCP client treats a 404 with an unknown detail as "wrong API address" (a missing route). So it gets one more known detail: a 404 whose detail starts with "There's no tag" is passed through to Claude as the message.

The tool is `merge_tags(from_tag, into_tag)` (destructive), with its description and the reply as in the spec.

`merge_close_tags`:
1. Group tags by closeness to a group's head only (code review: grouping by any member would merge along chains, e.g. `journalss` → `journals` → `journal`).
2. The target is the most live filaments, then the oldest (lowest id).
3. Print `from → into (n notes)` per pair.
4. `--apply` calls `services.merge_tags` per pair, inside one transaction.

## Risks / Trade-offs

- **[Risk] A refused save loses the dictation if Claude gives up.** → The 422 happens before anything is stored, and the instruction says retry with the existing tag. Claude still holds the text, so nothing is lost on the server.
- **[Risk] A false positive blocks a genuinely different tag** (`news`/`new`). → Accepted: existing wins. A more specific name works.
- **[Risk] The cleanup merges something the user didn't want.** → Dry run by default. The user sees the list before `--apply`, and it runs after the nightly backup.
- **[Trade-off] Loading all tags per write.** → At most a few hundred rows for one user. That's negligible.

## Migration Plan

1. Deploy: `docker compose --profile public up -d --build`. There's no edge change. Migration 0004 adds the guide rule.
2. Reconnect the connector, so Claude sees ten tools.
3. `docker compose exec web python manage.py merge_close_tags`, which is a dry run. Show the user the list.
4. With the user's OK: `… merge_close_tags --apply`.

**Rollback:** redeploy the previous images, and `migrate filaments 0003` removes the guide line. Merges aren't undone; the nightly backup has the old links.
