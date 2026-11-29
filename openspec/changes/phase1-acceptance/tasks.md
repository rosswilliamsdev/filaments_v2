## 1. Verify the uptime target

- [x] 1.1 Confirm `/.well-known/oauth-protected-resource/mcp` returns 200 + JSON naming `<public>/mcp` through the edge, and `/api/health` is still 404 (checked through the tunnel: the Mac's `.env` has no remote settings, so its local `mcp` doesn't start)
- [x] 1.2 Confirm the same path through the tunnel on the laptop (`https://myfilaments.dev/...`), and record the exact response to put in the doc

## 2. docs/always-on.md

- [x] 2.1 Lid and sleep: the logind drop-in (`HandleLidSwitch`, `HandleLidSwitchExternalPower`, `HandleLidSwitchDocked` = ignore), `systemctl mask` of the five sleep targets (incl. suspend-then-hibernate), and how to verify each
- [x] 2.2 Boot: enable `docker` and `containerd`, start once with `--profile public`, explain that `restart: unless-stopped` brings it back and that `compose down`/`stop` keeps it down
- [x] 2.3 Power: plugged in, battery as buffer, optional BIOS "power on after AC loss" and charge limit, a temperature check with the lid closed
- [x] 2.4 Reboot test with expected results (five services up, tunnel Healthy, `crontab -l` has the backup job, a dictation works)
- [x] 2.5 External uptime monitor: URL, 5-minute interval, expect 200, alert by email/push; test it by stopping `cloudflared`

## 3. docs/acceptance.md

- [x] 3.1 The five dictation checks plus the 10-tag validation check, each with what to say and what reply passes
- [x] 3.2 Definitions: what counts as lost vs. an issue; what to do on a failure (time of the dictation, `logs/django.log`, `docker compose logs mcp`, fix, then the count starts over)
- [x] 3.3 The 7-day log table (date, dictated, found, issues)

## 4. Project docs

- [x] 4.1 CLAUDE.md: project status (step 11 in progress) and pointers to `docs/always-on.md` and `docs/acceptance.md`
- [x] 4.2 `docs/roadmap.md` step 11: link the two docs

## 5. On the laptop (Ross)

- [x] 5.1 Apply `docs/always-on.md` and pass the reboot test
- [x] 5.2 Set up the uptime monitor and see it alert once
- [x] 5.3 Run the dictation checks from the phone
- [x] 5.4 Seven clean days in the log, then archive the change
