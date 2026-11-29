# host-operations Specification

## Purpose
How the Ubuntu Server laptop stays reachable: no sleep with the lid closed, the Compose stack returning on its own after a reboot or power loss, and an external uptime monitor on the public discovery path.
## Requirements
### Requirement: The host stays awake with the lid closed
The Ubuntu Server laptop SHALL keep running with its lid closed, whether on battery, on external power or docked. It SHALL never suspend, hibernate or hybrid-sleep. `docs/always-on.md` SHALL give the exact commands and how to check each one.

#### Scenario: Lid closed
- **WHEN** the laptop's lid is closed while Filaments is running
- **THEN** Claude can still save and find notes through `https://myfilaments.dev/mcp`

#### Scenario: Sleep requested
- **WHEN** something asks the system to suspend (idle timeout, a power-key or lid event)
- **THEN** nothing happens: `systemctl is-enabled` reports all five sleep targets as masked

### Requirement: The stack comes back by itself after a reboot
`docker` and `containerd` SHALL be enabled at boot. Once the stack has been started with `docker compose --profile public up -d`, a reboot or power loss SHALL bring back `db`, `web`, `mcp`, `edge` and `cloudflared` with no manual step, and the backup cron entry SHALL still be installed.

#### Scenario: Reboot test
- **WHEN** the laptop is rebooted with `sudo reboot` and nobody logs in
- **THEN** within five minutes `docker compose --profile public ps` shows all five services running, the tunnel shows Healthy in Cloudflare, and `crontab -l` still lists the backup job

#### Scenario: Power cut longer than the battery lasts
- **WHEN** power returns after the battery has run out
- **THEN** the laptop powers on (if the BIOS supports "power on after AC loss") and the stack returns as in the reboot test; if the BIOS doesn't support it, the doc says to press the power button

### Requirement: An outage is noticed from outside
An external monitor SHALL request `https://myfilaments.dev/.well-known/oauth-protected-resource/mcp` at least every 5 minutes and alert Ross when it doesn't get a 200 with JSON. This path SHALL stay public and need no login. The check SHALL NOT need any credential, and the edge allowlist SHALL NOT change to support it.

#### Scenario: Everything up
- **WHEN** the tunnel, edge and MCP server are running
- **THEN** the monitor gets 200 and JSON naming the resource `https://myfilaments.dev/mcp`

#### Scenario: Laptop or tunnel down
- **WHEN** the laptop is off, offline, or `cloudflared`, `edge` or `mcp` is stopped
- **THEN** the monitor gets an error or a non-200 response and alerts Ross within its alert window

