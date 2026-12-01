## Why

Steps 12–15 built the web UI desktop-first, with a minimal phone overlay (step 14) and an accessibility baseline that was planned but never checked. The PRD needs the web UI on the phone, and the frontend plan sets WCAG AA, visible focus and 44px tap targets. Phase: **Phase 2 (web UI)**, roadmap step 16, the last scheduled step.

## What Changes

- **Breakpoint settled:** one column below 768px (Tailwind `md`), split pane from 768px up (asked 2026-11-30).
- **Single-column flow:** below 768px an open filament replaces the feed under the header (Sign out stays reachable). The feed stays in the page underneath with its scroll position, but is `inert`, so keyboard and screen-reader focus can't wander into it and nothing behind it scrolls (`overscroll-behavior: contain`).
- **Focus management:** opening a filament moves focus to its title (`<h1 tabindex="-1">`); Edit moves it to the title field; Done to the title again; closing, Back to feed or deleting returns it to that filament's card (or the search box if the card is gone). The delete dialog moves focus to Cancel when it opens.
- **Tags in an open filament on a phone:** instead of plain labels, they close the filament and filter the feed (one request: the pane closes and the feed results come back with it).
- **Page title** follows the open filament ("Shelf brackets · Filaments"), so history entries and tabs are readable.
- **Contrast (WCAG AA):** "Saved", the delete notice and red messages on a light-red background failed (3.2–4.4:1). New text tokens `success-strong` (#15803d) and `error-strong` (#b91c1c) for text on light backgrounds; placeholders use `neutral-600`.
- **Tap targets:** below 768px every button and input is at least 44px tall, and tags and filter chips get a 44px hit area without changing how they look.
- **Phone details from the Vercel Web Interface Guidelines review:** inputs at least 16px on phones (no iOS zoom on focus), `touch-action: manipulation`, a tap highlight in the brand tint, `theme-color`, no rubber-banding on desktop pointers, a "Skip to filaments" link, placeholders ending in "…".
- One more small script, `ui/static/js/pane.js` (no framework): `inert`, focus moves and the dialog focus. Without it the layout still works.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `web-ui`: the shell layout's breakpoint and single-column flow; "Reading a filament on a phone" is replaced by the full phone behaviour (inert feed, tags that close and filter); new requirements for focus management, the page title, contrast and tap targets.

## Impact

- **Code:** `backend/ui/`: templates (overlay below the header, `data-pane-open`, heading focus target, skip link, title blocks), `views.py` (closing to a different feed query also returns the feed results; detail responses carry `<title>`), `tailwind/source.css` (tokens, tap targets, touch and overscroll rules), `static/js/pane.js`.
- **Edge:** none (`/static/js/*` is already allowed since step 15).
- **Tests:** single-column markup, phone tag links, close-and-filter response, titles, the inert/focus hooks present in markup, the contrast of every text/background token pair the templates use (computed in the test), tap-target CSS present in the built source.
- **Config / env vars:** none.

## Decisions settled for this step

- Breakpoint 768px (`md`), asked and settled 2026-11-30 (frontend plan's last Deferred Decision).
