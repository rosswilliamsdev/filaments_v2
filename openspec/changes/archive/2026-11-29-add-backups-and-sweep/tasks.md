## 1. Soft-delete sweep

- [x] 1.1 Add `purge_deleted_filaments(*, now=None, days=30, dry_run=False) -> int` to `backend/filaments/services.py`: strict cutoff, `all_objects`, one transaction, tags untouched
- [x] 1.2 Add the `purge_deleted_filaments` management command (`--dry-run`; prints "Purged N filament(s)" / "Would purge N filament(s)")
- [x] 1.3 pytest-django tests: 31 days purged with its tag link removed and the tag kept; 29 days and exactly-30-day boundary kept; active filaments untouched; dry run changes nothing; nothing to purge; running twice is safe

## 2. Backup script

- [x] 2.1 Add `ops/backup.sh`: `cd` to repo root, literal `env_get` reader for `.env`, config checks (remote, recipient, `BACKUP_KEEP_DAYS` > 30)
- [x] 2.2 Dump with `docker compose exec -T db pg_dump -Fc` into a 700 temp dir, verify with `pg_restore --list`, encrypt with `age -r`, `trap` cleanup of plaintext on every exit
- [x] 2.3 Upload with `rclone copyto`, size check against `rclone lsl`, then prune remote (`--min-age`, `filaments-*.dump.age` only) and local (`find -mtime`)
- [x] 2.4 Log every run to `logs/backup.log`; optional `BACKUP_HEALTHCHECK_URL` success/`/fail` pings that never change the exit code
- [x] 2.5 Add `backups/` to `.gitignore`; add `BACKUP_RCLONE_REMOTE`, `BACKUP_AGE_RECIPIENT`, `BACKUP_KEEP_DAYS`, `BACKUP_LOCAL_KEEP_DAYS`, `BACKUP_HEALTHCHECK_URL` to `.env.example` with comments

## 3. Restore script and cron

- [x] 3.1 Add `ops/restore.sh -i <identity> [name] [--keep]`: fetch newest or named backup, decrypt (fail before any container on a wrong key), restore into a throwaway `postgres:17`, print filament / soft-deleted / tag counts, remove the container
- [x] 3.2 Add `--into-compose-db` real recovery: typed confirmation, stop `web` and `mcp`, `pg_restore --clean --if-exists`, start them again
- [x] 3.3 Add `ops/filaments.cron`: nightly `ops/backup.sh && docker compose exec -T web python manage.py purge_deleted_filaments`, with output appended to the log
  - Changed in review (5.4): the cron line is now `ops/backup.sh --purge`, so the purge is logged with a timestamp and a failing purge reaches the healthcheck.

## 4. Verify on the Mac

- [x] 4.1 `bash -n` both scripts (and `shellcheck` if installed)
  - Both pass `bash -n` under macOS bash 3.2 and `shellcheck` (installed with Homebrew, along with rclone and age).
- [x] 4.2 Run `ops/backup.sh` against a temporary rclone local-path remote and a throwaway age key: file uploaded, no plaintext left, log line written; then with `db` stopped → non-zero, nothing uploaded; then `BACKUP_KEEP_DAYS=30` → refused; record results
  - Result (2026-11-23), dev stack on the Mac, remote = a scratch folder:
    - A successful run uploaded a 74,798-byte `.dump.age` at the same size and logged `ok`. No `filaments.dump` was left in the temp dir and no `.partial` file in `backups/`.
    - Retention: a 53-day-old remote backup was pruned and a 13-day-old one kept, and `notes.txt` (also 53 days old) was left alone. Locally, a 22-day-old copy was pruned.
    - Each of these exited 1 with the reason logged: `BACKUP_KEEP_DAYS=30`, an empty recipient, the db unreachable (simulated with another `COMPOSE_PROJECT_NAME`; nothing uploaded), and a bad remote (local copy kept, nothing pruned).
    - Healthcheck against a local listener: `GET /ping` on success, `GET /ping/fail` on failure. An unreachable ping URL was logged as "ignored" and the exit stayed 0.
  - Found and fixed: two runs within one second got the same file name, and the second overwrote the first. The script now refuses to overwrite an existing name. Also added `umask 077`.
- [x] 4.3 Restore drill with `ops/restore.sh`: counts match the live database; wrong key → "could not decrypt", no container; record results
  - Result (2026-11-23):
    - The live dev db has 4 filaments (4 soft-deleted) and 3 tags. Restoring the newest backup from the remote printed `Restored filaments-20261123T162046Z: 4 filaments (4 soft-deleted), 3 tags`, took about 2 s, and left no containers behind.
    - A wrong key gave "could not decrypt … (wrong key?)", exit 1, and no container was created. A local file with `--keep` left the container running for inspection.
    - `--into-compose-db` was tested against a throwaway Compose project (`COMPOSE_PROJECT_NAME=filaments-drill`, port 5499), never the dev db. A wrong confirmation aborted. Restoring into the empty db, then again over the restored data (`--clean`), gave matching counts both times.
    - That throwaway project had no `web` or `mcp` running, so the stop/start-of-services part is untested; it gets exercised on the laptop in 5.5.
  - Found and fixed: `docker compose exec` read stdin, so it swallowed the typed confirmation and the script exited silently. It now reads from `/dev/null`.

## 5. Docs and checks

- [x] 5.1 Write `docs/backups.md`: rclone and age setup, where the private key lives, cron install, the restore drill, real recovery, reading `backup.log`, optional healthcheck
- [x] 5.2 Remove the backup Deferred Decision from `docs/backend-planning-doc.md`; update roadmap step 10, PRD risk #3 (resolved after the laptop restore drill), CLAUDE.md status and Commands
  - PRD risk #3 stays **Open** until 5.5. The `roadmap.md` links in CLAUDE.md and the README now point to `docs/roadmap.md`, where the file was moved (outside this change).
- [x] 5.3 Run `uv run --env-file .env pytest` and `uv run ruff check . && uv run ruff format .`
  - 312 passed; ruff clean.
- [x] 5.4 Run one round of `/code-review` and fix verified findings (per CLAUDE.md)
  - Result (2026-11-28): 9 findings, all real, all fixed and checked by drills (scratch remote, throwaway key, throwaway Compose project `filaments-drill` on port 5499):
    - `--into-compose-db` wasn't atomic and kept tables from newer migrations → now one `psql --single-transaction` that empties the schema and replays the dump. Drills: empty db, extra newer table removed (and its `django_migrations` row), SQL error mid-replay rolled back. The first version piped `pg_restore` into `psql`, and a truncated dump wiped the db (psql committed the half it got); the SQL is now produced in full first, and a truncated dump leaves the db unchanged.
    - Ctrl-C or a failure left `web`/`mcp` stopped → restarted from the exit trap (not drilled: the throwaway project has no `web`; exercised on the laptop in 5.5).
    - Steps outside `|| fail` exited without a log line → exit trap logs `FAILED: unexpected error (exit N)`; drilled with a failing `mv`.
    - Purge chained in cron was invisible to the healthcheck and untimestamped → `ops/backup.sh --purge`; drilled ok and with `web` stopped.
    - Runbook wrote the private key to a world-readable `/tmp` file and used `pbpaste` on Linux → `mktemp` + `cat`.
    - `find -mtime +7` kept local copies a day too long → `-mmin`.
    - Google Drive moved pruned backups to the trash → `--drive-use-trash=false` (checked that other backends accept it).
    - `env_get` kept single quotes → strips matching single or double quotes, as Compose does (checked on bash 3.2).
  - An earlier run of the review pointed at the wrong commit range and reported six step-9 spec findings; they're outside this change and not fixed here.
- [ ] 5.5 With you on the laptop: install rclone and age, configure the remote, first manual backup, install cron; next day, restore last night's backup on the Mac and record the result
