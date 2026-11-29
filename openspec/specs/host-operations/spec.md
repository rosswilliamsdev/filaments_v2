# host-operations Specification

## Purpose
How the Windows 11 server PC stays reachable: it never sleeps, comes back signed in so Docker Desktop and the Compose stack return on their own after a restart, and an external uptime monitor on the public discovery path reports outages.
## Requirements
### Requirement: The server never sleeps
The Windows 11 server PC SHALL never sleep or hibernate while on AC power, and if it is a laptop, closing the lid SHALL do nothing. `docs/always-on.md` SHALL give the settings and how to check each one without putting the PC to sleep.

#### Scenario: Left idle
- **WHEN** nobody touches the PC for a day
- **THEN** Claude can still save and find notes through `https://myfilaments.dev/mcp`

#### Scenario: Settings checked
- **WHEN** `powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE` runs
- **THEN** the AC sleep timeout is 0 (never)

### Requirement: The session stays signed in and comes back after a restart
Docker Desktop runs only inside a signed-in Windows session, so the server SHALL stay signed in (locked is fine, signed out is not). After an update restart, Windows SHALL sign back in and lock ("Use my sign-in info to automatically finish setting up after an update"). Auto sign-in on every boot is optional and left to the owner, because it trades security for unattended recovery.

#### Scenario: Update restart
- **WHEN** Windows Update restarts the PC overnight
- **THEN** it signs back in and locks, Docker Desktop starts, and the stack returns without anyone at the PC

#### Scenario: Power cut without auto sign-in
- **WHEN** power returns after a cut and auto sign-in is off
- **THEN** the PC powers on (if the BIOS is set to "Power On" after AC loss) and waits at the sign-in screen, and the uptime monitor reports the outage until someone signs in

### Requirement: The stack comes back by itself once Docker Desktop starts
Docker Desktop SHALL start at sign-in. Once the stack has been started with `docker compose --profile public up -d`, every service's `restart: unless-stopped` SHALL bring back `db`, `web`, `mcp`, `edge` and `cloudflared` when Docker Desktop starts, and the "Filaments backup" scheduled task SHALL still be registered.

#### Scenario: Restart test
- **WHEN** the PC is restarted with `Restart-Computer` and gets signed in (automatically or by hand, then locked)
- **THEN** within five minutes `docker compose --profile public ps` shows all five services running, the tunnel shows Healthy in Cloudflare, and `Get-ScheduledTask -TaskName "Filaments backup"` shows the task as Ready

#### Scenario: Stack stopped on purpose
- **WHEN** the stack was stopped with `docker compose down` or `stop` before a restart
- **THEN** it stays down after the restart until `docker compose --profile public up -d` runs again

### Requirement: An outage is noticed from outside
An external monitor SHALL request `https://myfilaments.dev/.well-known/oauth-protected-resource/mcp` at least every 5 minutes and alert the owner when it doesn't get a 200 with JSON. This path SHALL stay public and need no login. The check SHALL NOT need any credential, and the edge allowlist SHALL NOT change to support it.

#### Scenario: Everything up
- **WHEN** the tunnel, edge and MCP server are running
- **THEN** the monitor gets 200 and JSON naming the resource `https://myfilaments.dev/mcp`

#### Scenario: Server or tunnel down
- **WHEN** the PC is off, asleep, signed out, offline, or `cloudflared`, `edge` or `mcp` is stopped
- **THEN** the monitor gets an error or a non-200 response and alerts the owner within its alert window
