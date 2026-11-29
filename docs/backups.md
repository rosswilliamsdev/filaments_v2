# Backups: setup, checking, and getting your notes back

Every night at 03:00 the server backs up the whole database. It encrypts the backup, copies it
to your cloud drive, and then permanently removes filaments deleted more than 30 days ago.
This page covers the one-time setup, how to tell whether backups are working, and how to
restore. The code is in `ops/`. For a click-by-click Google Drive checklist, see
[backup-setup.md](../backup-setup.md).

The server is a Windows 11 PC running Docker Desktop. The scripts in `ops/` are bash, so they
run in the PC's WSL Ubuntu, and Windows Task Scheduler starts them. They also run unchanged on
a Linux host with cron (`ops/filaments.cron`) or on macOS.

```
 server, 03:00  Task Scheduler ─▶ wsl ─▶ ops/backup.sh ─▶ pg_dump ─▶ check ─▶ age (public key) ─▶ backups/  (7 days)
                                                                                     └─ rclone ─▶ cloud drive (35 days)
                                 └─ --purge, only if that worked: purge_deleted_filaments  (deleted > 30 days ago)

 drill   ops/restore.sh -i key.txt ──▶ newest backup ─▶ decrypt ─▶ throwaway Postgres ─▶ counts
```

**How the encryption works:** backups are encrypted to an age *public* key. The server keeps
only that public key, so it can make backups but can't read them. Reading one needs the
*private* key, which lives in your password manager. If you lose the private key, every
backup is unreadable. Store it before you do anything else.

## 1. One-time setup

All of this runs in **Ubuntu** (WSL) on the server, in the repo folder
(`cd /mnt/c/Users/info/code/filaments_v2`), unless it says PowerShell.

### Docker from Ubuntu

In Docker Desktop: Settings → Resources → **WSL integration** → turn on Ubuntu → Apply &
restart. Also check Settings → General → **Start Docker Desktop when you sign in**. Then
`docker compose ps` in Ubuntu lists the services.

The scripts need Unix line endings. `.gitattributes` keeps `*.sh` and `*.cron` as LF even on a
Windows checkout; a `$'\r': command not found` error means a checkout predates it (fix:
`Remove-Item ops\*.sh, ops\filaments.cron; git checkout -- ops` in PowerShell).

### Make the key pair

```bash
sudo apt install -y age rclone
age-keygen -o /tmp/filaments-backup-key.txt
cat /tmp/filaments-backup-key.txt
```

Save the **whole contents** in your password manager, as a secure note named "Filaments backup
key". Copy the `# public key: age1…` value, then **delete the file**:

```bash
rm /tmp/filaments-backup-key.txt
```

### Cloud drive and `.env`

```bash
rclone config          # n (new remote) → name it e.g. gdrive → pick your drive → follow the sign-in
rclone mkdir gdrive:filaments-backups
rclone lsd gdrive:     # filaments-backups is listed
```

For Google Drive, Dropbox or OneDrive, answer **y** to "Use web browser to automatically
authenticate?". If no tab opens, paste the `http://127.0.0.1:53682/auth?…` link rclone prints
into a Windows browser (WSL forwards localhost). On a host with no browser, answer **n**: run
the `rclone authorize "…"` command it prints on a computer that has one, and paste the token
back.

Add to `.env`:

```bash
BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
BACKUP_AGE_RECIPIENT=age1…
BACKUP_KEEP_DAYS=35
BACKUP_LOCAL_KEEP_DAYS=7
BACKUP_HEALTHCHECK_URL=
```

`BACKUP_AGE_RECIPIENT` is the public key from above. `BACKUP_KEEP_DAYS` must be more than 30.
`BACKUP_HEALTHCHECK_URL` is optional (see §3). No trailing `# comments` on these lines: the
scripts read `.env` literally, so a comment becomes part of the value.

Run one backup by hand (without `--purge`, which only the nightly task passes):

```bash
ops/backup.sh && tail -n 1 logs/backup.log      # … backup: ok filaments-…dump.age 74798 bytes
rclone lsl gdrive:filaments-backups              # the same file, the same size
```

### Schedule it

Cron inside WSL runs only while Ubuntu is running, so it would miss nights. Use Task Scheduler
instead. In **PowerShell**:

```powershell
$action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-d Ubuntu --cd /mnt/c/Users/info/code/filaments_v2 -- bash -c 'ops/backup.sh --purge >>logs/backup.log 2>&1'"
$trigger = New-ScheduledTaskTrigger -Daily -At 3am
$settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable
Register-ScheduledTask -TaskName "Filaments backup" -Action $action -Trigger $trigger -Settings $settings
Start-ScheduledTask -TaskName "Filaments backup"   # test now; then tail -n 2 logs/backup.log in Ubuntu
```

The task uses Windows local time. It runs while you're signed in (Docker Desktop needs that
too), wakes the PC from sleep, and runs a missed night as soon as the PC is back. To change or
remove it: `taskschd.msc`, or `Unregister-ScheduledTask -TaskName "Filaments backup"`.

On a Linux host, use cron instead: replace `REPO` in `ops/filaments.cron` with the checkout's
absolute path, then `(crontab -l 2>/dev/null; cat ops/filaments.cron) | crontab -`.

Either way the nightly job runs `ops/backup.sh --purge`. The purge runs inside the backup
script, after a verified upload and before the healthcheck ping, so a failing purge shows up
as a failed night.

Old backups are deleted for real, not moved to the cloud drive's trash, so 35 days of
retention is 35 days of storage.

## 2. Check that it really works: the restore drill

Do this once after setup, and again every few months. It needs Docker, age, rclone with the
same remote, and the private key. On the server, in Ubuntu:

```bash
KEY=$(mktemp)                      # private to you (mode 600)
cat > "$KEY"                       # paste the secure note's contents, then Ctrl-D
ops/restore.sh -i "$KEY"
rm "$KEY"
```

The private key sits on the server only until `rm`. To keep it off the server entirely, run
the drill on another computer instead: a checkout of the repo, `rclone config` with the same
remote name, and `BACKUP_RCLONE_REMOTE` in its `.env` (`pbpaste > "$KEY"` on a Mac).

The drill downloads the newest backup, decrypts it, and restores it into a temporary Postgres
container (never your real database). It then prints e.g.:

```
Restored filaments-20261124T090000Z: 142 filaments (3 soft-deleted), 37 tags
```

The numbers should be close to what you have: `list_tags` in Claude, or on the server
`docker compose exec web python manage.py shell -c "from filaments.models import Filament; print(Filament.all_objects.count())"`.
The temporary container is removed afterwards. Add `--keep` to look around inside it first.
Pass a backup name to restore an older one:
`ops/restore.sh -i key.txt filaments-20261110T090000Z.dump.age` (`rclone lsf gdrive:filaments-backups` lists them).

## 3. Noticing failures

- `logs/backup.log` on the server gets a line every night: `ok …` or `FAILED: <reason>`.
  The purge result (`Purged N filaments`) follows each successful backup. A failing purge
  is logged as `FAILED: backup ok, but the purge failed: …` and counts as a failed night.
- The server has no email, so a failing backup is silent unless you look. To be told
  instead, create a free check at **healthchecks.io** (period 1 day, grace 2 hours), put its
  ping URL in `BACKUP_HEALTHCHECK_URL`, and it emails you when a night fails *or* never runs
  (e.g. the PC was off or signed out). This is optional.

Common failures:

| `FAILED:` says | Fix |
|---|---|
| `pg_dump failed (is the db service up?)` | Docker Desktop not running, or Ubuntu's WSL integration is off; `docker compose up -d` |
| `upload failed …` | Network down, or the cloud sign-in expired: `rclone config reconnect gdrive:`. The encrypted copy is kept in `backups/`, so copy it up later with `rclone copy backups/ gdrive:filaments-backups` |
| `BACKUP_… is not set` | `.env` on the server |

No new line at all after a night: the task didn't run. Check its Last Run Result in
`taskschd.msc`, and that you were signed in.

When a backup fails, the purge is skipped that night, so nothing is deleted permanently
without a fresh backup.

## 4. Getting your notes back for real

**A note you deleted by mistake:** you have 30 days to restore it from the database, and
about 35 more in backups. Run the drill with `--keep`, find the note in the throwaway
container (`docker exec -it filaments-restore-… psql -U filaments`, then
`SELECT title, body FROM filaments_filament WHERE title ILIKE '%…%';`), and have Claude
re-create it.

**The whole database (dead PC, broken disk):** on the replacement machine, set up the
repo and `.env` (see `docs/remote-access.md`) and §1's tools, then:

```bash
docker compose up -d db
KEY=$(mktemp)                      # private to you (mode 600)
cat > "$KEY"                       # paste the secure note's contents, then Ctrl-D
ops/restore.sh -i "$KEY" --into-compose-db   # type the database name to confirm
rm "$KEY"
docker compose --profile public up -d --build
```

`--into-compose-db` stops `web` and `mcp` while it replaces everything in the Compose
database, then starts them again (also if the restore fails or you press Ctrl-C). The
replacement is one transaction: the database is emptied and refilled from the backup, and
if anything goes wrong (a damaged backup, a SQL error) nothing changes. Your account and Claude's OAuth client come back with the
data, so the claude.ai connector keeps working, but Claude may need to sign in again.

## Manual purge

```bash
docker compose exec web python manage.py purge_deleted_filaments --dry-run   # Would purge N filaments
docker compose exec web python manage.py purge_deleted_filaments
```
