> **Correction (2026-11-29, after archive):** this change was written for an Ubuntu Server laptop, but the server is a Windows 11 PC with Docker Desktop (commit 17a4176). `docs/always-on.md` and `openspec/specs/host-operations/spec.md` were rewritten for Windows: power plan instead of logind/masked targets, staying signed in so Docker Desktop runs, the log cap in Docker Desktop's Docker Engine settings. The uptime monitor and the acceptance checks are unchanged.

## Why

Phase 1 works on paper, but it's only useful if two things are true: the laptop is reachable whenever Ross dictates, and notes dictated from the phone actually land. Roadmap step 11 is the check: an always-on host plus a week of real daily use with no lost notes. Right now there's no written setup for the host, no way to notice an outage before a dictation fails, and no record that would show a note went missing.

## What Changes

- New `docs/always-on.md`: Ubuntu Server setup for a lid-closed, never-sleeping host. It covers ignoring the logind lid switch (on battery, external power and docked), masking the five sleep targets (sleep, suspend, hibernate, hybrid-sleep, suspend-then-hibernate), enabling `docker` and `containerd` on boot, starting the stack once with `--profile public` so `restart: unless-stopped` brings it back, staying plugged in with the battery as a short-outage buffer, optionally setting the BIOS "power on after AC loss", and a reboot test with its expected results.
- An external uptime check on `https://myfilaments.dev/.well-known/oauth-protected-resource/mcp`. The URL is public and needs no login, and a request to it goes through the tunnel, the Caddy edge and the MCP server, so an outage gets noticed in minutes instead of at the next failed dictation.
- New `docs/acceptance.md`: the phone dictation checklist (capture, find by keyword, find by tag, edit, delete, plus the tag-limit check), with the kind of reply to expect for each, a 7-day log (date, dictated, found, issues), what counts as a failure, and what to do when one happens.
- Updates to CLAUDE.md (project status, a pointer to the new docs) and to the step 11 entry in `docs/roadmap.md`.
- No application code, no new services, no new env vars.

Phase: **Phase 1 (voice capture)**, the acceptance step.

## Capabilities

### New Capabilities
- `host-operations`: the laptop stays up with the lid closed, the full stack comes back on its own after a reboot or power loss, and an external check reports when the public endpoint stops answering.
- `phase1-acceptance`: the dictation checks that define "Phase 1 works", and the week-long log that shows no notes were lost.

### Modified Capabilities
None. The remote-access allowlist already exposes the discovery path the uptime check uses.

## Impact

- Docs only: `docs/always-on.md`, `docs/acceptance.md`, `CLAUDE.md`, `docs/roadmap.md`.
- External: one free HTTP uptime monitor (e.g. UptimeRobot; not healthchecks.io, which only waits for pings), set up by Ross. No change to `edge/Caddyfile`.
- No conflict with docs/PRD.md, which already says the laptop runs lid-closed, never sleeps and stays plugged in. No Deferred Decisions are touched.
