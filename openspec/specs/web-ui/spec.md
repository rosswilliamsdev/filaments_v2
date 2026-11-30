# web-ui Specification

## Purpose
The private web UI where the user browses, searches and edits filaments: the login-protected pages, the shell layout they share, and the design tokens and static assets every page draws on.
## Requirements
### Requirement: Web UI pages need a session
Every web UI page SHALL require a signed-in Django session. A signed-out visitor SHALL be redirected to `/accounts/login/` with the page they asked for as `next`, and returned to it after signing in. The web UI SHALL NOT accept the API's service token or an OAuth access token in place of a session.

#### Scenario: Signed out
- **WHEN** a signed-out visitor opens `/`
- **THEN** they are redirected to `/accounts/login/?next=/`

#### Scenario: Sign in and come back
- **WHEN** they sign in on that page
- **THEN** they land on `/` and see the shell

#### Scenario: Bearer token is not a session
- **WHEN** a request for `/` carries `Authorization: Bearer <service token>` and no session
- **THEN** it is redirected to the login page like any signed-out visitor

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show a header with the app title and a sign-out control, a feed pane with a search box and, while no feed exists, the empty-feed prompt to dictate a first filament to Claude, and a detail pane with a placeholder asking the user to select a filament. On wide screens the panes SHALL sit side by side; on narrow screens they SHALL stack in one column with the feed first.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page has the header with "Filaments" and a sign-out button, the feed pane, and the detail pane placeholder

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width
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
