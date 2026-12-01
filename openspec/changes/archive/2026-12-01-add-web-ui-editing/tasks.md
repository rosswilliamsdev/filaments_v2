## 1. Service and session

- [x] 1.1 `filaments/services.update_filament`: optional `expected_updated_at` (row lock, `FilamentConflict` on mismatch); skip the write when no sent field differs; tests
- [x] 1.2 `HtmxLoginRequiredMixin`: signed-out HTMX non-GET → 401, no redirect; test

## 2. Views and URLs

- [x] 2.1 `ui/editing.py` (or in views): parse one field from a POST (`title`, `body`, `tags` split on commas/newlines), validate with `FilamentUpdate`, readable messages per field
- [x] 2.2 `FilamentEditView` at `/filaments/<id>/edit`: GET → editor pane (HTMX) or redirect; POST → one-field save with version, 200/409/422/404 out-of-band responses
- [x] 2.3 `FilamentDeleteView` at `/filaments/<id>/delete`: POST → soft delete, placeholder + OOB card delete, count or results, notice, `HX-Replace-Url`; plain POST → 303; missing → 404 pane
- [x] 2.4 `FeedView._detail_response`: `HX-Replace-Url` when the URL equals `HX-Current-URL`

## 3. Templates, styles, script

- [x] 3.1 Read view toolbar: Edit and Delete (popover confirm); editor partial (title, tags, body, version, status, error slots, Done)
- [x] 3.2 `#feed-count` and `#feed-notice` in the feed; OOB partials for status, field errors, version, normalized tags
- [x] 3.3 `base.html`: `responseHandling` swaps 409 and 422; load `js/editor.js`
- [x] 3.4 `ui/static/js/editor.js`: saving status, retries (2/4/8/16 s, 5 attempts), Retry button, leave guard (`htmx:confirm`, `beforeunload`), keepalive flush on `popstate`
- [x] 3.5 Editor and toolbar styles in `ui/tailwind/source.css` / design-system tokens

## 4. Edge and docs

- [x] 4.1 `edge/Caddyfile`: add `/static/js/*`; update the comment
- [x] 4.2 Docs: CLAUDE.md status and public paths, `docs/roadmap.md` step 15, `docs/frontend-planning-doc.md` (settle the deferred decisions), `docs/design-system.md` (editor), `docs/remote-access.md`

## 5. Tests

- [x] 5.1 `backend/tests/test_web_edit.py`: editor GET, each field saves, unchanged value, validation messages, conflict, deleted elsewhere, signed out, CSRF, card OOB, delete paths, replace-url, static script served
- [x] 5.2 Full suite and Ruff pass

## 6. Checks by hand (listed at the end of docs/roadmap.md)

- [ ] 6.1 Browser: edit each field, Saving/Saved, validation messages, stop the server mid-edit (retrying → Not saved → Retry), leave guard on card click/close/reload, conflict with a Claude edit, delete + cancel, phone
- [ ] 6.2 Deploy, restart edge, curl `/static/js/editor.js` → 200 and the blocked paths → 404

## 7. Code review fixes

- [x] 7.1 A no-op save never hands out the current version (`services.save_web_edit` returns `written`); test reproduces Claude's body being overwritten
- [x] 7.2 CSRF token from the cookie on every request; 403 retried like 401 (sign in again in another tab)
- [x] 7.3 Delete moves the infinite-scroll sentinel back by one when the card was loaded; tests
- [x] 7.4 Back/Forward flush skips in-flight fields and chains versions
- [x] 7.5 Textarea keeps a body's leading newline
- [x] 7.6 `update_filament` writes only its columns, so an API update can't put back a concurrent web edit; test
- Not changed: an edited card stays in a filtered feed it no longer matches until the next search (design, Risks)

> Archived 2026-12-01 with 6.1 and 6.2 open: the browser and phone checks and the deploy are the user's, listed under "Waiting on you" at the end of docs/roadmap.md.
