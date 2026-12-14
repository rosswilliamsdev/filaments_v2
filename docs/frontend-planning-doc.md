# Frontend Planning Doc: Filaments v2 Web UI
_Generated 2026-11-19_

## Project Context
A private web UI for Filaments v2, used by one person (Ross). Filaments are captured by dictating to Claude in the Claude app, which saves them through the MCP server; the web UI is where they are browsed, searched, and edited. Each filament has a title, a Markdown body, and tags.

- **Core job-to-be-done:** scan recent thinking, find a past filament quickly, and correct or refine it.
- **New project**, built alongside the Filaments v2 backend (see `PRD.md`).
- **No deadline.** The web UI ships in Phase 2, after voice capture works. It is reachable remotely (including from a phone) through the same Cloudflare Tunnel, behind Django login.

## Tech Stack
- **Rendering:** Django templates (server-rendered), with HTMX for partial swaps
- **Styling:** Tailwind CSS v4 via the standalone CLI (no Node install), run by `django-tailwind-cli`
- **Components:** Django `{% include %}` partials; each HTMX swap target is its own partial
- **JS:** HTMX only; no frontend framework (small hand-written scripts where HTMX can't do it: `editor.js`, `pane.js`, `guide.js`, `graph.js`)
- **Markdown:** rendered server-side
- **Deployment:** served by Django from the home laptop (Docker Compose)

## Aesthetic Direction
The Filaments v1 design system carries over unchanged:
- **Palette:** warm neutrals
- **Mode:** light only, except the `/graph` canvas (step 20)
- **Typography:** Lora (headings/reading), Inter (UI), JetBrains Mono (code/metadata)
- **Shape:** 8px radius
- **Motion:** 150ms, minimal (two exceptions, both on the tag graph: its entrance animation, step 22, and its idle drift, step 23; see `docs/design-system.md` → Motion)
- **Primary reference:** Day One (desktop app layout and journal feel)

Design tokens are defined in the Tailwind config so the whole UI draws from one source. The tokens and component styles are in `docs/design-system.md`.

## Interaction Philosophy
- **Motion budget:** subtle polish only, at 150ms (fades on swaps, loading indicators). The tag graph's entrance animation (step 22, about 5s, skippable, a 300ms fade under reduced motion) and its idle drift (step 23, 1.5–2px, none under reduced motion) are the only exceptions
- **Input:** mouse-driven; no keyboard shortcut layer in scope
- **HTMX hooks:** `.htmx-indicator` / `.htmx-request` for loading states; `.htmx-swapping` / `.htmx-added` for fades
- **No** drag-and-drop or gesture patterns

## UX Flows

### Primary Flow
1. Open the site and land on a **split pane**: the feed on the left, detail on the right.
2. The **feed** is chronological, newest first, with a **search box at the top**.
3. The feed **infinite-scrolls**: the last card uses `hx-trigger="revealed"` to load the next page of 20.
4. Typing in search updates the feed after a **300ms debounce**.
5. Clicking a filament loads it in the **detail pane**: title, body (Markdown), tags, and created/updated dates.
6. Clicking a tag filters the feed to that tag.
7. Fields in the detail pane are **editable in place** and **auto-save** (see Forms & Validation).
8. Below the body, a closed **"What I said"** section lists the user's original dictations for the filament, oldest first with their dates: plain text, read-only, even while editing (step 17).
9. The header links to the **writing guide** at `/guide`: the guide rendered from Markdown, with Edit → one text field, Save and Cancel. A plain form, no auto-save (it's edited rarely and on purpose). A save based on an older version (Claude changed it meanwhile) keeps the text on screen with "The guide was changed elsewhere. Copy your text, then reload." (step 17).
10. The header's first link is **Graph** (`/graph`, step 20): tags drawn on a dark canvas as nodes sized by use, joined when they share a note, coloured and labelled by theme; loose tags faded. Laid out on the server (networkx), so it needs no JavaScript; `graph.js` fades everything but a tag's neighbours on hover and focus. Clicking a tag opens the feed filtered by it. Beside it, the theme list (the text alternative) renames themes and moves tags with small forms. Below 768px only the list is shown.
11. With no filament open (first load, after sign-in, after closing or deleting one), the detail pane shows the same **tag graph** instead of a placeholder, with a "Themes" link to `/graph` (step 21). Theme edits stay on `/graph`. Phones are unchanged: below 768px the feed fills the screen.

### Edge States
- **Empty feed:** a short prompt to dictate a first filament to Claude.
- **No search results:** "No filaments match", with a button to clear the search.
- **Loading (feed):** a small spinner at the bottom of the feed while the next page loads.
- **Loading (save):** a subtle "Saving… / Saved" indicator in the detail pane.
- **Save failure** (e.g. laptop unreachable): keep the edits on screen, show "Not saved, retrying", and retry automatically.
- **Dense:** handled by infinite scroll with 20 per page.

### Forms & Validation
- **Edit pattern:** in-place editing with auto-save; no Edit/Save buttons.
- **Debounce:** a save fires after about 1 second without typing.
- **Validation:** server-side, against the shared Pydantic schemas (tags ≤8, lowercase, hyphenated).

### URL State
- The selected filament and the active search live in the URL via `hx-push-url`, e.g. `/filaments/<id>?q=album`.
- Refresh, the back button, and bookmarks restore the same view.

## Responsive & Accessibility
- **Desktop-first.**
- **Small screens (Phase 2 phone access):** the split pane collapses to a **single column**. The feed shows first, and tapping a filament opens its detail.
- **Accessibility baseline:** semantic HTML, WCAG AA contrast, visible focus states, and 44px tap targets in the mobile layout.

## Performance & Quality Targets
- **Feed:** 20 filaments per page, loaded on scroll.
- **Search:** 300ms debounce.
- **Auto-save:** about 1 second debounce.
- **Priority areas:** form reliability (auto-save must never silently lose edits), then accessibility baseline, then mobile layout.

## Deferred Decisions
_Settled: the Tailwind wrapper is `django-tailwind-cli` (roadmap step 12, 2026-11-29)._

_Settled for step 15 (2026-11-30):_
- _Tags are editable, as one comma-separated text field normalized by the shared rules._
- _The web UI doesn't create filaments; capture stays with Claude._ **Narrowed in step 19 (2026-12-12):** uploading a Markdown or PDF file at `/upload` creates a filament; writing a new note by hand on the web stays out.
- _Delete asks for confirmation ("Delete this filament?"); there is no trash view, and recovery within the 30 days is a manual admin task._
- _A failed save is tried 5 times in all (gaps of 2, 4, 8 and 16 seconds), then shows "Not saved" with a Retry button; the edits stay on screen, and leaving asks first._
- _An edit made elsewhere (by Claude) while the editor is open is detected by version and never overwritten._

_Settled for step 16 (2026-11-30): the single-column breakpoint is 768px (Tailwind `md`)._

_Settled for step 19 (2026-12-12): **Upload** (`/upload`, linked from the header) is a plain multipart form, working without JavaScript: file, title, tags (at least one, comma-separated). Picking a file posts it once with HTMX (`step=read`) to fill in the title and tags from Markdown front matter or a leading heading (nothing saved; fields already typed in are kept); submitting sends the file again and opens the new note. Refusals come back beside their field (422) with the title and tags kept and "Choose the file again." The detail pane shows "Original file: name (size)", always a download (`/filaments/<id>/original`)._

_Settled for step 20 (`tag-themes-graph`, 2026-12-13): `/graph` draws tags on a **dark canvas**, the one exception to the light-only design system (header and theme list stay light). **Loose** tags (e.g. `journal`) are drawn faded but still connected. On **phones** (below 768px) the page shows only the theme list, not the drawing. The layout is computed on the server with **networkx** (seeded `spring_layout`, which needs numpy)._

_Settled for step 21 (`auto-tidy-graph-home`, 2026-12-13): the empty detail pane shows the tag graph (same drawing and links as `/graph`, no theme list, desktop only); clicking a node is a plain link to the filtered feed._

No deferred decisions remain open.

## References
- Vercel Web Interface Guidelines: https://vercel.com/design/guidelines
- Day One (primary design reference)
- `PRD.md` (Filaments v2)
