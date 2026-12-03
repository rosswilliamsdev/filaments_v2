# Tasks

## 1. Matcher and shapes

- [x] 1.1 `schemas/tags.py`: add `tag_key` and `is_close` (hyphens, singular/plural of the end, Damerau–Levenshtein 1 for 5+ characters; never containment). Verify: `schemas/tests` cases from the spec (dream/dreams, to-do/todo, story/stories, box/boxes, frendship/friendship, art/arc not close, gratitude-journal/gratitude not close, goddess, us/is endings), plus a check that no two of today's 46 tags except dream/dreams are close.
- [x] 1.2 `schemas/tags.py`: add `TagMerge` (both names normalized) and `TagMergeOut`, exported from `schemas`. Verify: schema tests, including that "Dreams " normalizes to `dreams`.

## 2. Services

- [x] 2.1 `services._tags_for(names, keep=())` raises `CloseTag(new, existing)` for a new tag close to an existing tag, or to an earlier new tag in the same request. The existing tag picked is the one with the most live filaments, then the alphabetically first. `create_filament` passes no keep; `update_filament` keeps the current tags. Verify: `test_tag_dedup.py`, covering a refused create (no filament stored, no dictation), an exact reuse, a kept existing tag, two new close tags, and a web edit (`save_web_edit`) refused.
- [x] 2.2 Add `services.merge_tags(from_name, into_name) -> int` (atomic; moves links; dedupes; deletes the old tag; `updated_at` untouched; counts live filaments) and `TagMergeError`. Verify: tests for merge, a note with both tags, an unknown tag, the same tag, a soft-deleted note moved but not counted.
- [x] 2.3 Migration `0004_guide_tag_rule`: append the tag rule to the stored guide once (under "## Tags and dates", or a new "## Tags" section; skip if present or if it would pass 4,000 characters); reversible. Add the same line to `default_guide.py`. Verify: migration tests (applied to the default guide, idempotent, heading missing, reverse).

## 3. API

- [x] 3.1 Map `CloseTag` to 422 on `tags` with the spec's message in `POST`/`PATCH /api/filaments`. Verify: `test_tag_dedup.py` API cases (create refused with the exact detail shape; update keeps the existing tag).
- [x] 3.2 Add `POST /api/tags/merge` (200 `TagMergeOut`; 404 "There's no tag <name>"; 422 "Those are the same tag"), behind the token. Verify: API tests including 401.

## 4. Web editor

- [x] 4.1 `FilamentEditView.post`: a `CloseTag` becomes the tags field error (422, nothing saved). Verify: a web test that typing `dreams` while `dream` exists shows the message.

## 5. MCP server

- [x] 5.1 Add the `merge_tags(from_tag, into_tag)` tool (destructive; reply `Merged "<from>" into "<into>": <n> note(s) changed.`). The API client passes the merge route's "There's no tag …" 404 detail through as the message. Verify: `mcp_server/tests` for the tool list (ten), the reply (1 note, 2 notes), the unknown-tag message, and same-tag.
- [x] 5.2 `INSTRUCTIONS`: on a close-tag refusal, use the existing tag and save again without asking; merges only after a read-back and a yes. Verify: an instructions test; a test that the 422 reaches Claude as "tags: dreams is close to your existing tag dream; use dream".

## 6. Cleanup command

- [x] 6.1 Add `manage.py merge_close_tags [--apply]`: groups close tags, picks the target (most live notes, then oldest), prints `from → into (n notes)`, changes nothing without `--apply`. Verify: command tests (dry run unchanged, apply merges, a group of three collapses to one target).

## 7. Docs

- [x] 7.1 Update the docs. Verify: proofread.
  - `docs/PRD.md`: tag rules; the tool list with `merge_tags`.
  - `docs/backend-planning-doc.md`: tag normalization notes (close-tag check); the merge route and tool.
  - `docs/roadmap.md`: step 18, plus the checks by hand.
  - `CLAUDE.md`: domain rules (tags); the commands (`merge_close_tags`).

## 9. Code review fixes

- [x] 9.1 Slip rule: no changed letters (peace/place, night/light, house/horse), 7+ characters; tests
- [x] 9.2 Plurals: every candidate singular (sizes, menus, taxis, heroes), "-es" only after x/ch/sh/ss/z/o (notes ≠ not); tests
- [x] 9.3 Only tags on live notes can block a new tag; test
- [x] 9.4 `merge_close_tags` merges into the group head only, never along a chain; test
- [x] 9.5 `merge_tags` locks both tags and ignores a link added meanwhile
- [x] 9.6 404 for a missing tag chosen by exception type (`TagNotFound`), not message text
- [x] 9.7 Two close new tags in one request: "ideas and idea are the same tag; use ideas"; test
- Kept as designed: a merge doesn't move `updated_at`; an open editor that re-sends the old tag is told "use <new tag>"

## 8. Verify

- [x] 8.1 Ruff clean, full pytest suite green (`POSTGRES_HOST=127.0.0.1`), `openspec validate add-tag-dedup` passes.
- [x] 8.2 Deployed 2026-12-02 (the `--apply` waits for the user's OK on the dry-run list). Deploy, after the user approves: `docker compose --profile public up -d --build`. Curl: `/api/tags/merge` → 404 through the edge. Run `merge_close_tags` as a dry run, show the user the list, and `--apply` only after their OK.

## Workflow follow-up

- Archive `add-voice-guide` first (it renames the tool-list requirement this change modifies), then this change.
- One round of `/code-review` after apply; then commit and push to main.
- Checks by hand:
  - reconnect the connector;
  - dictate a note that would naturally get a plural of an existing tag (e.g. about "dreams"), and check it's saved with `dream` and nothing is asked;
  - "merge X into Y" by voice → Claude reads it back → yes → done.
