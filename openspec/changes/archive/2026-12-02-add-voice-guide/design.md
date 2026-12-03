# Design

## Context

See proposal.md, Why. The current code this builds on:

- **Captures:** Claude saves through `create_filament` and changes notes through `update_filament`. The MCP server is a thin HTTP client to the Ninja API (`backend/api/filaments.py`). All writes go through `filaments/services.py`.
- **Search:** `Filament.search_vector` is a generated column over title and body. Tag names are added at query time in `filaments/queries.py`.
- **Web edits:** they go through `services.save_web_edit` with an `updated_at` version, and a stale version raises `FilamentConflict` (409). The guide reuses this pattern.
- **Server instructions:** `INSTRUCTIONS` in `mcp_server/src/filaments_mcp/server.py` is sent when a client connects. It's fixed at startup.
- **Edge:** the Caddyfile allowlist is the only way in from outside.

## Goals / Non-Goals

**Goals:**
- Keep the user's exact words with zero extra work from them.
- Give Claude one short, user-owned rule set that lives in Filaments and works on every client, including voice mode later.
- Let the guide improve over time only with the user's consent, from chat or the web UI.

**Non-Goals:**
- Any server-side text processing: no diffing, scoring, rule extraction or summarising. Claude does all comparison during a voice check.
- Guide history or undo. Backups cover disasters.
- Editing or deleting individual dictations.
- Showing dictations in feed cards or search results.
- Telling Claude which voice examples to pick. That's Claude's judgment during a check, approved by the user.

## Decisions

### Dictations are their own table, not a column
`Dictation(id UUID, filament FK → Filament on_delete=CASCADE, text TextField, created_at auto_now_add)`, ordered by `created_at`, with an index on `(created_at)` for the list route.

- **Why a table:** a note can gain several dictations (capture, then additions), and each needs its own time.
- **Rejected: one `dictation` text column**, either overwritten or appended to with separators. Separators would mix Claude's markup into the user's words.
- **Search:** the table isn't in `search_vector` or in `queries.py`, so search behaviour can't change by accident. A test pins this.
- **Deletion:** CASCADE covers the purge, which hard-deletes filaments. Soft delete only hides them: the list route joins through the active manager (`filament__deleted_at__isnull=True`).

### `dictation` rides on the existing create and update calls
`FilamentCreate` and `FilamentUpdate` gain an optional `dictation`. It's defined once in `schemas/filaments.py` as a `Dictation` annotated type: non-blank, `max_length` 20,000, no strip.

- **On update:** a model validator rejects `dictation` without `body`, with "Send the new body with the dictation". An addition or a weave always changes the body.
- **`changes()`** leaves out `dictation`. `services.create_filament` and `services.update_filament` take it as a separate keyword and insert the row in the same `transaction.atomic()` block.
- **Rejected: a separate `add_dictation` tool and route.** Claude would need two calls per capture. That's slower for voice, and the two can drift if the second call fails.
- **`FilamentOut` is unchanged**, which keeps search replies and the existing tool output exactly as they are.

### The guide is a single row with an `updated_at` version
`WritingGuide(id=1 fixed, text TextField, updated_at auto_now)`, with a check constraint `id = 1`. A data migration inserts the default text (below). A `services.get_guide()` and a `services.save_guide(text, expected_version)` follow `save_web_edit`'s pattern:
- `select_for_update`;
- a stale version raises `GuideConflict`;
- saving text identical to what's stored is a no-op that doesn't change the version.

The API and the web page both call these services.

- **Version format:** the ISO timestamp, as web edits use.
- **Rejected: storing the guide as a special filament.** It would show up in the feed and in search, take tags, and could be deleted from the feed.
- **Rejected: a file in the repo.** Changing it would need a deploy, and Claude couldn't change it from chat.

### Shapes, routes and tools

| Shape (in `schemas/`) | Route | MCP tool | Hints |
|---|---|---|---|
| `GuideOut{text, version}` (`schemas/guide.py`) | `GET /api/guide` | `get_writing_guide()` | read-only |
| `GuideUpdate{text, version}` → `GuideOut` | `PUT /api/guide` (409 on stale) | `update_writing_guide(text, version)` | destructive, idempotent |
| `DictationListParams{limit 1–20 =5, offset}`, `DictationItem{filament_id, title, body, text, received_at}`, `DictationList{items, total, limit, offset}` (`schemas/filaments.py`) | `GET /api/dictations` | `list_dictations(limit, offset)` | read-only |

All routes sit behind the existing service bearer token.

The MCP tools use plain-typed parameters with descriptions read from the shared models, as the existing tools do. Errors go through `formatting`:
- validation errors (and API 422s) use the existing `validation_message`;
- a 409 from `PUT /api/guide` becomes "The guide changed since you read it. Read it again, then make the change.";
- 401 and 5xx get the existing generic messages.

Replies:
- **`get_writing_guide`:** the text, then `[version …]`, following the id-in-brackets convention.
- **`list_dictations`:** one block per item:

  ```
  1. "<title>" — <local date, time>
     What you said: <text>
     The note: <body>
     [id …]
  ```

  It ends with "Showing A–B of Y." when there are more, matching `search_filaments`. It doesn't need to be speakable, because it's input for Claude to compare. Claude speaks the suggestions, not the list.

The existing requirement keeps its name "Six tools map one-to-one onto API routes" so the delta applies cleanly. The archive step renames it to "Tools map one-to-one onto API routes" and fixes the capability's Purpose line ("six tools").

### Server instructions: guide first, with a two-rule backstop
`INSTRUCTIONS` gains, in plain speakable sentences:
- Before your first write in a conversation, call `get_writing_guide` and follow it.
- When the note comes from what the user said, pass their words unchanged as `dictation`, even if they have mistakes or filler. Clean up only the body.
- To change the guide, read the change back in one sentence and save only after they say yes.
- Always first person; never mention Claude. These hold even if the guide can't be read.

- **Rejected: building the instructions from the stored guide at connect time.** Clients cache instructions per connection, so they could go stale after a chat edit, and building them would make every connection depend on the API being up.
- **One read per conversation is the latency trade-off** settled in explore. The 4,000-character cap keeps that read short.

### Default guide text
These are the exact rules from the 2026-12-02 explore session, as short sections (Cleanup, Voice, Shape, Changing a note, Tags and dates, Deleting, Voice examples). The voice-examples section holds one line saying it's filled during voice checks.

The current default lives in `filaments/default_guide.py`. Migration 0003 seeds the row from its own frozen copy of the same text (code review), and `services.get_guide`/`save_guide` recreate the row from it if it's ever missing. That fallback was found during apply: the live-server tests flush every table, which would wipe a migration-seeded row for the tests that run after them. A test checks the key rules and the length.

### Web UI
- **"What I said"** is a native `<details>` (closed by default) in `detail_content.html`, below the body in both the read view and the editor. The text is escaped with `white-space: pre-wrap` and is never put through the Markdown renderer. Dates use the existing local date format. It's loaded with `prefetch_related("dictations")` in `_detail`.
- **`/guide`** is a `GuideView(HtmxLoginRequiredMixin)`, built as a plain form with no HTMX (decided during apply: one page and one field don't need partial swaps):
  - GET renders the guide through `ui/markdown.py`, with an Edit link to `/guide?edit`;
  - `?edit` shows a `<textarea>` (`maxlength` 4,000) with Save and Cancel, plus the version in a hidden field;
  - POST stores CRLF as LF and saves with that version, then answers 303 to `/guide`. A 409 (stale) or 422 (invalid) re-renders the form with the user's text, the message and `aria-invalid`.

  The page uses the same shell header, with no feed pane: one centred column, max width like the detail pane. Its skip link goes to the guide. It has no auto-save, because the guide is edited rarely and on purpose, and an explicit Save is clearer. `ui/static/js/guide.js`, loaded only while editing, asks before leaving with unsaved changes.

Code-review fixes:
- **A refused save keeps the guard armed.** After a 409 or 422 the form comes back with the user's text as the field's default value, which looked "saved" to the script. The form now carries `data-unsaved`, so leaving still asks.
- **A signed-out Save gives the form back.** It returns the form with the text and a "signed out" message (401) instead of the mixin's redirect to login, which threw the text away. CSRF is cookie-based, so the POST still reaches the view after the session ends.
- **The conflict message says "press Cancel"**, not "reload": reloading would re-POST the same stale version.
- **The seed migration keeps its own frozen copy of the text.** It no longer imports `filaments.default_guide`, so editing the default later doesn't change what an old migration seeds.
- **A dictation over 20,000 characters gets a plain message** that tells Claude to save the note without it. `update_filament`'s `dictation` description is read from the shared schema.
- **Header:** a "Writing guide" link next to Sign out (44px target below 768px). On `/guide`, the title links back to `/`.
- **Edge:** add `/guide` (exact path) to the Django matcher in `edge/Caddyfile`. Restart the edge after the deploy and curl-check it.

### Moving the rules out of claude.ai memory
This is not code. The seeded guide already holds the four memory rules. After deploying, the user asks Claude in the app to forget those four memories (listed under checks by hand). The OurFamilyWizard "no sign-offs" memory stays where it is, because it serves other drafts too. The guide has its own copy for filaments.

## Risks / Trade-offs

- **[Risk] Claude "cleans" the dictation too, or paraphrases it.** → The instructions and the parameter description both say "exactly as received". A voice check shows a dictation that looks too tidy. Nothing on the server can verify it, since there's no AI there.
- **[Risk] Claude skips reading the guide.** → The two backstop rules are in the instructions. Voice checks catch drift. The `create_filament` description says to follow the writing guide.
- **[Risk] Twice the text per capture** (body plus dictation) makes a capture slower to send, which matters for voice mode. → Accepted. A dictation is usually under 2 KB.
- **[Risk] The guide grows until it's slow to read.** → The 4,000-character cap. When a change would pass it, Claude has to propose trimming.
- **[Trade-off] Weaving changes words the user said earlier**, but only when asked. Every original still exists in "What I said".
- **[Trade-off] Dictations hold raw, private speech**, more raw than the notes. → It's the same database, backups (encrypted) and access as the notes. Nothing new is exposed through the edge.

## Migration Plan

1. Migrations: create the `Dictation` and `WritingGuide` tables, then seed the guide (data migration; reversing it deletes the row).
2. Rebuild the `web` and `mcp` images (`docker compose --profile public up -d --build`), then `docker compose --profile public restart edge`. Curl-check: `/guide` gives 302 to login; `/api/guide` and `/api/dictations` give 404.
3. In Claude, reconnect the connector (or start a new chat) so it picks up the nine tools and the new instructions.
4. The user deletes the four filament rules from claude.ai memory.

**Rollback:** redeploy the previous images and reverse the migrations (`migrate filaments <previous>`). Dictations and guide edits made in the meantime are lost; the notes are untouched.
