# web-ui Specification

## Purpose
The private web UI where the user browses, searches and edits filaments: the login-protected pages, the shell layout they share, and the design tokens and static assets every page draws on.

## Requirements

### Requirement: Web UI pages need a session
Every web UI page SHALL require a signed-in Django session. A signed-out visitor SHALL be redirected to `/accounts/login/` with the page they asked for as `next`, and returned to it after signing in. A signed-out HTMX request SHALL instead get a response that makes the browser load the login page as a whole page (`HX-Redirect`), never the login form swapped into part of the page. The web UI SHALL NOT accept the API's service token or an OAuth access token in place of a session.

#### Scenario: Signed out
- **WHEN** a signed-out visitor opens `/`
- **THEN** they are redirected to `/accounts/login/?next=/`

#### Scenario: Sign in and come back
- **WHEN** they sign in on that page
- **THEN** they land on `/` and see the shell

#### Scenario: Bearer token is not a session
- **WHEN** a request for `/` carries `Authorization: Bearer <service token>` and no session
- **THEN** it is redirected to the login page like any signed-out visitor

#### Scenario: Session expired while the page was open
- **WHEN** the web UI user types in the search box after their session has ended
- **THEN** the browser goes to the login page (with `next` set to the feed URL), and after signing in they are back on that feed

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show a header with the app title and a sign-out control, a feed pane with a search box above the feed, and a detail pane. With no filament open, the detail pane SHALL show a placeholder asking the user to select a filament. On wide screens the panes SHALL sit side by side; on narrow screens they SHALL stack in one column with the feed first.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page has the header with "Filaments" and a sign-out button, the feed pane with the search box, and the detail pane placeholder

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

### Requirement: Sign out
The sign-out control SHALL end the session with a POST request (protected by CSRF) and return the user to the login page. After signing out, web UI pages SHALL redirect to the login page again.

#### Scenario: Sign out
- **WHEN** a signed-in user presses sign out
- **THEN** they land on the login page, and opening `/` redirects them to sign in

#### Scenario: Sign out by GET is refused
- **WHEN** a signed-in user's browser sends `GET /accounts/logout/`
- **THEN** the session is not ended

### Requirement: Shared design tokens and assets
Every web UI page, including the login page, SHALL be styled by one built stylesheet whose colours, fonts, type scale, radii, shadows and motion come from a single token definition matching `docs/design-system.md`. Fonts and HTMX SHALL be served from the site's own static files at pinned versions; pages SHALL NOT load scripts, styles or fonts from other origins. The UI SHALL be light only.

#### Scenario: Shell loads its assets
- **WHEN** a signed-in user opens `/`
- **THEN** the page links the built stylesheet and HTMX from `/static/`, and every asset it references is served with status 200

#### Scenario: No third-party requests
- **WHEN** any web UI page or the login page is rendered
- **THEN** none of its `<script>`, `<link>` or `@font-face` URLs point to another origin

### Requirement: Static files served by Django
Django SHALL serve the collected static files itself (with far-future caching for hashed file names), so the web UI works through the edge without another file server. The stylesheet SHALL be built from the token source when the `web` image is built, not committed to the repository. A missing manifest SHALL NOT break page rendering.

#### Scenario: No manifest yet
- **WHEN** Django runs with DEBUG off before `collectstatic` has written its manifest
- **THEN** the login page still renders (status 200), linking the unhashed static names

#### Scenario: Static file in the running stack
- **WHEN** the `web` container is running and a browser requests the stylesheet URL from a rendered page
- **THEN** the response is 200 with a CSS content type and a long cache lifetime

### Requirement: The feed lists filaments newest first
The feed SHALL list live filaments 20 at a time, newest first, as cards showing the title, a short plain-text excerpt of the body, the created date in the home timezone, and the tags. Soft-deleted filaments SHALL NOT appear. The feed SHALL read through the same query module the API uses, in-process.

#### Scenario: Notes saved through Claude show up
- **WHEN** the web UI user opens `/` after Claude has saved 3 filaments
- **THEN** the feed shows those 3 cards, the most recent first, each with its title, excerpt, date and tags

#### Scenario: Deleted filaments are hidden
- **WHEN** Claude has deleted a filament
- **THEN** it is not in the feed

#### Scenario: Markdown is not shown raw in the excerpt
- **WHEN** a filament's body starts with `# Shelf brackets` and `**2 kilos** of PLA`
- **THEN** its excerpt reads "Shelf brackets 2 kilos of PLA" without `#` or `*`

### Requirement: Infinite scroll
When the last card of a page scrolls into view, the feed SHALL load the next 20 below it, showing a loading indicator meanwhile, and SHALL stop loading when no more filaments match. Loading more SHALL keep the active search and tag filters and SHALL NOT change the URL.

#### Scenario: Next page
- **WHEN** 45 filaments exist and the web UI user scrolls to the 20th card
- **THEN** cards 21–40 appear below it, and scrolling to the 40th loads the last 5

#### Scenario: Last page
- **WHEN** the last page has loaded
- **THEN** no further request is made

#### Scenario: Paging a search
- **WHEN** a search matches 30 filaments and the web UI user scrolls to the end
- **THEN** the next 10 loaded are the rest of that search's matches, in the same ranking order

### Requirement: Search the feed
The feed's search box SHALL filter the feed by keyword, the same search Claude uses (titles, bodies and tag names; websearch syntax; best match first), updating about 300ms after the user stops typing, and on Enter. Clearing the box SHALL show the full feed again. It SHALL also work as a plain GET form without JavaScript.

#### Scenario: Keyword search
- **WHEN** the web UI user types "shelf brackets"
- **THEN** after a short pause the feed shows only filaments matching it, best match first

#### Scenario: Tag names are searched too
- **WHEN** the web UI user searches for "printing" and a filament has the tag `printing` but not the word
- **THEN** that filament is in the results

#### Scenario: Clear the search
- **WHEN** the web UI user empties the search box
- **THEN** the feed shows all filaments, newest first

#### Scenario: "Clear search" empties the box
- **WHEN** the web UI user clicks "Clear search" (or a tag or chip) after typing a search
- **THEN** the search box shows the search the results are for, so typing next starts from it

### Requirement: Filter the feed by tag
Clicking a tag on a card SHALL add it to the feed's active tag filters, keeping the search text. Active tags SHALL be shown as chips, each removable on its own. With several active tags, only filaments having all of them SHALL be shown. Tags given in the URL SHALL be normalized like tags written through Claude.

#### Scenario: Click a tag
- **WHEN** the web UI user clicks the `shopping` tag on a card
- **THEN** the feed shows only filaments tagged `shopping`, and a `shopping` chip appears

#### Scenario: Two tags
- **WHEN** the active tags are `shopping` and `printing`
- **THEN** only filaments with both tags are shown

#### Scenario: Remove a tag
- **WHEN** the web UI user removes the `printing` chip
- **THEN** the feed shows filaments tagged `shopping` again

#### Scenario: Tag typed in the URL
- **WHEN** the web UI user opens `/?tag=Shopping List`
- **THEN** the feed is filtered by `shopping-list`

### Requirement: Feed state lives in the URL
The search text and active tags SHALL be kept in the page URL (`q` and repeated `tag` parameters). Each search or filter change SHALL update the URL as a new history entry, in one canonical form (empty parts left out, tags sorted), so the same state always has the same URL. Opening, refreshing or going back to a feed URL SHALL show that same search and filters, rendered by the server on a full page load.

#### Scenario: Refresh
- **WHEN** the web UI user searches "album", clicks the tag `music`, and refreshes
- **THEN** the URL is `/?q=album&tag=music` and the page shows the same results, the search box holding "album" and a `music` chip

#### Scenario: Back button
- **WHEN** they then press back
- **THEN** the feed returns to the search for "album" without the tag filter, with "album" in the search box

#### Scenario: Canonical URL
- **WHEN** the web UI user empties the search box with no tag filters
- **THEN** the URL becomes `/`, not `/?q=`

#### Scenario: Partial and full responses are cached separately
- **WHEN** the feed returns part of the page for an HTMX request
- **THEN** the response carries `Vary: HX-Request, HX-History-Restore-Request`, so the browser never shows a partial as the whole page (HTMX history restores send both headers and get the whole page)

### Requirement: Empty and no-results states
With no live filaments at all and no search or filters, the feed SHALL show a short prompt to dictate a first filament to Claude. A page past the end of an existing feed (an old link) SHALL say there are no more filaments and link back to the newest, not show the brand-new-store prompt. With a search or filters that match nothing, it SHALL show "No filaments match" and a button that clears the search and filters. When results exist, the feed SHALL say how many match, announced to screen readers.

#### Scenario: Brand-new store
- **WHEN** there are no filaments
- **THEN** the feed shows the prompt to dictate a first filament to Claude

#### Scenario: Nothing matches
- **WHEN** the web UI user searches for a word no filament contains
- **THEN** the feed shows "No filaments match" and a "Clear search" button, which brings back the full feed

#### Scenario: Past the last page
- **WHEN** there are 5 filaments and a request asks for `offset=40`
- **THEN** the feed shows "No more filaments", not the prompt to dictate a first one

### Requirement: Readable messages for unusable input
Search input the shared list schema rejects (such as a tag over 50 characters or a negative offset) SHALL produce a plain-language message in the feed, taken from the schema's validation message, with status 200 and never a server error. The active tags that are valid on their own SHALL stay as chips, so one bad parameter doesn't drop the other filters.

#### Scenario: Tag too long
- **WHEN** the web UI user opens `/?tag=` followed by 60 letters
- **THEN** the feed shows a short message saying the tag is too long, and no results

#### Scenario: Other filters survive a bad tag
- **WHEN** the web UI user opens `/?tag=music&tag=` followed by 60 letters
- **THEN** the message shows and the `music` chip stays

#### Scenario: Bad offset
- **WHEN** a request asks for `offset=-5`
- **THEN** the feed shows a message instead of results, and nothing fails

### Requirement: Open a filament in the detail pane
Each feed card SHALL be one link that opens its filament in the detail pane, without reloading the page or changing the feed's search, filters or scroll position. The detail pane SHALL show the title, the body rendered from Markdown, the tags, and the created date in the home timezone. It SHALL also show the updated date when the filament has been changed since it was created. Tags in the detail pane SHALL add a tag filter to the feed like tags on cards, keeping the filament open.

#### Scenario: Open a card
- **WHEN** the web UI user clicks the card "Shelf brackets" in the feed
- **THEN** the detail pane shows "Shelf brackets" as its heading, the rendered body, its tags and its created date, and the feed is unchanged

#### Scenario: Edited filament shows when it was updated
- **WHEN** a filament Claude saved on Nov 10 was edited on Nov 12
- **THEN** the detail pane shows both dates, created Nov 10 and updated Nov 12

#### Scenario: Never edited
- **WHEN** a filament has not been changed since it was saved
- **THEN** the detail pane shows only the created date

#### Scenario: Tag in the detail pane
- **WHEN** the web UI user clicks the `printing` tag in the open filament
- **THEN** the feed is filtered by `printing` and the filament stays open

#### Scenario: Deleted filaments can't be opened
- **WHEN** a request opens a filament Claude has deleted
- **THEN** the filament is treated as not found

### Requirement: Rendered Markdown is safe
The body SHALL be rendered from Markdown on the server: headings, emphasis, strikethrough, lists, links, block quotes, inline code, code blocks and tables. Raw HTML in a body SHALL be shown as text, never as markup. Links SHALL only keep `http`, `https` and `mailto` targets or relative URLs; other schemes such as `javascript:` SHALL NOT become links. Links to other sites SHALL open in a new tab without giving that tab access to the web UI (`rel="noopener noreferrer"`); relative and `#fragment` links SHALL stay in the same tab. Images SHALL NOT be loaded: each is shown as a link to the image, so opening a note never makes the browser contact another site.

#### Scenario: Markdown renders
- **WHEN** a body has `# Plan`, `**2 kilos**`, a list, a fenced code block and a table
- **THEN** the detail pane shows a heading, bold text, a list, a code block and a table

#### Scenario: HTML in a body is not run
- **WHEN** a body contains `<script>alert(1)</script>` or `<img src=x onerror=alert(1)>`
- **THEN** it is shown as text and no script or image element is added to the page

#### Scenario: Unsafe link dropped
- **WHEN** a body contains `[click](javascript:alert(1))`
- **THEN** the page has no link to `javascript:`

#### Scenario: Remote image not loaded
- **WHEN** a body contains `![receipt](https://example.com/r.png)`
- **THEN** the page shows a "receipt" link to that URL and no image element

### Requirement: The open filament lives in the URL
Opening a filament SHALL push its URL, `/filaments/<id>`, followed by the feed's canonical query (`q` and sorted `tag` parameters), as a new history entry. Opening, refreshing or going back to such a URL SHALL show that filament in the detail pane and the feed with that search and those filters, rendered by the server on a full page load. Searching, filtering and paging while a filament is open SHALL keep it open and keep its path in the URL. A close control SHALL return to the feed URL without the filament.

#### Scenario: Refresh with a filament open
- **WHEN** the web UI user searches "album", opens "Album cover" and refreshes
- **THEN** the URL is `/filaments/<id>?q=album`, the detail pane shows "Album cover", and the feed shows the search for "album"

#### Scenario: Back closes, forward reopens
- **WHEN** they then press back, then forward
- **THEN** back shows the feed for "album" with nothing open, and forward opens "Album cover" again

#### Scenario: Search with a filament open
- **WHEN** a filament is open and the web UI user searches "budget"
- **THEN** the URL becomes `/filaments/<id>?q=budget` and the filament stays open

#### Scenario: Close
- **WHEN** the web UI user closes the open filament at `/filaments/<id>?q=album`
- **THEN** the URL becomes `/?q=album` and the detail pane shows the placeholder

#### Scenario: Close after a new search
- **WHEN** a filament is open at `/filaments/<id>?q=album`, the web UI user searches "shelf", then closes it
- **THEN** the URL becomes `/?q=shelf`, matching the feed on screen

#### Scenario: Card clicked while a search is loading
- **WHEN** the web UI user types a search and clicks a card before the results arrive
- **THEN** the URL, the highlighted card and the detail pane all end on the clicked filament

#### Scenario: Responses are cached separately
- **WHEN** the detail pane is returned on its own for an HTMX request
- **THEN** the response varies on the HTMX request headers and is marked never to be cached (`Cache-Control: no-store`), like every web UI response

### Requirement: The open filament's card is highlighted
The feed card of the open filament SHALL be visibly highlighted and marked `aria-current`. When another filament is opened, the highlight SHALL move to its card. No card SHALL be highlighted when no filament is open.

#### Scenario: Highlight on a full page load
- **WHEN** the web UI user opens `/filaments/<id>` directly
- **THEN** that filament's card in the feed is highlighted and has `aria-current`, and no other card has

#### Scenario: Highlight moves
- **WHEN** "Shelf brackets" is open and the web UI user opens "Album cover"
- **THEN** "Album cover" is highlighted and "Shelf brackets" is not

### Requirement: Filament not found
Opening an id that doesn't exist, isn't a valid id, or belongs to a deleted filament SHALL show "This filament doesn't exist or was deleted" in the detail pane, with a link back to the feed and status 404. The feed SHALL still be shown and work on a full page load.

#### Scenario: Unknown id
- **WHEN** a signed-in user opens `/filaments/<random uuid>`
- **THEN** the status is 404, the detail pane says the filament doesn't exist or was deleted, and the feed is shown

#### Scenario: Deleted while the page was open
- **WHEN** a card is clicked after Claude deleted that filament
- **THEN** the detail pane shows the not-found message instead of an error

#### Scenario: Not an id
- **WHEN** a request opens `/filaments/not-a-uuid`
- **THEN** the status is 404 and no server error occurs

### Requirement: Reading a filament on a phone
At phone width, an open filament SHALL cover the feed, with a "Back to feed" link that returns to the feed URL without the filament. Its tags SHALL be shown as labels there, not links, since the feed they would filter is hidden. The page SHALL NOT scroll horizontally, including for long code lines and tables, which SHALL scroll inside their own box.

#### Scenario: Open on a phone
- **WHEN** the web UI user taps a card at phone width
- **THEN** the filament fills the screen with a "Back to feed" link, and the feed is underneath unchanged

#### Scenario: Back to the feed on a phone
- **WHEN** they tap "Back to feed"
- **THEN** the feed shows again at the same search and filters
