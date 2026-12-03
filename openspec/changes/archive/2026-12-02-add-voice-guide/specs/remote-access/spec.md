# Spec Delta

## MODIFIED Requirements

### Requirement: Only the MCP endpoint and sign-in are public
The `edge` service SHALL be the only service the tunnel reaches. It SHALL forward:
- `/mcp` and `/.well-known/oauth-protected-resource` (and paths under it) to the MCP server;
- `/.well-known/oauth-authorization-server`, `/o/authorize/`, `/o/token/`, `/o/revoke_token/`, `/accounts/login/`, `/accounts/logout/` and `/accounts/signed-in/` to Django;
- the web UI's home page `/`, its filament pages under `/filaments/` (including each filament's edit and delete actions), its writing guide page `/guide`, and its own static files under `/static/css/`, `/static/fonts/`, `/static/vendor/` and `/static/js/` to Django.

It SHALL answer every other path with 404 without contacting any backend. The allowlist SHALL be kept in version control.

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

#### Scenario: Only the filament pages are added
- **WHEN** a request for `/filaments` without an id, or for `/api/filaments/<id>`, arrives through the edge
- **THEN** the response is 404

#### Scenario: Only the guide page itself is added
- **WHEN** a request for `/guide/anything` arrives through the edge
- **THEN** the response is 404

#### Scenario: The editor script loads
- **WHEN** a browser requests the web UI's script under `/static/js/` through the edge
- **THEN** it is served with status 200
