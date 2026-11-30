## Why

Phase 1 gets notes in through Claude; Phase 2 is where they are browsed, searched and edited in a private web UI. Before the feed, detail and editing steps (13–15) can be built, there has to be a page to put them on: a signed-in shell with the design system, Tailwind and HTMX wired up, reachable through the tunnel. Phase: **Phase 2 (web UI)**, roadmap step 12.

## What Changes

- **Deferred decision settled: the Tailwind wrapper is `django-tailwind-cli`** (chosen 2026-11-29). It downloads the pinned standalone Tailwind CLI (no Node) and gives `manage.py tailwind build`, `tailwind watch` and `tailwind runserver`.
- **A web UI app** serving the shell at `/`, behind Django session login. Signed out, `/` redirects to the login page and comes back after sign-in.
- **The shell:** a base template (header with the app title and sign out) and a split-pane skeleton: the feed pane on the left with a placeholder search box and empty state, the detail pane on the right with its "select a filament" placeholder. No filaments are listed yet (step 13).
- **Design tokens in one place:** the colours, fonts, type scale, radii, shadows and motion from `docs/design-system.md` defined in the Tailwind source CSS (`@theme`). Fonts (Lora, Inter, JetBrains Mono) are self-hosted. Light only.
- **HTMX loaded** from a pinned, vendored copy in static files (no CDN).
- **Static files served by Django** via WhiteNoise, with the CSS built and collected at image build time.
- **Login and sign-out restyled** with the shared base template and tokens, still working at phone width for Claude's OAuth sign-in. The dark-mode styles of the current login page go (light only).
- **Where sign-in lands changes:** a direct sign-in (no `next`) now lands on the web UI at `/` instead of `/accounts/signed-in/`; that old page redirects to `/`. Signing out returns to the login page.
- **The edge allowlist grows** to let the web UI through the tunnel: `/` and the UI's own static files (`/static/css/`, `/static/fonts/`, `/static/vendor/`) go to Django. `/api/`, `/admin/` and `/o/introspect/` stay 404.
- **Docs:** CLAUDE.md commands (Tailwind build/watch), `docs/remote-access.md` (the new public paths), the Tailwind item removed from the Deferred Decisions in `docs/frontend-planning-doc.md` and `docs/design-system.md`, roadmap step 12 marked settled.

## Capabilities

### New Capabilities
- `web-ui`: the private web UI: login-protected pages, the shell layout, and the design tokens and assets every web page uses. Steps 13–16 add to it.

### Modified Capabilities
- `remote-access`: the edge allowlist adds `/` and `/static/{css,fonts,vendor}/`; a direct sign-in lands on `/`.
- `oauth-server`: the login page requirement's "a direct sign-in lands in the admin" is replaced by "lands on the web UI" (the admin line was already out of date since step 9).

## Impact

- **Code:** new Django app `ui` (views, URLs, templates, Tailwind source CSS, fonts, vendored HTMX); `backend/accounts/templates/registration/` (login, signed-in removed in favour of a redirect); `backend/accounts/views.py`; `backend/config/settings.py` (apps, WhiteNoise, static settings, login/logout redirects, Tailwind settings); `backend/config/urls.py`; `backend/Dockerfile` (Tailwind build + `collectstatic`); `edge/Caddyfile`.
- **Tests:** login-required redirects, the shell rendering with CSS and HTMX, sign-in landing and sign-out, the signed-in redirect, existing OAuth sign-in tests still passing; edge routing checked with curl against the running stack.
- **Dependencies:** `django-tailwind-cli` and `whitenoise` (Python). Tailwind CLI v4 binary (downloaded by the wrapper, pinned). HTMX 2 and three font families as static files.
- **Config:** no new environment variables.
- **Public surface:** `https://myfilaments.dev/` now serves the web UI's login page to anyone; every page behind it needs a session.

## Open questions

- **Single-column breakpoint** (deferred, roadmap step 16): the skeleton collapses to one column below Tailwind's `md` (768px) as a placeholder; step 16 settles the real value.
- **Layout conflict, resolved:** v1's design system ruled out multi-pane layouts; `docs/design-system.md` was updated on 2026-11-29 to follow the frontend planning doc's split pane.
- Tag editing, web-side creation, delete UX and save retries stay deferred to step 15; nothing here depends on them.
