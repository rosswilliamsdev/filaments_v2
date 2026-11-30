# Design

## Context

See proposal.md for why. Current state that shapes the approach:

- Django already does session login for OAuth: `ThrottledLoginView` at `/accounts/login/` (lockout in `accounts/throttle.py`), Django's `LogoutView` at `/accounts/logout/`, and a standalone "You're signed in" page at `/accounts/signed-in/` (`LOGIN_REDIRECT_URL`). The login and signed-in templates carry their own inline CSS, including dark-mode styles.
- `web` runs gunicorn with no static file serving. `STATIC_ROOT` is set but `collectstatic` never runs; the admin isn't public, so nothing has needed static files through the edge yet.
- The edge (`edge/Caddyfile`) is an allowlist; anything not listed is answered with 404 by Caddy.
- Tokens: `docs/design-system.md` (updated 2026-11-29 to match the frontend planning doc's split pane).
- No new request/response shapes: the shell renders no filament data, so the shared `schemas` package is untouched. Steps 13–15 will reuse its read models for the feed and detail views, and the web UI calls `filaments/queries.py` and `services.py` in-process, never the HTTP API.

## Goals / Non-Goals

**Goals:**
- One base template, one token source and one built stylesheet that steps 13–16 only add to.
- A dev loop that rebuilds CSS on save with one command, and a Docker image that builds its own CSS without Node or a committed build output.
- The web UI is reachable through the tunnel only behind a session.

**Non-Goals:**
- Listing, searching, showing or editing filaments (steps 13–15).
- Settling the single-column breakpoint (step 16); `md` is a placeholder.
- A Content-Security-Policy header. Worth adding once the pages are real (it would need to allow HTMX's behaviour); noted for step 16.
- Changing the admin (still never public).

## Decisions

### 1. `django-tailwind-cli` with Tailwind v4 (settled with the user)
Settings pin the CLI version (`TAILWIND_CLI_VERSION`), point the source at `backend/ui/tailwind/source.css` and the output at `backend/ui/static/css/tailwind.css` (in `STATICFILES_DIRS`, gitignored). The source holds an `@theme` block with every token from the design system, `@font-face` rules, and a small `@layer components` for repeated pieces (button, input, tag). Templates use `{% tailwind_css %}`.
- Dev: `uv run --env-file .env backend/manage.py tailwind runserver` (dev server + watcher). `tailwind build` for a one-off build.
- *Alternative:* `pytailwindcss`. Lighter, but no Django integration; we'd write our own build/watch script. Rejected by the user's choice.
- v4 over v3: v4 configures tokens in CSS (`@theme`), so no `tailwind.config.js` is needed and the token source is a CSS file. The frontend doc's "tokens in the Tailwind config" is met by that file.

### 2. A new `ui` app
`backend/ui/` holds the views, URLs, templates (`ui/base.html`, `ui/shell.html`, partials under `ui/partials/`), the Tailwind source and static assets. The login page moves onto `ui/base.html` too (it stays in `accounts/templates/registration/login.html`, but extends the base). Keeping the UI in its own app keeps `filaments` (storage) and `accounts` (auth) free of presentation code.
- *Alternative:* put templates in `filaments/`. Rejected: it mixes the domain app with the UI.

### 3. Login required per view, not by middleware
The shell view uses `LoginRequiredMixin`. Django 5.1's `LoginRequiredMiddleware` would also guard `/api/`, the OAuth endpoints and `/.well-known/…`, which must not redirect to a login page; exempting each of them is more error-prone than marking the few UI views. Steps 13–15 follow the same pattern (one mixin, plus a test per view that a signed-out request redirects).

### 4. Where sign-in and sign-out land
- `LOGIN_REDIRECT_URL = "/"`: a direct sign-in opens the web UI. OAuth sign-ins still carry `next` back to `/o/authorize/…`, so Claude's flow is unchanged.
- `/accounts/signed-in/` becomes a `RedirectView` to `/`. Its template is deleted. The edge keeps routing the path, so old links still work.
- `LOGOUT_REDIRECT_URL = "/accounts/login/"`. Django's `LogoutView` already accepts only POST, so the header's sign-out is a small form with the CSRF token.

### 5. Static files: WhiteNoise, built at image build time
- `whitenoise.middleware.WhiteNoiseMiddleware` right after `SecurityMiddleware`; outside DEBUG, `STORAGES["staticfiles"]` = `ui.storage.StaticStorage`, WhiteNoise's `CompressedManifestStaticFilesStorage` (hashed names, gzip/brotli, far-future caching) with one change: without a manifest it uses the plain names instead of raising, so `runserver` with DEBUG off can't 500 the login page (Claude's OAuth sign-in). `WHITENOISE_USE_FINDERS = True` serves those plain names. (Code review fix.)
- The Tailwind output goes to its own directory, `ui/build/` (gitignored, the only `STATICFILES_DIRS` entry); fonts and HTMX live in `ui/static/`, found by the app finder. Listing `ui/static` in `STATICFILES_DIRS` too made `collectstatic` find every file twice. (Code review fix.)
- `backend/Dockerfile` runs `python manage.py tailwind build` then `python manage.py collectstatic --noinput` after copying the source. Settings need `DJANGO_SECRET_KEY` and `FILAMENTS_API_TOKEN` to import, so those two steps get throwaway build-only values on the `RUN` line (never real secrets, never kept in the image's env).
- `runserver` with `DJANGO_DEBUG=true` uses the plain `StaticFilesStorage` (no manifest needed). Tests also need the plain storage, because no manifest exists outside the image: an autouse fixture in `backend/tests/conftest.py` overrides `STORAGES`. No new environment variable.
- *Alternative:* let Caddy serve `/static/` from a shared volume. Rejected: another moving part, and the files would need to be copied out of the image at start-up.

### 6. Fonts and HTMX are vendored
- HTMX 2 (pinned, minified) at `ui/static/vendor/htmx.min.js`, loaded with `defer`. No CDN: the edge allowlist and future CSP stay simple, and the UI keeps working when a CDN is down.
- Lora, Inter and JetBrains Mono as Latin-subset variable `woff2` files (from Fontsource), with their OFL licence files, under `ui/static/fonts/`. `font-display: swap`. The `@font-face` URLs are relative to the built CSS (`../fonts/…`), so they follow `STATIC_URL`; Tailwind leaves them as written and the manifest storage rewrites them to hashed names.
- Committed to the repo (a few hundred KB). They change rarely and the version is visible in the file path.

### 7. The shell layout
`ui/shell.html` extends `ui/base.html`:
- `<header>`: "Filaments" (Lora bold) and the sign-out form.
- `<main>` as a grid: one column by default; at `md:` (placeholder) two columns, the feed a fixed ~380px and the detail the rest, each scrolling independently within the viewport height.
- Feed pane (`ui/partials/feed_pane.html`): the search box (`type="search"`, disabled with a note until step 13 wires it), then the empty-feed prompt.
- Detail pane (`ui/partials/detail_empty.html`): "Select a filament to read it."
Each pane is its own partial, so steps 13 and 14 can swap them with HTMX without restructuring the base.

### 8. Edge allowlist additions
One new matcher in `edge/Caddyfile`, to `web:8000`: the exact path `/` and the UI's own static prefixes `/static/css/*`, `/static/fonts/*`, `/static/vendor/*`. Not `/static/*`: that would publish the admin's and the API docs' assets too (code review fix). Not a catch-all for Django: each later step adds its own paths (e.g. `/filaments/*` in step 13), keeping the rule that changing the edge is a deliberate, curl-tested act.

## Risks / Trade-offs

- [The home page is now public (it redirects to login)] → It reveals only that a Filaments login exists, as `/accounts/login/` already did. The lockout still applies; the admin and API stay 404 at the edge.
- [Session cookie lifetime] Django's default is 2 weeks, so a stolen phone stays signed in. → Acceptable for one user, and the same session already backs OAuth sign-in. Revisit in step 16 if needed.
- [Tailwind CLI download during `docker build`] needs network access and a GitHub release being available. → The version is pinned; if the download fails the build fails loudly rather than shipping unstyled pages.
- [Manifest storage breaks if a template references a file that isn't collected] → `collectstatic` runs at build time, so a missing file fails the build; a test renders every page with the manifest storage turned off and checks each referenced `/static/` URL resolves via the finders.
- [Restyling the login page could break Claude's OAuth sign-in on the phone] → The template keeps the same form fields, `next` handling and CSRF token; the existing OAuth and lockout tests run unchanged, and the change is checked once on the phone (task list).

## Migration Plan

1. Merge, then on the server: `docker compose --profile public up -d --build`. The new image builds the CSS and collects static files; `web` restarts with WhiteNoise; `edge` picks up the new Caddyfile.
2. Curl the edge (`127.0.0.1:8080`): `/` → 302 to login, the stylesheet → 200, `/api/health`, `/admin/`, `/o/introspect/` → 404.
3. Rollback: check out the previous commit and rebuild. No database changes.
