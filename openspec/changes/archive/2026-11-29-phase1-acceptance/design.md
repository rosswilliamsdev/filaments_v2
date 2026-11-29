> **Correction (2026-11-29, after archive):** this change was written for an Ubuntu Server laptop, but the server is a Windows 11 PC with Docker Desktop (commit 17a4176). `docs/always-on.md` and `openspec/specs/host-operations/spec.md` were rewritten for Windows: power plan instead of logind/masked targets, staying signed in so Docker Desktop runs, the log cap in Docker Desktop's Docker Engine settings. The uptime monitor and the acceptance checks are unchanged.

## Context

Steps 1–10 are built: the API, the MCP server, OAuth, the tunnel at `https://myfilaments.dev`, and nightly backups to Google Drive. The stack already runs on the Ubuntu Server laptop, and every Compose service has `restart: unless-stopped`. What's missing is the host setup that keeps it up (lid, sleep, boot), a way to notice when it's down, and the acceptance run itself. This change adds no request/response shapes and touches no MCP tools or API routes, so nothing changes in `schemas`.

## Goals / Non-Goals

**Goals:**
- One doc that turns a fresh Ubuntu Server install (with the stack already deployed) into a host that stays up lid-closed and comes back by itself.
- Hear about an outage from a monitor, not from a failed dictation.
- A checklist and log that make "a week with no lost notes" something you can check.

**Non-Goals:**
- No app code, no new Compose service, no `/api/health` exposure, no Caddyfile change.
- No automated end-to-end test from the phone: dictation in the Claude app can't be scripted.
- No voice-mode testing (custom connector tools don't work there yet, see roadmap → Future).

## Decisions

**Uptime target: `/.well-known/oauth-protected-resource/mcp`.** It's served by the `mcp` container (FastMCP's `RemoteAuthProvider`, RFC 9728 path form), is already allowed by `edge/Caddyfile` (`/.well-known/oauth-protected-resource/*`), and needs no token. A 200 proves cloudflared, Caddy and the MCP process are all up. Alternatives:
- Opening `/api/health` would mean widening the allowlist, which `remote-access` forbids.
- `/mcp` without a token returns 401 by design, so a monitor would have to treat 401 as up, and a misconfigured edge could also produce that.
- `/.well-known/oauth-authorization-server` only proves Django is up, not the MCP server Claude actually talks to.

The check doesn't prove the database or introspection works. That's acceptable: the nightly backup's healthcheck ping covers the database each night, and the acceptance log catches the rest.

**Monitor: healthchecks.io isn't the right shape, so use an HTTP uptime monitor (UptimeRobot free tier, 5-minute interval, keyword or status check).** healthchecks.io is a dead-man's switch (it waits to be pinged), which is what the backup job already uses. An outside-in probe needs a service that sends the request itself. Any equivalent works; the doc names UptimeRobot as the example and lists what to set, not how a vendor's UI looks.

**Sleep: mask the targets and set logind to ignore the lid.** Lid handling alone doesn't stop idle suspend, and masking alone still lets logind react to the lid on some firmware. Doing both is the standard headless recipe. Set it in a drop-in `/etc/systemd/logind.conf.d/filaments.conf` rather than editing `logind.conf`, so package upgrades don't clobber it.

**Boot: rely on `restart: unless-stopped` and no systemd unit for Compose.** Docker restarts containers that were running when it stopped. A systemd unit running `compose up` would duplicate that and could start a profile you'd stopped on purpose. The catch: `docker compose down` (or `stop`) means they stay down after a reboot. The doc says so.

**Cap Docker's container logs on the host (`/etc/docker/daemon.json`, 10 MB × 3).** Found while writing the doc: Django's file log rotates at 5 MB, but Docker's default `json-file` driver keeps every container's console output with no limit, which slowly fills the disk on an always-on host. A daemon-wide default keeps this change docs-only. A per-service `logging:` block in `compose.yaml` was the alternative; it would travel with the repo but touch every service and the dev machines too.

**Acceptance log lives in the repo doc.** A markdown table in `docs/acceptance.md`, filled in by hand each evening. Saving the log as Filaments notes was considered and rejected: the store under test shouldn't hold its own evidence.

## Risks / Trade-offs

- [Battery ages and swells when kept at 100% on a server laptop] → Note setting a charge limit in BIOS/TLP if the laptop supports it, and checking the battery now and then.
- [Lid closed hurts cooling on some laptops] → Doc asks to check `sensors` / CPU temp after an hour lid-closed.
- [Uptime monitor's free tier changes] → The doc says what the check is (URL, interval, expected 200), not just how to click through one vendor.
- [Week restarts on any lost note, so it could drag on] → That's intended; the done-when is about trust.

## Migration Plan

Docs only. Ross applies `docs/always-on.md` on the laptop, runs the reboot test, sets up the monitor, then starts the 7-day log. Rollback: unmask the targets and delete the logind drop-in.

## Open Questions

- **When to archive.** The docs can be finished today, but step 11 is "done when" the week passes. Recommendation: commit the docs when they're written, and archive the change after the seventh clean day, ticking the last task then.
