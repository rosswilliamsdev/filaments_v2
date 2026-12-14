# Design System — Filaments v2 Web UI

> The visual language for the Phase 2 web UI (`docs/frontend-planning-doc.md`). The colour, type, spacing, radius, shadow and motion tokens come from Filaments v1 unchanged. What changed for v2: the UI is built with Django templates, HTMX and Tailwind (standalone CLI, no Node), the layout is a split pane on desktop, and the v1-only features (voice recording, document processing, Ask AI, linking) are gone. Where this file and the frontend planning doc disagree, the planning doc wins.

## Table of Contents
- [Overview](#overview)
- [Color Tokens](#color-tokens)
- [Typography](#typography)
- [Spacing Scale](#spacing-scale)
- [Border Radius](#border-radius)
- [Shadows](#shadows)
- [Layout & Breakpoints](#layout--breakpoints)
- [Motion](#motion)
- [Components](#components)
- [Accessibility](#accessibility)
- [Usage Notes](#usage-notes)
- [Deferred Decisions](#deferred-decisions)

## Overview

Calm, warm, editorial. A personal notes archive that feels like a well-designed journal: content-forward, spacious, quiet. Day One (the desktop app) is the design reference. Light mode only.

## Color Tokens

All colours are defined once in the Tailwind theme (`backend/ui/tailwind/source.css`) and used through utility classes. Templates never hard-code hex values.

### Brand
| Token | Value | Usage |
|---|---|---|
| `brand-50` | `#faf8f6` | Subtle background tint, selected feed card |
| `brand-100` | `#f3efe9` | Card hover, tag background |
| `brand-200` | `#e6ddd3` | Borders, dividers |
| `brand-300` | `#d4c5b5` | Inactive/muted elements (decorative only) |
| `brand-400` | `#b8a48e` | Decorative only (fails contrast as text) |
| `brand-500` | `#9c8368` | Icons, focus rings, large text only |
| `brand-600` | `#7d6750` | Primary accent, links, interactive elements |
| `brand-700` | `#5e4d3b` | Strong emphasis, tag text |
| `brand-800` | `#3f3328` | Headings |
| `brand-900` | `#231c16` | Primary text |

### Neutral
| Token | Value | Usage |
|---|---|---|
| `neutral-0` | `#ffffff` | Page background |
| `neutral-50` | `#fafaf9` | Raised surface background |
| `neutral-100` | `#f5f5f4` | Input backgrounds |
| `neutral-200` | `#e7e5e4` | Borders, pane divider |
| `neutral-300` | `#d6d3d1` | Disabled states |
| `neutral-400` | `#a8a29e` | Disabled text (decorative only) |
| `neutral-500` | `#78716c` | Secondary text, metadata |
| `neutral-600` | `#57534e` | Body text, placeholders |
| `neutral-700` | `#44403c` | Strong body text |
| `neutral-800` | `#292524` | Headings |
| `neutral-900` | `#1c1917` | Primary text |

### Semantic
| Token | Value | Usage |
|---|---|---|
| `error` | `#dc2626` | Destructive buttons (fill, or text on white), error borders |
| `error-light` | `#fef2f2` | Error background |
| `error-strong` | `#b91c1c` | Red **text**: status errors, field errors, the feed's and the login page's error messages (5.9:1 on `error-light`; `error` there is only 4.4:1) |
| `success` | `#16a34a` | Success fills and icons only (3.3:1 on white: never small text) |
| `success-light` | `#f0fdf4` | Success background |
| `success-strong` | `#15803d` | Green **text**: "Saved", the "Deleted …" notice (5.0:1 on white, 4.8:1 on `success-light`) |
| `warning` | `#d97706` | Warning states (icons and large text only) |
| `warning-light` | `#fffbeb` | Warning background |
| `info` | `#2563eb` | Info states |
| `info-light` | `#eff6ff` | Info background |

### Surface
| Token | Value | Usage |
|---|---|---|
| `surface-page` | `#ffffff` | Page background, detail pane |
| `surface-raised` | `#fafaf9` | Feed pane, cards |
| `surface-overlay` | `#ffffff` | Dialogs |
| `surface-input` | `#f5f5f4` | Input fields (search box, login form) |

## Typography

### Font Families
Self-hosted `woff2` files served as static files (no third-party font requests).

| Token | Family | Usage |
|---|---|---|
| `font-serif` | Lora | Headings, filament titles, the rendered Markdown body's headings |
| `font-sans` | Inter | Body text, UI elements, labels |
| `font-mono` | JetBrains Mono | Dates, metadata, code in Markdown |

### Type Scale
| Token | Size | Line Height | Weight | Font |
|---|---|---|---|---|
| `text-xs` | 12px | 16px | 400 | Inter |
| `text-sm` | 14px | 20px | 400 | Inter |
| `text-base` | 16px | 24px | 400 | Inter |
| `text-lg` | 18px | 28px | 400 | Inter |
| `text-xl` | 20px | 28px | 600 | Lora |
| `text-2xl` | 24px | 32px | 600 | Lora |
| `text-3xl` | 30px | 36px | 700 | Lora |

Inputs use at least `text-base` (16px), so iOS Safari doesn't zoom in on focus.

### Weight Tokens
| Token | Value |
|---|---|
| `font-normal` | 400 |
| `font-medium` | 500 |
| `font-semibold` | 600 |
| `font-bold` | 700 |

## Spacing Scale

4px base grid.

| Token | Value |
|---|---|
| `spacing-0` | 0px |
| `spacing-1` | 4px |
| `spacing-2` | 8px |
| `spacing-3` | 12px |
| `spacing-4` | 16px |
| `spacing-5` | 20px |
| `spacing-6` | 24px |
| `spacing-8` | 32px |
| `spacing-10` | 40px |
| `spacing-12` | 48px |
| `spacing-16` | 64px |
| `spacing-20` | 80px |

## Border Radius

| Token | Value | Usage |
|---|---|---|
| `radius-none` | 0px | — |
| `radius-sm` | 4px | Small elements |
| `radius-md` | 8px | Default: cards, inputs, buttons |
| `radius-lg` | 12px | Dialogs |
| `radius-xl` | 16px | — |
| `radius-full` | 9999px | Tags, pills |

## Shadows

Minimal. Used sparingly for elevation, not decoration.

| Token | Value | Usage |
|---|---|---|
| `shadow-sm` | `0 1px 2px rgba(0,0,0,0.05)` | Feed cards |
| `shadow-md` | `0 4px 6px rgba(0,0,0,0.07)` | Feed card hover |
| `shadow-lg` | `0 10px 15px rgba(0,0,0,0.1)` | Dialogs |

## Layout & Breakpoints

Desktop-first design, after Day One's desktop app:

- **Split pane (desktop):** the feed on the left, the detail pane on the right, filling the viewport height. Each pane scrolls on its own. The feed is a fixed-width column (about 360–400px) on `surface-raised` with a 1px `neutral-200` divider; the detail pane takes the rest on `surface-page`.
- **Header:** above both panes, full width (see Components).
- **Reading width:** the detail pane's content is capped at `720px` and centred in the pane, so long Markdown bodies stay readable on wide screens.
- **Small screens:** below **768px** (Tailwind `md`, settled in step 16) the split pane collapses to a single column. The feed shows first; tapping a filament opens it over the feed, below the header (Sign out stays reachable), with "← Back to feed". The feed stays loaded underneath with its scroll position but is `inert` (`ui/static/js/pane.js`), and the open filament scrolls on its own (`overscroll-behavior: contain`).
- **Focus:** opening a filament moves focus to its title; Edit to the title field; closing (or deleting) back to that filament's card, else the search box. A "Skip to filaments" link is the first thing in the header.
- **Touch (below 768px):** buttons and fields at least 44px tall; tags and chips keep their look with an invisible 44px hit area (`.tag-hit`); fields at least 16px (no iOS zoom); `touch-action: manipulation`; zoom is never disabled.

**Writing the CSS:** Tailwind's breakpoint prefixes are `min-width`, so write the single-column layout as the unprefixed base and add the split pane at the breakpoint prefix. That keeps one layout per size without overrides.

## Motion

Minimal. Transitions only: no entrance animations, no bouncing.

**One exception: the tag graph draws itself in** (step 22, decided by the user on 2026-12-13). Each time the graph appears (`/graph`, or swapped into the home page's empty pane), its dots flicker and scale in theme by theme with a slight overshoot and a ripple ring, then its edges draw between them: about 5 seconds, run by `ui/static/js/graph.js` with the Web Animations API (timings in `openspec/specs/tag-graph`). Any click, wheel or key press finishes it at once. With `prefers-reduced-motion` the whole graph only fades in over 300ms. A theme edit on `/graph` redraws without animating. Nothing else in the UI animates on entry.

**Second exception: the tag graph drifts** (step 23, decided by the user on 2026-12-13). Once the entrance has ended or been skipped, every dot floats very slightly around its place (at most 2 SVG units, 1.5–2px, each on its own 14–20s loop), its edges staying attached. Labels stay still: text moved by fractions of a pixel shimmers. It eases in over 2s, pauses with the tab hidden, and never runs with `prefers-reduced-motion`. Nothing else in the UI moves on its own.

| Token | Value | Usage |
|---|---|---|
| `duration-fast` | 100ms | Hover states, toggles |
| `duration-default` | 150ms | Most transitions, HTMX swap fades |
| `duration-slow` | 250ms | Dialogs |
| `easing-default` | `ease-in-out` | All transitions |

HTMX hooks: `.htmx-swapping` / `.htmx-added` fade swapped content over `duration-default`; `.htmx-indicator` / `.htmx-request` show loading states. Respect `prefers-reduced-motion` by turning these transitions off.

## Components

Django templates and `{% include %}` partials; each HTMX swap target is its own partial. No component library and no JavaScript beyond HTMX.

### Header
- **Background:** `surface-page` with a 1px `neutral-200` bottom border
- **Height:** 56px
- **Content:** app title "Filaments" (Lora, `font-bold`) on the left; sign out on the right (Inter, `font-medium`, `text-sm`). Sign out is a POST form styled as a ghost button.
- No tab bar or other navigation: the split pane is the whole app.

### Feed pane
- **Search box** pinned at the top of the pane (Input styles, full pane width, `type="search"`)
- **Active tag filters** as removable chips (Tag style with a ×) above the results, then a count line ("12 filaments" / "3 matches", `text-xs`, `neutral-500`, `role="status"`)
- A list of feed cards, newest first, 20 per page; the next page loads when the last card scrolls into view
- **Loading:** a small spinner (`brand-500`) at the bottom while the next page loads
- **Empty feed:** a short prompt to dictate a first filament to Claude (`neutral-500`, centred)
- **No results:** "No filaments match", with a secondary button to clear the search

### Feed card
- **Background:** `surface-raised`; **border:** 1px `neutral-200`; **radius:** `radius-md`; **shadow:** `shadow-sm`, `shadow-md` on hover; **padding:** `spacing-4`
- **Content:** title (Lora, `text-lg` or `text-xl`, `neutral-800`), a one- or two-line plain-text excerpt of the body (`neutral-600`, `text-sm`), the date (`font-mono`, `text-xs`, `neutral-500`), tags
- **Selected:** `brand-50` background and a `brand-600` left border, plus `aria-current="true"`
- The whole card is one link (to `/filaments/<id>`), so it's one tap target

### Detail pane
- **Title:** Lora, `text-3xl`, `neutral-800`
- **Metadata row:** created and updated dates (`font-mono`, `text-xs`, `neutral-500`), tags
- **Body:** Markdown rendered on the server. Body text Inter `text-base` (or `text-lg`) in `neutral-700`; headings Lora; links `brand-600`, underlined; inline code and code blocks JetBrains Mono on `neutral-100`; blockquotes with a `brand-200` left border
- **Nothing selected:** the tag graph on its dark canvas (step 21; it was a placeholder, "Select a filament to read it"), with a "Themes" link under it, desktop only
- **Close:** a ghost "Close ×" button above the title (desktop); on a phone, "← Back to feed" instead
- **Not found:** "This filament doesn't exist or was deleted" (`neutral-600`, centred) with a secondary "Back to the feed" button
- **Tables and code blocks** scroll sideways inside their own box, so the page never does
- **Phone (until step 16):** an open filament covers the feed (`fixed`, full screen, `surface-page`)
- **Actions (read view):** a secondary "Edit" button and a destructive ghost "Delete" button below the tags. In edit mode the row above the fields holds the save indicator on the left and "Delete" plus a primary "Done" on the right

### Save indicator
- Sits at the start of the editor's action row (`#save-status`), `font-mono` `text-xs`, a polite live region (`role="status"`)
- **Saving…:** `neutral-500`
- **Saved:** `success` (`.status-saved`)
- **Not saved, retrying… / Not saved / refused / changed elsewhere:** `error` on `error-light` (`.status-error`); after the fifth failed attempt a small ghost "Retry" button follows the text
- Never disappears while edits are unsaved

### In-place editing fields
- "Edit" swaps the read view for the fields in the same pane; "Done" swaps back (step 15)
- Title and body read as plain text until hovered or focused (`.edit-field`): no visible border at rest, a 1px `neutral-200` border on hover, `brand-500` border, `surface-input` background and the focus ring on focus
- Same type styles as the read view (title Lora `text-3xl`; body Inter `text-base`, `leading-relaxed`, `neutral-700`), so switching to edit mode doesn't make the text jump. The body shows the raw Markdown
- Body textarea grows with its content (CSS `field-sizing: content` where the browser supports it; a 12rem minimum with its own scroll otherwise)
- **Tags:** one standard `.input` in `font-mono` `text-sm` ("printing, shelf-brackets"), a hint below ("Separate tags with commas; up to 8."), and the normalized saved tags as tag pills under it
- **Refused value:** the field gets the error style (`aria-invalid`) and the message below it in `error`, `text-sm`
- Labels: the title's is visually hidden; Tags and "Body (Markdown)" are visible `text-sm` labels

### Button
- **Variants:** primary (`brand-600` bg, white text), secondary (`brand-100` bg, `brand-700` text), ghost (transparent bg, `brand-600` text), destructive (`error` bg, white text: `.btn-danger`), destructive ghost (transparent bg, `error` text: `.btn-danger-ghost`)
- **Sizes:** sm (h-8, `text-sm`), md (h-10, `text-base`), lg (h-12, `text-lg`). In the single-column layout every button is at least 44px tall.
- **States:** hover (darken one step, `duration-fast`), active (darken 15%), disabled (`neutral-300` bg, `neutral-500` text, no pointer events), focus-visible ring
- **Radius:** `radius-md`; **font:** Inter, `font-medium`

### Input
- **Background:** `surface-input`; **border:** 1px `neutral-200`, on focus 1px `brand-500` plus focus ring
- **Radius:** `radius-md`; **font:** Inter `text-base`; **placeholder:** `neutral-600` (`neutral-500` is 4.4:1 on `surface-input`)
- **States:** default, focus, error (`error` border + `error-light` bg, message below in `error`), disabled (`neutral-100` bg)
- Used by the search box and the login form

### Tag
- `brand-100` bg, `brand-700` text, `radius-full`, `text-xs`, `font-medium`, padding `spacing-1` × `spacing-2`
- A tag is a link that filters the feed to that tag. In the single-column layout its tap area is padded out to 44px without changing how it looks.

### Login page
- A centred single card (max width ~360px) on `surface-page`: the title "Sign in to Filaments" (Lora `text-2xl`), the username and password inputs, a full-width primary button (lg)
- Errors in `error` above the form with `role="alert"`
- The same page serves Claude's OAuth sign-in on the phone, so it must work at phone width with no header

### Dialog
- Used for the delete confirmation (step 15): a native `popover` (`.confirm-dialog`), so Esc and a click outside cancel without any script
- **Overlay:** `neutral-900` at 40% opacity; **background:** `surface-overlay`; **radius:** `radius-lg`; **shadow:** `shadow-lg`; **max width:** 480px (less the side margins on a phone); **padding:** `spacing-6`
- **Header:** Lora `text-xl`; **actions:** right-aligned, secondary "Cancel" + destructive "Yes, delete"

## Accessibility

WCAG AA, per the frontend planning doc.

- **Text contrast (4.5:1 on white):** `neutral-500` (4.8:1) and darker, `brand-600` (5.3:1) and darker are safe for normal text. `brand-500` (3.6:1) and `warning` pass only for large text and icons. `brand-400`, `brand-300`, `neutral-400` and `neutral-300` fail and are never used for text that must be read.
- **v1 deviation:** v1 used `neutral-400` / `brand-400` for placeholder text and `neutral-400` for disabled text. Both fail AA, so v2 uses `neutral-500` instead. The token values themselves are unchanged.
- **Focus:** every interactive element has a visible `:focus-visible` ring: 2px `brand-500`, 2px offset (3:1 against the page)
- **Tap targets:** 44px minimum in the single-column layout
- **Semantics:** `<header>`, `<main>`, the feed as a `<nav>` or list with an accessible name, the detail as an `<article>`; HTMX regions that update announce changes with `aria-live="polite"` where it helps (save indicator, result counts)

## Usage Notes

### Styling approach
- Tailwind v4 via the standalone CLI, run by `django-tailwind-cli`. All tokens live in the `@theme` block of `backend/ui/tailwind/source.css`; the built CSS is a static file
- No component library. Small partials composed in templates
- Light only: no `dark:` variants and no `prefers-color-scheme` styles. **One exception (step 20):** the `/graph` canvas is dark (`graph-bg`, = `neutral-900`), with its own tokens: `graph-text` (tag labels at rest, soft), `graph-text-strong` (a highlighted tag and its neighbours), `graph-edge` (at 0.22 stroke opacity, 0.5 when highlighted), `theme-none` (unthemed and loose tags; loose tags fade their dot and edges to 0.45 and show their name in `theme-none`) and twelve theme colours `theme-0`…`theme-11` (green, orange, violet, amber, teal, rose, olive, sky, coral, lilac, sand, mint), each at least 4.5:1 on `graph-bg` (checked by `test_web_mobile.py`). Theme names sit at 0.85 opacity, every slot still 4.5:1 blended (step 23 softened the canvas). Labels on the canvas get a `graph-bg` halo. The header, theme list and forms on that page stay light. Since step 21 the same canvas also fills the home page's empty detail pane

### Design language
- Day One: clean, spacious, content-forward, editorial

### Anti-patterns
- No gradients, glassmorphism or heavy decoration
- No dark mode (the graph canvas, on `/graph` and in the empty detail pane, is the one dark surface)
- No skeleton loaders; a small spinner or the save indicator instead
- No dense tables or dashboard layouts: this is a journal, not an admin panel

## Deferred Decisions

These are open in `docs/frontend-planning-doc.md` and affect this design; settle them in the roadmap step that needs them, not here:
_Settled in step 16 (2026-11-30): the single-column breakpoint is 768px (`md`)._

_Settled in step 15 (2026-11-30): tags are edited as one comma-separated field; delete asks in a Dialog (no trash view); the web UI doesn't create filaments, so there is no "new filament" button._
