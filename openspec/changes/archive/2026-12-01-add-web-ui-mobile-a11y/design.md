# Design

## Context

After step 15: below `md` the open filament's wrapper is `fixed inset-0 z-20` over the whole page (header included), with "← Back to feed"; tags there are plain labels; the placeholder is hidden. `ui/static/js/editor.js` handles saving. Focus isn't moved anywhere on swaps. The design-system's own contrast table lists `neutral-500` and darker as safe on white, but the semantic colours were never checked on their light backgrounds.

## Goals / Non-Goals

**Goals:** a phone flow that feels like two screens (feed, filament) without losing the feed's state; keyboard and screen-reader users always know where focus is; AA contrast and 44px targets everywhere text and controls appear.

**Non-Goals:** dark mode, gestures (swipe back), a keyboard-shortcut layer, a sticky header redesign, offline support.

## Decisions

### 1. Breakpoint: 768px
Tailwind's `md` is already used everywhere since step 12, so settling on it changes no markup. Portrait tablets get the split pane (feed 380px, detail the rest).

### 2. The phone view: an overlay under the header, feed inert
The open filament stays a `fixed` layer, now `top-14` (below the 56px header) to the bottom, `overflow-y-auto overscroll-contain`. The feed isn't removed or `display:none`d, so its scroll position, loaded pages and search survive (a `display:none` scroller loses `scrollTop`). `pane.js` sets `inert` on `#feed-pane` while a filament (or the not-found message) is open below 768px, and clears it otherwise; it re-checks on every pane swap, history restore and breakpoint change. `inert` also takes the hidden feed out of the accessibility tree.
- *Alternative:* `:has()` + `display:none` on the feed. Rejected: loses the feed's scroll position.
- *Without JS:* the overlay still covers the feed; only the `inert` is missing.

### 3. Focus moves (pane.js)
After a swap into `#detail-pane` (never on a full page load, where the browser's own start is right):
- filament shown (read view): focus `#detail-title` (`<h1 tabindex="-1">`), `preventScroll`;
- editor shown: focus `#edit-title` (an explicit Edit, so the phone keyboard opening is expected);
- not-found message shown: focus the message (`#detail-missing`, `tabindex="-1"`), since the card that was clicked is now under the overlay and inert (code review);
- placeholder shown (Close, Back to feed, delete, a phone tag): focus the link of the card that was open, if it's still in the feed, else `#feed-search`.

`htmx:afterSettle` fires once for every settled element (the pane and each out-of-band card or notice) with the same request, so the script acts once per request (a `WeakSet` of XHRs). Otherwise the second run found no card and moved focus to the search box (code review). The script's breakpoint is `not all and (min-width: 48rem)`, the exact complement of Tailwind's `md`, fractional widths included.
The open id is remembered from the pane's `data-pane-open` attribute. The delete popover focuses its Cancel button on open (`toggle` event); closing a popover returns focus to its invoker natively.
- *Alternative:* `autofocus` attributes (HTMX focuses them after a swap). Rejected: they also fire on full page loads and in the popover, and can't express "return to the card".

### 4. Phone tags close and filter
The detail tags render one link per tag at every width, `href` = the feed with that tag added, but with two HTMX variants: from `md` up `hx-target="#feed-results"` (filament stays open, as in step 14); below `md` `hx-target="#detail-pane"`. A detail-pane request to `/` whose feed query differs from the page's (`HX-Current-URL`) returns the placeholder plus the feed results out of band (`#feed-results` innerHTML, with the tag inputs, search box and notice refreshed like any results response), and pushes the new feed URL. Close and Back links carry the current query, so they never trigger it.

### 5. Page titles
`shell.html` sets `<title>` to "<filament title> · Filaments" when one is open, else "Filaments" (or "Not found · Filaments"). Detail-pane responses include the same `<title>`, which HTMX applies to `document.title`. Feed responses don't change the title.

### 6. Contrast
Two text tokens: `--color-error-strong: #b91c1c` (5.9:1 on `error-light`) and `--color-success-strong: #15803d` (5.0:1 on white, 4.8:1 on `success-light`). They're used for every red or green *text* (status, notices, field errors, the login error, the feed's error message); the base `error`/`success` stay for fills and borders. Placeholders move from `neutral-500` (4.4:1 on `surface-input`) to `neutral-600`. A test computes WCAG ratios for each text/background pair the templates use, from the token values in `source.css`.

### 7. Tap targets and touch
Below 768px: `.btn`, `.input` and `.edit-field` get `min-height: 44px`; `.tag-hit` (card tags, chips, detail tags) gets an invisible `::after` 44px tall that reaches only 4px sideways (half the 8px gap) and 11px up and down (inside the 12px above a card's tag row), so the pill looks the same and neighbouring hit areas never overlap or cover the excerpt (code review). The hit area is 44px tall but can be narrower than 44px for a short tag; that's above WCAG 2.5.8's 24px minimum. "Skip to filaments" is hidden while a filament is open (the feed is inert then). The Delete ghost button uses `error-strong` text on its `error-light` hover. Global: `touch-action: manipulation` on links, buttons and fields; `-webkit-tap-highlight-color` in the brand tint; `overscroll-behavior: none` on `html` for fine pointers only (phones keep pull-to-refresh); inputs `text-base` (16px) below 768px; `<meta name="theme-color" content="#ffffff">`; a "Skip to filaments" link first in the header (to `#feed-results`, `tabindex="-1"`).

### 8. Guideline review: what's deliberately not done
- Loading spinners with show-delay/min-time: there are no spinners besides the feed sentinel, which only shows while scrolling.
- Optimistic updates: auto-save already keeps text on screen; there's nothing to roll back.
- `viewport-fit=cover`/safe areas: not opted in, so iOS keeps content out of the notch by itself.
- Title Case (Vercel-specific): the design system uses sentence case.

## Risks / Trade-offs

- [`inert` on old browsers] → Safari 15.5+, Chrome 102+; older ones just don't make the feed inert.
- [`pane.js` doesn't run (no JS)] → the layout, links and tags still work; focus isn't moved.
- [Phone-tag requests re-render the feed] → it's a new filter, so the list changes anyway; scroll goes to the top, as with any search.
- [Contrast test reads hex tokens from CSS with a regex] → it fails loudly if a token is renamed.

## Migration Plan

No data, env or edge changes. Deploy with `docker compose --profile public up -d --build`; check on a phone.
