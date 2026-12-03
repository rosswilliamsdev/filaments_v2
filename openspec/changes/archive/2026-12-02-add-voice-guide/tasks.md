# Tasks

## 1. Shared schemas

- [x] 1.1 `schemas/filaments.py`: add a `Dictation` type (non-blank, max 20,000 characters, not trimmed) and an optional `dictation` on `FilamentCreate` and `FilamentUpdate`. In `FilamentUpdate`: reject `dictation` without `body` with "Send the new body with the dictation"; `changes()` leaves `dictation` out; null is rejected. Verify: new cases in `schemas/tests` (kept as sent, blank, too long, alone, null).
- [x] 1.2 Add `DictationListParams`, `DictationItem` and `DictationList` to `schemas/filaments.py`. Add a new `schemas/guide.py` with `GuideOut` and `GuideUpdate` (text non-blank, 4,000 characters max, with the spec's messages; version required). Export them from `schemas/__init__.py`. Verify: `schemas/tests` for limit bounds and the guide messages, plus the existing test that the package has no Django imports.

## 2. Storage and services

- [x] 2.1 Add a `Dictation` model (filament FK CASCADE, related name `dictations`, text, `created_at`, ordered oldest first, index on `created_at`) and a `WritingGuide` model (fixed `id=1` with a check constraint, `text`, `updated_at`), with their migration. Verify: `manage.py makemigrations --check` is clean after it; a storage test shows dictations are deleted with a hard-deleted filament.
- [x] 2.2 Add a data migration that seeds the default guide (the spec's rules: Cleanup, Voice, Shape, Changing a note, Tags and dates, Deleting, Voice examples), at most 4,000 characters; reversing it deletes the row. Verify: a test reads the seeded text and checks the key rules and the length.
- [x] 2.3 `services.create_filament` and `services.update_filament` take `dictation=` and insert it in the same transaction. Web edits (`save_web_edit`) never pass it. Verify: `test_voice_storage.py`, covering create with dictation, an addition that keeps the earlier dictation, a rollback when the tag write fails (no orphan dictation), and a web edit that adds none.
- [x] 2.4 Add `services.get_guide()` and `services.save_guide(text, expected_version)`: lock the row; a stale version raises `GuideConflict`; identical text is a no-op that keeps the version. Verify: `test_voice_storage.py` cases for save, stale, no-op.
- [x] 2.5 Add `queries.recent_dictations(params)`: newest first, skipping soft-deleted filaments, with each item's filament title and body. Confirm keyword search never matches dictation text. Verify: `test_queries`/search tests: a word only in a dictation isn't found; a soft-deleted filament's dictation isn't listed.

## 3. API

- [x] 3.1 `POST`/`PATCH /api/filaments` pass `dictation` through to the services. The response is unchanged (no dictation). Verify: `backend/tests/test_api_voice.py` for a create with dictation (stored exactly, not in the response), an addition, dictation alone → 422 with the message, blank → 422 on `dictation`.
- [x] 3.2 New router `backend/api/guide.py`: `GET /api/guide`, and `PUT /api/guide` (200 with the new version, 409 `{"detail": ...}` when stale, 422 when too long or empty). Behind the service token. Verify: a new `backend/tests/test_api_voice.py`, including 401 without the token.
- [x] 3.3 New router `backend/api/dictations.py`: `GET /api/dictations` with `limit`/`offset`, behind the token. Verify: a new `backend/tests/test_api_voice.py` for order, paging, soft-deleted skipped, limit 21 → 422, and 401.

## 4. MCP server

- [x] 4.1 `create_filament` and `update_filament` gain a `dictation` parameter (described from the shared schema, plus "exactly as received, before any cleanup; leave out for notes the user didn't dictate"). Replies don't repeat it. A dictation without a body fails before any request. Verify: `mcp_server/tests` against the fake transport.
- [x] 4.2 Add the `get_writing_guide`, `update_writing_guide` and `list_dictations` tools with the hints from design.md. Add formatting for the guide reply (`[version …]`), the dictation blocks with "Showing A–B of Y.", "No dictations saved yet.", and the 409 message. Verify: `mcp_server/tests` for the tool list (exactly nine, with hints), each reply, and the 409 message.
- [x] 4.3 Update `INSTRUCTIONS`: read the guide before the first write, pass dictation unchanged, confirm guide changes with a read-back, and keep the first-person / never-mention-Claude backstop. Verify: a test that the instructions name `get_writing_guide`, `dictation` and the read-back rule; the MCP end-to-end test against `live_server` still passes when run on its own.

## 5. Web UI

- [x] 5.1 In the detail pane (read view and editor), add a "What I said" `<details>` that is closed, read-only, oldest first, with dates in the home timezone and plain text with `pre-wrap`; it's absent when there are no dictations. Prefetch the dictations. Verify: `backend/tests/test_web_voice.py` covers present/absent, escaped HTML (`<b>` shown as text, not rendered), order, and that the editor shows it with no field for it.
- [x] 5.2 Add the `/guide` page (`GuideView`, session required): rendered guide with an Edit button; Edit swaps in a textarea with Save and Cancel; POST saves with the version; 409 and 422 keep the text, show the message, and set `aria-invalid`; a `beforeunload` guard while there are unsaved changes. Add the URL, and a "Writing guide" header link (44px below 768px). Verify: a new `backend/tests/test_web_voice.py` for signed-out redirect, render, save, stale → message with the text kept, too long → message, and the header link on `/`. The contrast test still passes.
- [x] 5.3 `edge/Caddyfile`: allow `/guide` (exact path). Verify: the edge config test (if present), plus the curl checks in 7.2.

## 6. Docs

- [x] 6.1 Update the docs. Verify: proofread.
  - `docs/PRD.md`: capture flow (dictation kept, writing guide), and the MCP tool list.
  - `docs/backend-planning-doc.md`: data model (`Dictation`, `WritingGuide`), API routes, MCP tools.
  - `docs/frontend-planning-doc.md`: "What I said" and `/guide`.
  - `docs/roadmap.md`: add step 17, and the checks by hand at the end.
  - `CLAUDE.md`: project status, domain rules, the public web paths.
  - `docs/remote-access.md`: the `/guide` path.

## 8. Code review fixes

- [x] 8.1 After a refused guide save (409, 422, signed out), leaving still asks (`data-unsaved`, `js/guide.js`); test
- [x] 8.2 A signed-out guide Save gives the form back with the text and a message (401), not a redirect that loses it; test
- [x] 8.3 Conflict message says "press Cancel" (reload would re-POST the stale version); spec updated
- [x] 8.4 Dictation over 20,000 characters: plain message telling Claude to save without it; test
- [x] 8.5 `update_filament`'s `dictation` description read from the shared schema; test
- [x] 8.6 Seed migration keeps its own frozen copy of the default text; test

## 7. Verify

- [x] 7.1 `uv run ruff check . && uv run ruff format --check .` are clean, the full pytest suite passes (with the usual `--reuse-db` and the hanging MCP end-to-end tests deselected), and `openspec validate add-voice-guide` passes.
- [x] 7.2 Deploy, after the user approves: `docker compose --profile public up -d --build`, then `restart edge`. Curl through the edge: `/guide` → 302 to login; `/api/guide` and `/api/dictations` → 404; `/admin/` and `/o/introspect/` → 404.

## Workflow follow-up

- Run one round of `/code-review` after apply, fix the real findings with tests, then archive (rename the mcp-tools requirement to "Tools map one-to-one onto API routes" and fix its Purpose line), and commit and push to main.
- Checks by hand (these go to the end of the roadmap):
  - reconnect the Claude connector;
  - dictate a note on the phone, and check that "What I said" shows the exact words and that the note keeps the hedges;
  - "remember: …" in chat → Claude reads it back → yes → the rule shows at `/guide`;
  - edit the guide in the web UI while Claude holds an older version → its update is refused;
  - ask for a voice check;
  - delete the four filament rules from claude.ai memory.
