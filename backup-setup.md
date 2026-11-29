# Backup setup: Google Drive

A step-by-step checklist for turning on nightly encrypted backups to Google Drive. It takes
about 20 minutes, all on the **server**: the Windows PC that runs Docker Desktop and the
Filaments containers. The backup scripts are Linux shell scripts, so they run in the PC's
**Ubuntu** (WSL), and Windows Task Scheduler starts them each night. For how backups work,
recovery and troubleshooting, see [docs/backups.md](docs/backups.md).

## 0. Let Ubuntu talk to Docker

The scripts run `docker compose` from Ubuntu, which works only once Docker Desktop shares
itself with Ubuntu:

1. Open Docker Desktop → **Settings** → **Resources** → **WSL integration**.
2. Turn on **Ubuntu**, then click **Apply & restart**.
3. While you're in Settings → **General**, check that **Start Docker Desktop when you sign
   in** is on, so the containers come back after a reboot.

Then open **Ubuntu** from the Start menu and go to the project. Ubuntu sees the C: drive under
`/mnt/c`:

```bash
cd /mnt/c/Users/info/code/filaments_v2
docker compose ps          # lists db, web, mcp, edge, cloudflared
```

If it says `permission denied … docker.sock`, the Ubuntu window was opened before the
integration was turned on. Close it and open a new one.

Every `bash` block below runs in this Ubuntu window, in this folder.

## 1. Make the encryption key

```bash
sudo apt update && sudo apt install -y age rclone
age-keygen -o /tmp/filaments-backup-key.txt
cat /tmp/filaments-backup-key.txt
```

The output has three lines. The one starting `# public key: age1…` holds your **public
key**. Copy the `age1…` part somewhere for step 3.

Select **all three lines** (in Windows Terminal, select and press Ctrl+Shift+C) and save them
in your password manager as a secure note named "Filaments backup key". Then delete the file:

```bash
rm /tmp/filaments-backup-key.txt
```

The private key is the only way to read your backups. If you lose it, every backup is
unreadable, so check that the note saved before going on. Once the file is deleted, the server
holds only the public key.

## 2. Connect rclone to Google Drive

```bash
rclone config
```

rclone asks one question at a time. Type the answer and press Enter:

1. `No remotes found, make a new one?` or `e/n/d/r/c/s/q>`: type **`n`**
2. `name>`: type **`gdrive`**
3. `Storage>` (after a long list): type **`drive`**
4. `client_id>`: press **Enter** (leave blank)
5. `client_secret>`: press **Enter**
6. `scope>` (a short numbered list): type **`drive.file`** (rclone can see only files it
   created, not the rest of your Drive)
7. `service_account_file>`: press **Enter**
8. `Edit advanced config?`: type **`n`**
9. `Use auto config?` (older versions: `Use web browser to automatically authenticate rclone
   with remote?`): type **`y`**
10. rclone prints a link starting `http://127.0.0.1:53682/auth?…`. If no browser tab opens by
    itself, copy that link into Chrome or Edge on Windows. Sign in to Google and click Allow.
    The page then says "Success" and rclone carries on.
11. `Configure this as a Shared Drive (Team Drive)?`: type **`n`**
12. `Keep this "gdrive" remote?`: type **`y`**
13. Back at the menu: type **`q`** to quit.

rclone's wording varies a little between versions; the answers are the same.

### Check it worked

```bash
rclone mkdir gdrive:filaments-backups
rclone lsd gdrive:          # a line ending in filaments-backups means step 2 is done
```

## 3. Add settings to `.env`

Add these lines to the repo's `.env`. You can edit it in VS Code on Windows, since it's the
same file:

```bash
BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
BACKUP_AGE_RECIPIENT=age1…
BACKUP_KEEP_DAYS=35
BACKUP_LOCAL_KEEP_DAYS=7
BACKUP_HEALTHCHECK_URL=
```

Replace `age1…` with the public key from step 1. Leave `BACKUP_HEALTHCHECK_URL` empty unless
you set up the optional check at the end of this guide. Don't add `# comments` at the end of
these lines: the scripts read `.env` literally, so a comment becomes part of the value.

## 4. Run one backup by hand

In Ubuntu:

```bash
ops/backup.sh && tail -n 1 logs/backup.log   # … backup: ok filaments-…dump.age NNNN bytes
rclone lsl gdrive:filaments-backups           # same file, same size
```

The file also shows up in Google Drive's web view, in the `filaments-backups` folder. It's
encrypted, so Google can't read it.

If it fails with `$'\r': command not found`, the scripts were checked out with Windows line
endings. The repo's `.gitattributes` prevents this, but an older checkout can still have them.
Fix it by running this in PowerShell in the repo, which checks the scripts out again:
`Remove-Item ops\*.sh, ops\filaments.cron; git checkout -- ops`.

## 5. Schedule it nightly

Cron inside Ubuntu runs only while Ubuntu is running, so it would miss nights. Windows Task
Scheduler starts Ubuntu when needed. Run this in **PowerShell** (not Ubuntu):

```powershell
$action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-d Ubuntu --cd /mnt/c/Users/info/code/filaments_v2 -- bash -c 'ops/backup.sh --purge >>logs/backup.log 2>&1'"
$trigger = New-ScheduledTaskTrigger -Daily -At 3am
$settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable
Register-ScheduledTask -TaskName "Filaments backup" -Action $action -Trigger $trigger -Settings $settings
```

- `-WakeToRun` wakes the PC from sleep for the backup.
- `-StartWhenAvailable` runs a missed backup as soon as the PC is back on.
- The task runs while you're signed in to Windows, as Docker Desktop does too. Lock the PC
  when you leave it; don't sign out.
- `--purge` also permanently deletes notes soft-deleted more than 30 days ago, but only after
  a good backup.

Test it now instead of waiting for 03:00:

```powershell
Start-ScheduledTask -TaskName "Filaments backup"
```

Wait a minute, then run `tail -n 2 logs/backup.log` in Ubuntu. You should see a new `ok` line
followed by `Purged N filaments`.

## 6. The next day: prove you can restore

In Ubuntu:

```bash
KEY=$(mktemp)
cat > "$KEY"         # paste the secure note's three lines, press Enter, then Ctrl-D
ops/restore.sh -i "$KEY"
rm "$KEY"
```

This restores last night's backup into a throwaway container and never touches your real
database. You should see something like
`Restored filaments-2026…: 9 filaments (0 soft-deleted), 31 tags`. The numbers should match
what's in your store. Once they do, backups are proven, task 5.5 of step 10 is done, and PRD
risk #3 is closed.

The private key is on the server only for this minute, and `rm` deletes it. You can also do
the drill on another computer with Docker, age and rclone (the same `gdrive` remote, and
`BACKUP_RCLONE_REMOTE` in that checkout's `.env`).

## Optional: get an email if a night fails

The server can't email you, so a failing backup stays silent unless you check
`logs/backup.log`. A free check at healthchecks.io (period 1 day, grace 2 hours) fixes that.
Put its ping URL in `BACKUP_HEALTHCHECK_URL`, and it emails you when a backup fails _or_ never
runs, for example when the PC is off.

## Why it's set up this way

- **`drive.file` scope:** the server is reachable from the internet through the tunnel. With
  the full `drive` scope, anyone who got into the server would get your whole Google Drive
  through rclone's saved token. With `drive.file`, they'd only reach the encrypted backups.
- **Split key pair:** the server keeps only the _public_ key, so it can make backups but never
  read them. Even with the server and your Drive both compromised, the notes stay sealed
  without the private key in your password manager.
- **Task Scheduler, not cron:** WSL's Ubuntu stops when nothing is using it, so cron inside it
  would miss nights. Task Scheduler starts Ubuntu for the backup and catches up after the PC
  was off.
