# backups Specification

## Purpose
Nightly, verified, age-encrypted backups of the Filaments database copied to a cloud drive with rclone and pruned by age; the 30-day soft-delete purge that runs only after a good backup; and a restore script that drills into a throwaway container or recovers the real database in one transaction.
## Requirements
### Requirement: Nightly backup is taken, verified and encrypted
The backup script SHALL dump the whole Filaments database from the running `db` service in Postgres custom format. It SHALL check that the dump can be read by `pg_restore --list`. It SHALL then encrypt the dump with `age` to the public key in `BACKUP_AGE_RECIPIENT`, naming it `filaments-<UTC timestamp YYYYMMDDTHHMMSSZ>.dump.age`. No unencrypted dump SHALL remain on disk after the script exits, whether it succeeds or fails.

#### Scenario: Successful nightly run
- **WHEN** the backup script runs while `db` is up and the configuration is complete
- **THEN** a file such as `filaments-20261124T090000Z.dump.age` exists in the local `backups/` folder
- **AND** it decrypts with the matching age identity into a dump that `pg_restore --list` reads
- **AND** no unencrypted dump file is left in `backups/` or the temp directory

#### Scenario: Database is down
- **WHEN** the backup script runs while `db` is stopped
- **THEN** it exits non-zero, writes "pg_dump failed" with a timestamp to `logs/backup.log`, and uploads nothing

#### Scenario: Missing recipient key
- **WHEN** `BACKUP_AGE_RECIPIENT` or `BACKUP_RCLONE_REMOTE` is empty
- **THEN** the script exits non-zero before dumping, naming the missing setting

### Requirement: Backups are copied off the laptop
After encrypting, the script SHALL upload the file with `rclone` to `BACKUP_RCLONE_REMOTE`. It SHALL confirm that the remote holds the file at the same size. The run counts as successful only if that check passes.

#### Scenario: Upload succeeds
- **WHEN** the nightly run finishes successfully
- **THEN** `rclone lsl <remote>` lists the new file with the same size as the local copy

#### Scenario: Remote unreachable
- **WHEN** the network or the rclone remote is unavailable during upload
- **THEN** the script exits non-zero, logs "upload failed", keeps the local encrypted copy, and does not prune anything

### Requirement: Old backups are pruned by age
After a successful upload, the script SHALL delete remote backups older than `BACKUP_KEEP_DAYS` days (default 35) and local backups older than `BACKUP_LOCAL_KEEP_DAYS` days (default 7). It SHALL only touch files matching `filaments-*.dump.age`. It SHALL never delete the backup it just made. `BACKUP_KEEP_DAYS` SHALL be greater than the 30-day soft-delete window.

#### Scenario: Retention applied
- **WHEN** the remote holds backups from 1 to 40 days old and a nightly run succeeds
- **THEN** backups older than 35 days are removed from the remote and the rest stay

#### Scenario: Retention too short
- **WHEN** `BACKUP_KEEP_DAYS` is set to 30 or less
- **THEN** the script exits non-zero before dumping, saying retention must exceed the 30-day soft-delete window

#### Scenario: Unrelated files left alone
- **WHEN** the remote folder also contains `notes.txt`
- **THEN** pruning never deletes it

### Requirement: The nightly run purges only after a good backup
With `--purge`, after a successful upload and prune, the backup script SHALL run the `purge_deleted_filaments` management command in the `web` service and log its result with a timestamp. If the backup failed, it SHALL NOT purge. If the purge fails, the run SHALL count as failed (logged, `/fail` pinged, non-zero exit) even though the backup was uploaded. Without `--purge` the script SHALL only back up.

#### Scenario: Nightly run
- **WHEN** the nightly scheduled task runs `ops/backup.sh --purge` and the backup succeeds
- **THEN** `logs/backup.log` gains the "ok" line followed by a timestamped line such as "Purged 2 filaments"

#### Scenario: Purge fails
- **WHEN** the backup succeeds but the `web` service is not running
- **THEN** the script logs "backup ok, but the purge failed", pings `<url>/fail` when a healthcheck is set, and exits non-zero

### Requirement: Failures are visible
Each run SHALL append a timestamped line to `logs/backup.log` saying whether it succeeded or which step failed; a failure in a step without its own message SHALL still be logged as an unexpected error. When `BACKUP_HEALTHCHECK_URL` is set, the script SHALL ping it on success and ping its `/fail` endpoint on failure. A failed ping SHALL NOT change the run's result.

#### Scenario: Success is logged
- **WHEN** a nightly run succeeds
- **THEN** `logs/backup.log` gains a line with the timestamp, "ok", the file name and its size

#### Scenario: Missed night reported
- **WHEN** `BACKUP_HEALTHCHECK_URL` is set and a run fails at upload
- **THEN** the script pings `<url>/fail` and exits non-zero

### Requirement: A backup can be restored and checked without touching live data
The restore script SHALL fetch a named backup, or the newest one on the remote when none is named. It SHALL decrypt the backup with an age identity file given on the command line. By default it SHALL restore into a new, throwaway Postgres 17 container, never the live `db`. It SHALL print the number of filaments, soft-deleted filaments and tags in the restored copy. It SHALL then remove the throwaway container unless asked to keep it. Restoring over a real database SHALL require an explicit target flag and a typed confirmation, SHALL replace the whole database in a single transaction so that a failure leaves it unchanged, and SHALL restart any services it stopped however it exits.

#### Scenario: Restore drill
- **WHEN** the restore script runs with only the identity file
- **THEN** it restores last night's backup into a throwaway container and prints, e.g., "Restored filaments-20261124T090000Z: 142 filaments (3 soft-deleted), 37 tags"
- **AND** the live `db` container and its volume are unchanged

#### Scenario: Wrong key
- **WHEN** the restore script is given an identity that doesn't match the recipient
- **THEN** it exits non-zero with "could not decrypt" and creates no container

#### Scenario: Real recovery needs confirmation
- **WHEN** the restore script is run with the target flag pointing at a database
- **THEN** it asks for the database name to be typed back before restoring, and aborts on any other input

#### Scenario: Real recovery replaces everything in one transaction
- **WHEN** a backup is restored over a database that has a table the backup doesn't (from a later migration)
- **THEN** afterwards the database holds exactly the backup's tables and rows, and the extra table is gone

#### Scenario: Failed recovery changes nothing
- **WHEN** the backup is damaged or the restore hits an error partway
- **THEN** the script exits non-zero, says the database is unchanged, the database still holds its previous data, and `web` and `mcp` are started again

