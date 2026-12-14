# remote-access Specification

## Purpose
How Filaments is reachable from the internet: a Cloudflare Tunnel to a Caddy edge that allowlists only the MCP endpoint and the OAuth sign-in paths, Compose profiles that keep the tunnel off development machines, and the Django settings needed behind the proxies.
## Requirements
### Requirement: Only the MCP endpoint and sign-in are public
The `edge` service SHALL be the only service the tunnel reaches. It SHALL forward:
- `/mcp` and `/.well-known/oauth-protected-resource` (and paths under it) to the MCP server;
- `/.well-known/oauth-authorization-server`, `/o/authorize/`, `/o/token/`, `/o/revoke_token/`, `/accounts/login/`, `/accounts/logout/` and `/accounts/signed-in/` to Django;
- the web UI's home page `/`, its filament pages under `/filaments/` (including each filament's edit, delete and original-file paths), its upload page `/upload`, its writing guide page `/guide`, its graph page `/graph` with its two form paths `/graph/themes` and `/graph/tags`, and its own static files under `/static/css/`, `/static/fonts/`, `/static/vendor/` and `/static/js/` to Django.

It SHALL refuse a request body over 20 MB on `/upload` with 413, without contacting Django. It SHALL answer every other path with 404 without contacting any backend. The allowlist SHALL be kept in version control.

#### Scenario: API unreachable from outside
- **WHEN** a request for `/api/filaments`, `/api/health`, `/api/guide` or `/api/dictations` arrives through the edge
- **THEN** the response is 404 and Django receives nothing

#### Scenario: Admin and introspection unreachable
- **WHEN** a request for `/admin/` or `/o/introspect/` arrives through the edge
- **THEN** the response is 404

#### Scenario: Sign-in reachable
- **WHEN** a browser opens `/accounts/login/` through the edge
- **THEN** it gets the login page

#### Scenario: Discovery reachable
- **WHEN** a client requests `/.well-known/oauth-authorization-server` through the edge
- **THEN** it gets the authorization server metadata with issuer `https://myfilaments.dev`

#### Scenario: Other static files unreachable
- **WHEN** a request for `/static/admin/css/base.css` arrives through the edge
- **THEN** the response is 404

#### Scenario: Web UI reachable behind login
- **WHEN** a signed-out browser opens `/` through the edge
- **THEN** it is redirected to `/accounts/login/?next=/`, and the stylesheet under `/static/` that page links loads with status 200

#### Scenario: Filament page reachable behind login
- **WHEN** a signed-out browser opens `/filaments/<id>` through the edge
- **THEN** it is redirected to `/accounts/login/` with that page as `next`

#### Scenario: Guide page reachable behind login
- **WHEN** a signed-out browser opens `/guide` through the edge
- **THEN** it is redirected to `/accounts/login/` with `/guide` as `next`

#### Scenario: Upload page reachable behind login
- **WHEN** a signed-out browser opens `/upload` through the edge
- **THEN** it is redirected to `/accounts/login/` with `/upload` as `next`

#### Scenario: Graph page reachable behind login
- **WHEN** a signed-out browser opens `/graph` through the edge
- **THEN** it is redirected to `/accounts/login/` with `/graph` as `next`

#### Scenario: Theme API unreachable
- **WHEN** a request for `/api/themes/assign` or `/api/themes/rename` arrives through the edge
- **THEN** the response is 404 and Django receives nothing

#### Scenario: Original file behind login
- **WHEN** a signed-out browser opens `/filaments/<id>/original` through the edge
- **THEN** it is redirected to `/accounts/login/` and no file is sent

#### Scenario: Oversized upload stopped at the edge
- **WHEN** a 25 MB body is posted to `/upload` through the edge
- **THEN** the response is 413 and Django receives nothing

#### Scenario: Only the filament pages are added
- **WHEN** a request for `/filaments` without an id, or for `/api/filaments/<id>`, arrives through the edge
- **THEN** the response is 404

#### Scenario: Only the guide and upload pages themselves are added
- **WHEN** a request for `/guide/anything`, `/upload/anything` or `/graph/anything` arrives through the edge
- **THEN** the response is 404

#### Scenario: The editor script loads
- **WHEN** a browser requests the web UI's script under `/static/js/` through the edge
- **THEN** it is served with status 200

### Requirement: The tunnel runs only where it's wanted
The `cloudflared` service SHALL run only when the `public` Compose profile is enabled; the `mcp` and `edge` services SHALL run only with the `remote` or `public` profile, so a plain `docker compose up` runs only the database and Django. `cloudflared` SHALL take its credentials from `CLOUDFLARE_TUNNEL_TOKEN` in `.env`, and SHALL be the only service that connects to the internet. No service SHALL publish a port beyond `127.0.0.1`.

#### Scenario: Development machine
- **WHEN** `docker compose up -d` runs without a profile
- **THEN** only the database and Django start, and no tunnel token or introspection credentials are needed

#### Scenario: Local test of the public surface
- **WHEN** `docker compose --profile remote up -d` runs
- **THEN** `mcp` and `edge` start (edge on `127.0.0.1:8080`) and no tunnel starts

#### Scenario: Laptop
- **WHEN** `docker compose --profile public up -d` runs with a valid token
- **THEN** `cloudflared` connects and `https://myfilaments.dev` reaches the edge

### Requirement: Django works behind the proxies
Django SHALL always accept the Docker service name `web` as a host (the MCP container calls it). `FILAMENTS_PUBLIC_URL` SHALL be a bare origin (no path). A direct sign-in SHALL land on the web UI at `/`; `/accounts/signed-in/` SHALL redirect there. When `FILAMENTS_PUBLIC_URL` is an `https` URL, Django SHALL accept its host, trust it as a CSRF origin, treat requests forwarded with `X-Forwarded-Proto: https` as secure, and mark its session and CSRF cookies secure; for a plain `http` URL it SHALL NOT trust that header.

#### Scenario: Sign in through the tunnel
- **WHEN** you submit the login form at `https://myfilaments.dev/accounts/login/`
- **THEN** the request passes host and CSRF checks and the session cookie is marked Secure

#### Scenario: Old signed-in link
- **WHEN** a signed-in browser opens `/accounts/signed-in/`
- **THEN** it is redirected to `/`

