## 1. Tokens and base styles

- [x] 1.1 `error-strong` and `success-strong` tokens; use them for red/green text on light backgrounds (status, notice, field errors, feed error, login error); placeholders `neutral-600`
- [x] 1.2 Below 768px: 44px `.btn`, `.input`, `.edit-field`; `.tag-hit` 44px hit area; 16px inputs
- [x] 1.3 `touch-action: manipulation`, tap highlight, `overscroll-behavior: none` for fine pointers, `theme-color` meta

## 2. Layout and markup

- [x] 2.1 Phone overlay below the header (`top-14`, `overscroll-contain`), `data-pane-open`, `#detail-title` with `tabindex="-1"`
- [x] 2.2 Skip link to `#feed-results` (`tabindex="-1"`)
- [x] 2.3 Detail tags: one link each; `hx-target` `#feed-results` from `md`, `#detail-pane` below (two links, one shown per width)
- [x] 2.4 Titles: shell `<title>` and `<title>` in detail-pane responses
- [x] 2.5 Placeholders end with "…"

## 3. Server

- [x] 3.1 `FeedView._detail_response`: closing to a different feed query returns the feed results out of band

## 4. Script

- [x] 4.1 `ui/static/js/pane.js`: `inert` on the feed below 768px while open; focus moves after pane swaps; delete dialog focuses Cancel; loaded from `base.html`

## 5. Docs and tests

- [x] 5.1 `docs/design-system.md` (breakpoint, tokens, tap targets, focus), `docs/frontend-planning-doc.md` (breakpoint settled), `docs/roadmap.md`, CLAUDE.md
- [x] 5.2 Tests: markup hooks, phone tags, close-and-filter, titles, contrast of token pairs, tap-target CSS in the source
- [x] 5.3 Full suite and Ruff pass

## 7. Code review fixes

- [x] 7.1 Focus moves once per request (afterSettle fires per settled element); closing now lands on the card, not the search box
- [x] 7.2 Tag hit areas grow 4px sideways and 11px vertically: no overlap with neighbours or the excerpt; test
- [x] 7.3 Not-found pane gets focus (`#detail-missing`); test
- [x] 7.4 Delete ghost button hover text `error-strong`; contrast pair tested
- [x] 7.5 Script breakpoint is the exact complement of `md`
- [x] 7.6 Skip link hidden while a filament is open (the feed is inert)

## 6. Checks by hand (listed at the end of docs/roadmap.md)

- [ ] 6.1 Phone (or 375px devtools): open/back keeps the feed's scroll, the feed can't be scrolled or tabbed to while open, phone tag closes and filters, every control easy to tap, no zoom on focusing a field
- [ ] 6.2 Keyboard: skip link, Enter on a card → focus on the title, Close → back on the card, Edit/Done focus, delete dialog focus; a screen-reader pass (VoiceOver or NVDA) of open, edit, save and delete

> Archived 2026-12-01 with 6.1 and 6.2 open: the phone, keyboard and screen-reader checks are the user's, listed under "Waiting on you" at the end of docs/roadmap.md.
