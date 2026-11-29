# Always on: keeping the server PC up

Filaments is only useful if the server answers whenever you dictate. The server is a Windows 11
PC running Docker Desktop (host scripts in WSL Ubuntu, see `docs/backups.md`). This page is the
checklist that keeps it up: it never sleeps, stays signed in (locked), brings Docker and the
stack back after a restart, and a monitor tells you when it's down. It assumes the stack is
already running (`docs/remote-access.md`) and backups are scheduled (`docs/backups.md`).

```
 restart / power cut ─▶ BIOS powers on ─▶ Windows ─▶ signs in (then locks) ─▶ Docker Desktop starts
                                                     └─▶ restart: unless-stopped ─▶ db, web, mcp, edge, cloudflared
 03:00 Task Scheduler ─▶ wsl ─▶ ops/backup.sh --purge          (needs the session signed in)
 every 5 min: uptime monitor ──https──▶ myfilaments.dev/.well-known/oauth-protected-resource/mcp
                                          (tunnel ─▶ edge ─▶ mcp)   not 200 → alert
```

**Why "signed in" matters:** Docker Desktop is an app in your Windows session, not a service.
When nobody is signed in, Docker isn't running, so neither is Filaments, and the backup task
doesn't run either. Locking the screen is fine; signing out is not.

PowerShell commands marked *(admin)* need "Run as administrator". `docker compose` commands run
from the repo folder, in PowerShell or WSL Ubuntu.

## 1. Never sleep

Settings → System → Power & battery → Screen and sleep: **"When plugged in, put my device to
sleep after" → Never**. Turning the screen off is fine. Or *(admin)*:

```powershell
powercfg /change standby-timeout-ac 0     # never sleep on AC
powercfg /change hibernate-timeout-ac 0   # never hibernate on AC
```

If the PC is a laptop, also make closing the lid do nothing *(admin)*:

```powershell
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg /setactive SCHEME_CURRENT
```

Check:

```powershell
powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE   # "Current AC Power Setting Index: 0x00000000"
powercfg /requests                                      # optional: what's keeping it awake right now
```

Don't test by putting the PC to sleep. If a setting didn't take, it stays asleep until someone
wakes it.

## 2. Stay signed in, and come back signed in

Lock the screen (Win + L) when you walk away. Don't sign out.

A restart (Windows Update, a power cut) leaves Windows at the sign-in screen with nothing
running. Choose how it gets back:

- **After updates (recommended):** Settings → Accounts → Sign-in options → turn on **"Use my
  sign-in info to automatically finish setting up after an update"**. After an update restart,
  Windows signs you in and locks the screen, so Docker Desktop starts. It doesn't cover a power
  cut or a manual restart.
- **After any restart (optional, your call):** Sysinternals **Autologon** signs in
  automatically on every boot. It stores your password encrypted in the registry, so anyone
  who can power on the PC lands in your session (then lock it on sign-in with a startup task,
  or accept the trade-off). Without it, after a power cut someone has to sign in, and the uptime
  monitor (§5) tells you when that's needed.

Also set Settings → Windows Update → Advanced options → **Active hours** to cover when you
dictate most, so update restarts happen outside them.

## 3. Docker Desktop starts and brings the stack back

In Docker Desktop → Settings → General: **"Start Docker Desktop when you sign in"** on (also in
`docs/backups.md`). Every service in `compose.yaml` has `restart: unless-stopped`, so when
Docker Desktop starts it brings back whatever was running when it stopped. Start the full stack
once:

```bash
docker compose --profile public up -d --build
```

**The catch:** `docker compose down` or `stop` counts as "stopped on purpose", so after a
restart those containers stay down. If you stop the stack for maintenance, run the `up` command
above again afterwards. Quitting Docker Desktop from the tray is fine: the containers come back
when it starts.

### Cap Docker's own logs

Django's file log rotates at 5 MB, but Docker keeps every container's console output in a file
that grows without limit, which slowly fills the disk on a server that runs for months. In
Docker Desktop → Settings → **Docker Engine**, add these two keys to the JSON that's already
there (don't replace the rest), then Apply & restart:

```json
"log-driver": "json-file",
"log-opts": { "max-size": "10m", "max-file": "3" }
```

Existing containers keep their old settings until they're recreated:

```bash
docker compose --profile public up -d --force-recreate
```

## 4. Power and network

- **BIOS, worth it:** look for "Restore on AC power loss" / "AC recovery" / "Power on after
  power loss" and set it to **Power On**. Then the PC starts by itself when power returns. (It
  still needs §2 to get signed in.)
- **A small UPS, optional:** rides out short cuts and flickers. A laptop's battery does the same
  if it stays plugged in.
- **Prefer Ethernet.** If you're on Wi-Fi, check after a day that the tunnel never went Down in
  the Cloudflare dashboard.
- **Network adapter power saving:** Device Manager → Network adapters → your adapter →
  Properties → Power Management → untick **"Allow the computer to turn off this device to save
  power"**.

## 5. Uptime monitor

The monitor requests a public URL from outside every few minutes and alerts you when it stops
answering. Then an outage shows up as an email or push alert, not as a failed dictation.

**What to check:** `https://myfilaments.dev/.well-known/oauth-protected-resource/mcp`

It's public, needs no login, and is answered by the MCP server itself, so a `200` means the
tunnel, the edge and the MCP server are all up. A good answer looks like:

```json
{"resource":"https://myfilaments.dev/mcp","authorization_servers":["https://myfilaments.dev"],"scopes_supported":["notes"],...}
```

Don't monitor `/mcp` (it answers 401 without a token, by design) or `/api/health` (not public,
answers 404 through the tunnel). The check doesn't cover the database. The nightly backup's
healthcheck ping (`docs/backups.md`) covers that.

**Set it up** with any HTTP uptime service. UptimeRobot's free plan works:

| Setting | Value |
|---|---|
| Type | HTTP(s), or Keyword with keyword `myfilaments.dev/mcp` |
| URL | the URL above |
| Interval | 5 minutes |
| Alert when | not 200 (or keyword missing), after 2 failed checks |
| Alert to | email, plus the app's push notifications if you want them on the phone |

Don't use healthchecks.io for this. It waits for *you* to ping it, which suits the backup task
but can't check a URL from outside.

**Test that it alerts:**

```bash
docker compose --profile public stop cloudflared      # wait for the alert (~10 min)
docker compose --profile public up -d                 # wait for the "up" message
```

## 6. Restart test

Save your work, then in PowerShell:

```powershell
Restart-Computer
```

If you use auto sign-in, don't touch the PC. Otherwise sign in and lock it. Wait five minutes,
then check from another device:

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://myfilaments.dev/.well-known/oauth-protected-resource/mcp   # 200
```

On the PC:

```bash
docker compose --profile public ps     # db, web, mcp, edge, cloudflared: all running, the first three (healthy)
```

```powershell
Get-ScheduledTask -TaskName "Filaments backup" | Select-Object TaskName, State   # Ready
```

In the Cloudflare dashboard (Zero Trust → Networks → Tunnels) the tunnel shows **Healthy**.
Finally, on the phone, ask Claude to "search my notes for anything from today". An answer
(even "no notes") means the whole path works, including sign-in.

## When something goes wrong

| Symptom | Look at |
|---|---|
| Monitor alerts, PC unreachable | Power, network, whether it's at the sign-in screen after a restart (§2) |
| Monitor alerts, PC is on and signed in | Is Docker Desktop running? `docker compose --profile public ps`; `docker compose logs --tail 50 cloudflared edge mcp` |
| Containers not running after a restart | The stack was stopped with `down`/`stop` before: `docker compose --profile public up -d` |
| PC slept anyway | `powercfg /lastwake`, `powercfg /query SCHEME_CURRENT SUB_SLEEP`; a Windows feature update can reset power settings, so re-run §1 |
| Backup missed a night | Task Scheduler → "Filaments backup" → Last Run Result; was the session signed in? (`docs/backups.md`) |
| Disk filling up | `docker system df`; the size of `logs/` and `backups/`; the log cap in §3. (`logs/backup.log` isn't rotated but grows only a few lines a night; it's safe to empty.) |
