## Why

Every note lives in one Postgres volume on one laptop (PRD risk #3). A dead disk, theft or a bad `docker compose down -v` would lose all of it. Soft-deleted filaments also pile up forever, because nothing purges them yet. This change has to land before the step 11 week of real daily use puts notes you care about into the database. Phase: **Phase 1 (voice capture)**, roadmap step 10.

## What Changes

- **Deferred decision settled: backups go to a personal cloud drive through rclone, encrypted with age** (decided 2026-11-23). Each dump is encrypted on the laptop to an age *public* key. The private key is kept off the laptop (password manager), so neither the laptop nor the cloud provider can read old backups.
- **Nightly backup script** (`ops/backup.sh`, run by host cron on the laptop):
  - Takes a `pg_dump` of the `db` service in custom format, then checks the dump with `pg_restore --list`.
  - Encrypts it with `age` to `filaments-<UTC timestamp>.dump.age`, keeps it locally in `backups/` (gitignored) and uploads it with `rclone` to the configured remote.
  - Prunes copies past their retention, locally and remotely.
  - Exits non-zero, with the reason in `logs/backup.log`, if any step fails. Never uploads an unverified or unencrypted dump.
- **Restore script** (`ops/restore.sh`):
  - Fetches a chosen or the newest backup and decrypts it with the age identity.
  - Restores it into a **throwaway** Postgres container (never the live `db`) and prints the counts of filaments, soft-deleted filaments and tags, so a restore can be tested and seen to work.
  - With an explicit flag, restores into a named target database instead, for real recovery.
- **Soft-delete sweep:** a `purge_deleted_filaments` management command. It hard-deletes filaments whose `deleted_at` is more than 30 days old, removing their tag links with them. It leaves tags in place, even unused ones, matching step 5. It takes `--dry-run` and reports how many it removed. The logic lives in `filaments/services.py`. Host cron runs the command nightly, *after* the backup, so each purged note is still in the backups for the retention window.
- **Cron entries** in `ops/filaments.cron` (template to install on the laptop).
- **Docs:** a `docs/backups.md` runbook covering one-time rclone and age setup, the cron install, a restore drill and real recovery. This change also removes the "Backup destination and restore test" Deferred Decision from the backend planning doc, marks PRD risk #3 resolved once a restore test passes, and updates the CLAUDE.md Commands section and status.

## Capabilities

### New Capabilities
- `backups`: nightly encrypted off-laptop backups, retention, failure reporting, and the tested restore path.

### Modified Capabilities
- `filament-storage`: adds the requirement that soft-deleted filaments are permanently removed after 30 days. Only the "soft delete" half was specified so far; the purge was only in the domain rules.

## Impact

- **Code:**
  - New `backend/filaments/management/commands/purge_deleted_filaments.py`.
  - A purge function in `backend/filaments/services.py`.
  - New `ops/backup.sh`, `ops/restore.sh`, `ops/filaments.cron`.
  - Add `backups/` to `.gitignore`.
- **API / MCP:** none. No routes, schemas or tools change, and nothing new is reachable through the edge.
- **Tests:** pytest-django tests for the purge (30-day boundary, active and recent deletions untouched, tag links removed, tags kept, dry run). The scripts are checked by running them for real: a backup on the Mac, then a restore drill into a throwaway container.
- **Config (new `.env` keys, added to `.env.example`):**
  - `BACKUP_RCLONE_REMOTE`, e.g. `gdrive:filaments-backups`.
  - `BACKUP_AGE_RECIPIENT`, the public key. Not secret.
  - `BACKUP_KEEP_DAYS` (default 35) and `BACKUP_LOCAL_KEEP_DAYS` (default 7).
  - Optional `BACKUP_HEALTHCHECK_URL`.
- **Host dependencies (laptop and restore machine, not Python or Docker images):** `rclone`, `age`.
- **Manual steps (yours):**
  - Generate the age key pair and store the private key in your password manager.
  - Run `rclone config` for your cloud drive on the laptop.
  - Install the cron file.
  - Run the restore drill on a machine that has the private key.

## Conflicts with the planning docs

- None. CLAUDE.md lists "S3" as a non-goal. A cloud *drive* through rclone is not app object storage, so this choice stays clear of that rule.
- The PRD says the sweep runs on "a system cron job on the laptop". This change keeps that, using `docker compose exec` from host cron rather than a cron container.

## Open questions

- **Failure alerting:** cron on the laptop has no working mail, so a failing backup could go unnoticed. The proposal adds an *optional* `BACKUP_HEALTHCHECK_URL` dead-man's-switch ping (e.g. a free healthchecks.io check that emails you if a night is missed). That uses one more external service. Leave it unset if you'd rather check `logs/backup.log` yourself.
- **Which cloud drive** (Google Drive, Dropbox, OneDrive, …) is your choice. It's only rclone config and doesn't change any code.
