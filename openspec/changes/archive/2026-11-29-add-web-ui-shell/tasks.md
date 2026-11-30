# Tasks

## 1. Dependencies and settings

- [x] 1.1 Add `django-tailwind-cli` and `whitenoise` to `backend/pyproject.toml` (pinned ranges), run `uv sync`, and verify `uv run python -c "import django_tailwind_cli, whitenoise"` succeeds
- [x] 1.2 Create the `ui` app (`backend/ui/` with `apps.py`, `urls.py`, `views.py`, `templates/ui/`, `static/`, `tailwind/source.css`), add `django_tailwind_cli` and `ui` to `INSTALLED_APPS`, set `STATICFILES_DIRS`, `TAILWIND_CLI_VERSION` (pinned v4), `TAILWIND_CLI_SRC_CSS` and `TAILWIND_CLI_DIST_CSS`; gitignore the built CSS and `staticfiles/`; verify `uv run --env-file .env backend/manage.py check` passes
- [x] 1.3 Add WhiteNoise middleware and the manifest storage outside DEBUG (design §5), plus the autouse `STORAGES` override in `backend/tests/conftest.py`; verify the existing suite still passes (`uv run --env-file .env pytest`)

## 2. Design tokens and assets

- [x] 2.1 Write `ui/tailwind/source.css`: `@import "tailwindcss"`, an `@theme` block with every token in `docs/design-system.md` (brand, neutral, semantic, surface colours; font families; type scale; radii; shadows; durations and easing), `@font-face` rules, and `@layer components` for button, input and tag; verify `backend/manage.py tailwind build` produces `ui/static/css/tailwind.css` containing `--color-brand-600: #7d6750`
- [x] 2.2 Vendor HTMX 2 (pinned, minified) at `ui/static/vendor/htmx.min.js` and the Lora, Inter and JetBrains Mono Latin variable `woff2` files with their OFL licences under `ui/static/fonts/`; verify `findstatic` resolves each file
- [x] 2.3 Add a test that renders the shell and the login page and asserts every `<script src>`, `<link href>` and `@font-face url()` is a same-origin `/static/` path that the static finders resolve (spec: "Shell loads its assets", "No third-party requests")

## 3. Base template and shell

- [x] 3.1 Write `ui/base.html` (doctype, `lang`, viewport, `{% tailwind_css %}`, deferred HTMX, `<body>` on `surface-page`, a `{% block header %}` and `{% block main %}`, reduced-motion handling) and `ui/partials/header.html` (title + POST sign-out form with CSRF)
- [x] 3.2 Write the shell view (`LoginRequiredMixin`, URL `/`, name `home`) and `ui/shell.html` with the split-pane grid (one column by default, two at `md:`), `ui/partials/feed_pane.html` (disabled search box + empty-feed prompt) and `ui/partials/detail_empty.html`; add tests: signed out → 302 to `/accounts/login/?next=/`; signed in → 200 with "Filaments", the sign-out form, the search box, the empty-feed prompt and the detail placeholder; a request with only the service bearer token → 302 to login
- [ ] 3.3 Check the shell in a browser with `backend/manage.py tailwind runserver` at desktop width and at 375px: panes side by side vs. stacked feed-first, no horizontal scroll, visible focus rings, header buttons at least 44px tall on the narrow layout

## 4. Login, sign-in landing and sign-out

- [x] 4.1 Rebuild `registration/login.html` on `ui/base.html` (no header; centred card per the design system; same fields, `next`, CSRF, lockout and error messages; light only, inline CSS removed); verify `test_login_lockout.py` and `test_oauth.py` pass unchanged apart from the landing URL
- [x] 4.2 Set `LOGIN_REDIRECT_URL = "/"` and `LOGOUT_REDIRECT_URL = "/accounts/login/"`, replace `SignedInView` with a redirect to `/` and delete `signed_in.html`; update the tests: direct sign-in → `/`; sign-in with `next=/o/authorize/...` → back to the authorization request; `/accounts/signed-in/` → 302 to `/`; POST sign-out → login page and `/` then redirects; GET `/accounts/logout/` → 405 and the session survives

## 5. Image build and the edge

- [x] 5.1 Update `backend/Dockerfile` to run `manage.py tailwind build` and `manage.py collectstatic --noinput` with throwaway build-only `DJANGO_SECRET_KEY`/`FILAMENTS_API_TOKEN` on the `RUN` line; verify `docker compose up -d --build` succeeds and `curl -sI http://127.0.0.1:8000/static/<hashed tailwind css>` returns 200 with `text/css` and a long `Cache-Control`
- [x] 5.2 Add `/` (exact) and `/static/{css,fonts,vendor}/*` to the Django routes in `edge/Caddyfile`; with `docker compose --profile remote up -d --build`, curl `127.0.0.1:8080`: `/` → 302 to `/accounts/login/?next=/`, the stylesheet → 200, `/accounts/login/` → 200, and `/api/health`, `/api/filaments`, `/admin/`, `/o/introspect/`, `/filaments/` → 404

## 6. Docs

- [x] 6.1 Update CLAUDE.md (project status, layout entry for `ui/`, commands: `tailwind runserver`, `tailwind build`, the stack line's Tailwind wrapper), `docs/remote-access.md` (the new public paths and curl checks), `docs/frontend-planning-doc.md` and `docs/design-system.md` (remove the Tailwind wrapper from Deferred Decisions, recording the choice), and `docs/roadmap.md` step 12 (wrapper settled); verify every command added to CLAUDE.md runs as written
- [x] 6.2 Confirm `.env.example` needs no change (no new environment variables) and note that in the change summary

## 7. Integration check

- [ ] 7.1 Deploy on the server (`docker compose --profile public up -d --build`), then from the phone: open `https://myfilaments.dev/`, sign in, see the shell in one column, sign out; and run acceptance check 2 ("What did I say about …?") in Claude to confirm the connector's OAuth sign-in and tools still work

## Workflow follow-up

- After `/opsx:apply`, run one round of `/code-review`, verify and fix real findings with tests, and report false alarms.
- Wait for "commit and push" (straight to main), then archive with `/opsx:archive`.

> Archived 2026-11-29 with 3.3 and 7.1 still open: sign-in on the live site works (part of 7.1); the layout check and the phone check of Claude's connector are left to the user.
