## Context

After step 9, the laptop runs `db`, `web`, `mcp`, `edge` and `cloudflared` under Docker Compose. All data is in the `pgdata` volume. `Filament.deleted_at` is set by soft delete. `Filament.all_objects` sees every row, while the default manager hides soft-deleted ones. Nothing purges them yet. The PRD and backend planning doc call for a nightly `pg_dump` "to a location off the laptop" and a nightly management command on system cron. The destination was a Deferred Decision; it is now settled as **a personal cloud drive through rclone, with age encryption** (proposal).

```
 host cron (laptop, 03:00 local)
   └─ ops/backup.sh
        docker compose exec -T db pg_dump -Fc ──▶ $TMP/filaments.dump
        docker compose exec -T db pg_restore --list < dump        (verify)
        age -r $BACKUP_AGE_RECIPIENT ──▶ backups/filaments-<UTC>.dump.age
        rm plaintext (trap)  ──  rclone copyto ──▶ $BACKUP_RCLONE_REMOTE/   (size check)
        prune: rclone delete --min-age 35d   /   find backups -mmin +(7 days)
        --purge: docker compose exec -T web python manage.py purge_deleted_filaments
        log + optional healthcheck ping

 restore machine (the Mac; has the age private key)
   └─ ops/restore.sh -i key.txt [file]
        rclone copyto ◀── remote   ── age -d ── docker run --rm postgres:17 (throwaway)
        pg_restore ── print counts ── remove container
```

## Goals / Non-Goals

**Goals:**
- A nightly backup that is encrypted before it leaves the laptop, lands off-site, and is pruned automatically.
- A one-command restore drill, so "the backup works" is something you've seen, not assumed (roadmap: "Done when a backup from last night restores successfully").
- The 30-day soft-delete purge, tested at its boundary.
- Failures that you can see.

**Non-Goals:**
- Point-in-time recovery (WAL archiving). A day of loss at most is fine for one person's notes.
- Backing up `logs/`, `.env` or the OAuth client secrets as files. They're in the database dump or your password manager. `.env` is recreated by hand from `.env.example`.
- A backup container, or any new Compose service.
- New API routes, schemas or MCP tools. No shapes change, so nothing is added to the `schemas` package.

## Decisions

### Host cron + `docker compose exec`, not a backup container
The scripts run on the laptop host and reach Postgres with `docker compose exec -T db …`. `pg_dump` and `pg_restore` are then always the same major version as the server, with nothing to install or pin. rclone's config and the age recipient stay on the host, outside any image. This matches the PRD's "system cron job on the laptop".

**Alternatives:** a cron-in-container image such as `postgres-backup-local`. It adds a service and an image to pin, and still needs rclone and age somewhere. Another option is `pg_dump` installed on the host, which risks a version mismatch with `postgres:17`.

### Custom-format dump, verified before encrypting
`pg_dump -Fc` is compressed and lets `pg_restore` restore selectively. The dump goes to a `mktemp -d` directory (mode 700). It is checked with `pg_restore --list` inside the `db` container, then encrypted. A `trap` removes the temp directory on every exit path. The check has to happen *before* encryption because the laptop can't decrypt. The plaintext exists for a few seconds on the same disk that already holds the live database volume in plaintext, so this adds no new exposure.

### age to a public key, not rclone crypt or GPG
The laptop holds only the recipient (public key). If someone takes the laptop or the cloud account, they can't read past backups. age is a single small binary with no keyring, and it's packaged for Ubuntu and Homebrew. rclone crypt would keep its password in `rclone.conf` on the laptop. GPG works but is heavier to set up and get right. **Cost:** if you lose the private key, every backup is useless. The runbook says to store it in your password manager, and the restore drill proves you still have it.

### Upload then size check, then prune
`rclone copyto` uploads under the final file name. The script then compares the size from `rclone lsl` with the local size. Pruning runs only after that check passes, so a broken upload never also deletes old good copies. Remote pruning uses `rclone delete --min-age ${BACKUP_KEEP_DAYS}d --include 'filaments-*.dump.age'`. Remote deletes pass `--drive-use-trash=false`, so on Google Drive pruned backups don't sit in the trash using quota (other backends ignore the flag). Local pruning uses `find backups -name 'filaments-*.dump.age' -mmin +(N×1440) -delete`; `-mtime +N` rounds down to whole days and would keep files almost a day too long. The newest file is always younger than either limit.

### Retention: 35 days remote, 7 local, and remote > 30 enforced
A note soft-deleted on day 0 is purged on day 31. Every backup taken on days 0–30 still holds it. Remote retention of 35 days means you can recover a mistaken delete until about day 65. The script refuses `BACKUP_KEEP_DAYS ≤ 30`, so the retention window can't be set below the purge window. Local copies are a fast path for recovering from mistakes, not disaster recovery, so 7 days is enough. At personal scale, a dump is well under a few MB.

### Purge chained after a successful backup
One cron line: `ops/backup.sh --purge`. The purge (`docker compose exec -T web python manage.py purge_deleted_filaments`) runs as the script's last step, only after a verified upload. If backups are failing, nothing is purged until they work again. This costs nothing and means a row is never permanently deleted on a night when no fresh backup exists. It runs inside the script rather than as `backup.sh && …` in cron so its result gets a timestamped log line and a failing purge pings the healthcheck's `/fail` (found in review: chained in cron, the ping had already reported success). Any other unexpected exit also gets a `FAILED: unexpected error` line from the exit trap.

**Alternative:** two independent cron lines. Simpler, but the purge would keep running during a backup outage.

### Purge logic in `services.py`, thin command
`filaments/services.py` gains `purge_deleted_filaments(*, now: datetime | None = None, days: int = 30, dry_run: bool = False) -> int`. It computes `cutoff = now - timedelta(days=days)` and runs `Filament.all_objects.filter(deleted_at__lt=cutoff)` in one transaction, either counting the rows or calling `.delete()`. It returns the number of filaments. "More than 30 days" means strictly before the cutoff. Deleting the filaments cascades to the M2M through rows. `Tag` rows are not touched (step 5 keeps unused tags in the table). The command only parses `--dry-run` and prints the result. Injecting `now` keeps the boundary tests exact without freezing time.

### Config read from `.env` without sourcing it
The scripts need `POSTGRES_DB` and `POSTGRES_USER`, plus the `BACKUP_*` keys. Sourcing `.env` would run it as shell code, and `DJANGO_SECRET_KEY` can contain `$` or `&`. A small `env_get KEY` helper reads `^KEY=` lines literally instead. The scripts `cd` to the repo root (the parent of `ops/`), so cron needs no working directory set.

### Restore into a throwaway container by default
`ops/restore.sh -i <identity> [backup-name]`:
- Downloads the backup (default: the newest `filaments-*.dump.age` on the remote) and decrypts it with `age -d -i`. If decryption fails, it exits before any container exists.
- Starts `postgres:17` with a random name and no published port, waits for `pg_isready`, runs `pg_restore --no-owner`, and prints the filament, soft-deleted and tag counts.
- Removes the container unless `--keep` is given.

For real recovery, `--into-compose-db` asks you to type the database name back and stops `web` and `mcp`. It converts the whole dump to SQL with `pg_restore -f -` first, then runs `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` plus that SQL through `psql --single-transaction -v ON_ERROR_STOP=1`. The services are started again from the exit trap, so a failure or Ctrl-C doesn't leave them down. Found in review and drills: `pg_restore --clean` committed each step (a failure left the database half-wiped) and kept tables from newer migrations, which made `migrate` fail on startup; and piping `pg_restore` straight into `psql` committed a damaged dump's first half, which is why the SQL is produced in full before the transaction starts. The script runs on any machine with Docker, rclone and age, which in practice is the Mac, because that's where the private key can be pasted from the password manager into a temp file.

### Optional dead-man's switch
If `BACKUP_HEALTHCHECK_URL` is set, the script sends `curl -fsS -m 10 --retry 3` to `<url>` on success and to `<url>/fail` on failure, ignoring curl errors. healthchecks.io's free tier emails you when an expected ping doesn't arrive. That covers the case where cron itself stops running, which a log file can't show. It's off unless you set it (open question in the proposal).

### Script testing
There's no bats or shell test framework (no new tooling). The scripts are kept short. They pass `bash -n`, plus `shellcheck` where it's installed. They're verified by real runs: a backup on the Mac against a `rclone` local-path remote, then the restore drill. The purge gets pytest-django tests.

## Risks / Trade-offs

- [Lost age private key → every backup unreadable] → The runbook stores it in your password manager. The restore drill uses the copy from there, not one left on disk.
- [rclone cloud token expires or is revoked] → The upload fails loudly in `backup.log`, and the healthcheck ping reports it if set. Re-run `rclone config reconnect`.
- [Backups silently stop because cron or the laptop is off] → Only the optional healthcheck catches this. Without it you're relying on checking the log, and step 11's week of use should include looking at it.
- [Plaintext dump briefly on disk] → A temp directory with mode 700, removed by a `trap`. The database volume on the same disk is already plaintext.
- [`docker compose exec` fails if the stack is down at 03:00] → The backup fails and logs it, and the purge is skipped because of `&&`.
- [Restore with `--into-compose-db` overwrites live data] → Requires the flag plus typed confirmation. Not the default.
- [Cloud drive free quota] → A few MB × 35 files is negligible.

## Migration Plan

No schema migration. Rollout on the laptop:
1. `apt install rclone age`.
2. `rclone config` for the cloud drive.
3. `age-keygen`: store the private key in your password manager, and put the public key in `.env` as `BACKUP_AGE_RECIPIENT`.
4. Set `BACKUP_RCLONE_REMOTE`.
5. Run `ops/backup.sh` once by hand.
6. Install `ops/filaments.cron`.
7. Run the restore drill on the Mac and record the result.

Rollback: remove the cron entry. Backups and the purge stop, and no data changes.

## Open Questions

- Whether to enable `BACKUP_HEALTHCHECK_URL` (proposal). The code supports it either way.
- Which cloud drive: rclone config only.
