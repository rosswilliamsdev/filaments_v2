# Backups: setup, checking, and getting your notes back

Every night at 03:00 the laptop backs up the whole database. It encrypts the backup, copies it
to your cloud drive, and then permanently removes filaments deleted more than 30 days ago.
This page covers the one-time setup (about 15 minutes), how to tell whether backups are
working, and how to restore. The code is in `ops/`.

```
 laptop, 03:00 ── ops/backup.sh ──▶ pg_dump ─▶ check ─▶ age (public key) ─▶ backups/  (7 days)
                                                                   └─ rclone ─▶ cloud drive (35 days)
               └─ --purge, only if that worked: purge_deleted_filaments  (deleted > 30 days ago)

 Mac ── ops/restore.sh -i key.txt ──▶ newest backup ─▶ decrypt ─▶ throwaway Postgres ─▶ counts
```

**How the encryption works:** backups are encrypted to an age *public* key. The laptop holds
only that public key, so it can make backups but can't read them. Reading one needs the
*private* key, which lives in your password manager. If you lose the private key, every
backup is unreadable. Store it before you do anything else.

## 1. One-time setup

### On the Mac: make the key pair

```bash
brew install age rclone
age-keygen -o filaments-backup-key.txt
```

Open `filaments-backup-key.txt` and save its **whole contents** in your password manager, as
a secure note named "Filaments backup key". Then copy the `# public key: age1…` value and
**delete the file**:

```bash
rm filaments-backup-key.txt
```

### On the laptop: tools, cloud drive, `.env`

```bash
sudo apt install age rclone
rclone config          # n (new remote) → name it e.g. gdrive → pick your drive → follow the sign-in
rclone mkdir gdrive:filaments-backups
rclone lsd gdrive:     # filaments-backups is listed
```

The laptop has no browser, so for Google Drive, Dropbox or OneDrive answer **n** to "Use web
browser to automatically authenticate?". rclone then prints an `rclone authorize "…"`
command. Run that on the Mac, sign in there, and paste the token it prints back into the
laptop.

Add to the laptop's `.env`:

```bash
BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
BACKUP_AGE_RECIPIENT=age1…          # the public key from above
BACKUP_KEEP_DAYS=35                 # must be more than 30
BACKUP_LOCAL_KEEP_DAYS=7
BACKUP_HEALTHCHECK_URL=             # optional, see §3
```

Run one backup by hand (without `--purge`, which only the nightly cron passes):

```bash
ops/backup.sh && tail -n 1 logs/backup.log      # … backup: ok filaments-…dump.age 74798 bytes
rclone lsl gdrive:filaments-backups              # the same file, the same size
```

### On the laptop: schedule it

Edit `ops/filaments.cron`, replacing `REPO` with the checkout's absolute path (e.g.
`/home/you/filaments_v2`). Then add it to your crontab without removing anything already
there:

```bash
(crontab -l 2>/dev/null; cat ops/filaments.cron) | crontab -
crontab -l
```

Cron uses the laptop's local time (`timedatectl` shows it). The cron line runs
`ops/backup.sh --purge`: the purge runs inside the backup script, after a verified upload
and before the healthcheck ping, so a failing purge shows up as a failed night.

Old backups are deleted for real, not moved to the cloud drive's trash, so 35 days of
retention is 35 days of storage.

## 2. Check that it really works: the restore drill

Do this once after setup, and again every few months. **On the Mac** (the machine where you
can get at the private key):

```bash
cd ~/path/to/filaments_v2
rclone config          # the same cloud drive remote, named the same as on the laptop
# .env on the Mac: BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
KEY=$(mktemp)                      # private to you (mode 600)
pbpaste > "$KEY"                   # after copying the secure note's contents
ops/restore.sh -i "$KEY"
rm "$KEY"
```

The drill downloads the newest backup, decrypts it, and restores it into a temporary Postgres
container (never your real database). It then prints e.g.:

```
Restored filaments-20261124T090000Z: 142 filaments (3 soft-deleted), 37 tags
```

The numbers should be close to what you have: `list_tags` in Claude, or on the laptop
`docker compose exec web python manage.py shell -c "from filaments.models import Filament; print(Filament.all_objects.count())"`.
The temporary container is removed afterwards. Add `--keep` to look around inside it first.
Pass a backup name to restore an older one:
`ops/restore.sh -i key.txt filaments-20261110T090000Z.dump.age` (`rclone lsf gdrive:filaments-backups` lists them).

## 3. Noticing failures

- `logs/backup.log` on the laptop gets a line every night: `ok …` or `FAILED: <reason>`.
  The purge result (`Purged N filaments`) follows each successful backup. A failing purge
  is logged as `FAILED: backup ok, but the purge failed: …` and counts as a failed night.
- The laptop has no email, so a failing backup is silent unless you look. To be told
  instead, create a free check at **healthchecks.io** (period 1 day, grace 2 hours), put its
  ping URL in `BACKUP_HEALTHCHECK_URL`, and it emails you when a night fails *or* never runs
  (e.g. the laptop was off). This is optional.

Common failures:

| `FAILED:` says | Fix |
|---|---|
| `pg_dump failed (is the db service up?)` | `docker compose up -d`; check that the laptop rebooted cleanly |
| `upload failed …` | Network down, or the cloud sign-in expired: `rclone config reconnect gdrive:`. The encrypted copy is kept in `backups/`, so copy it up later with `rclone copy backups/ gdrive:filaments-backups` |
| `BACKUP_… is not set` | `.env` on the laptop |

When a backup fails, the purge is skipped that night, so nothing is deleted permanently
without a fresh backup.

## 4. Getting your notes back for real

**A note you deleted by mistake:** you have 30 days to restore it from the database, and
about 35 more in backups. Run the drill with `--keep`, find the note in the throwaway
container (`docker exec -it filaments-restore-… psql -U filaments`, then
`SELECT title, body FROM filaments_filament WHERE title ILIKE '%…%';`), and have Claude
re-create it.

**The whole database (dead laptop, broken disk):** on the replacement machine, set up the
repo and `.env` (see `docs/remote-access.md`), then:

```bash
docker compose up -d db
KEY=$(mktemp)                      # private to you (mode 600)
cat > "$KEY"                       # paste the secure note's contents, then Ctrl-D (pbpaste > "$KEY" on a Mac)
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
