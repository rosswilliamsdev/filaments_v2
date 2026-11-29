#!/usr/bin/env bash
# Nightly encrypted backup of the Filaments database. See docs/backups.md.
#
#   pg_dump (inside the db container) -> verify with pg_restore --list -> age-encrypt
#   -> backups/filaments-<UTC>.dump.age -> rclone upload + size check -> prune old copies
#   -> with --purge (the nightly cron): the 30-day soft-delete purge, only after all that
#
# Settings come from .env (read literally, never sourced); an exported variable of the
# same name wins, which is handy for one-off runs. Exits non-zero on any failure, with
# the reason in logs/backup.log. Never uploads an unverified or unencrypted dump.
# Portable to macOS bash 3.2 and GNU/Linux.

set -euo pipefail
umask 077 # backups and temp files readable by this user only

cd "$(dirname "$0")/.."
mkdir -p logs backups
LOG=logs/backup.log
SOFT_DELETE_DAYS=30 # keep in step with filaments.services.PURGE_AFTER_DAYS

PURGE=false
case ${1-} in
"") ;;
--purge) PURGE=true ;;
*)
    echo "usage: ops/backup.sh [--purge]" >&2
    exit 2
    ;;
esac

log() {
    local line
    line="$(date -u +%Y-%m-%dT%H:%M:%SZ) backup: $*"
    echo "$line" >>"$LOG"
    if [ -t 2 ]; then echo "$line" >&2; fi
}

# env_get KEY [default]: the environment first, then the last KEY= line in .env.
env_get() {
    local key=$1 default=${2-} value=""
    if [ -n "${!key-}" ]; then
        value=${!key}
    elif [ -f .env ]; then
        value=$(grep -E "^${key}=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r') || true
        # Matching surrounding quotes, as Compose reads them.
        case $value in
        \"*\" | \'*\') value=${value:1:${#value}-2} ;;
        esac
    fi
    echo "${value:-$default}"
}

# remote_join REMOTE NAME: "gdrive:dir" + "f" -> "gdrive:dir/f"; "gdrive:" + "f" -> "gdrive:f".
remote_join() {
    local base=${1%/}
    case $base in
    *:) echo "$base$2" ;;
    *) echo "$base/$2" ;;
    esac
}

TMP=""
HEALTHCHECK_URL=""
STATUS="failed"
LOGGED_FAILURE=false

on_exit() {
    local code=$?
    # A command outside `|| fail` stopped the script through `set -e`: still log it.
    if [ "$code" -ne 0 ] && [ "$LOGGED_FAILURE" = false ]; then
        log "FAILED: unexpected error (exit $code)"
    fi
    if [ -n "$TMP" ]; then rm -rf "$TMP"; fi
    rm -f backups/*.partial
    if [ -n "$HEALTHCHECK_URL" ]; then
        local url=$HEALTHCHECK_URL
        if [ "$STATUS" != "ok" ]; then url="${HEALTHCHECK_URL%/}/fail"; fi
        # A failed ping never changes the result.
        curl -fsS -m 10 --retry 3 -o /dev/null "$url" || log "healthcheck ping failed (ignored)"
    fi
    exit "$code"
}
trap on_exit EXIT

fail() {
    LOGGED_FAILURE=true
    log "FAILED: $*"
    exit 1
}

# --- Settings ----------------------------------------------------------------
REMOTE=$(env_get BACKUP_RCLONE_REMOTE)
RECIPIENT=$(env_get BACKUP_AGE_RECIPIENT)
KEEP_DAYS=$(env_get BACKUP_KEEP_DAYS 35)
LOCAL_KEEP_DAYS=$(env_get BACKUP_LOCAL_KEEP_DAYS 7)
HEALTHCHECK_URL=$(env_get BACKUP_HEALTHCHECK_URL)

[ -n "$REMOTE" ] || fail "BACKUP_RCLONE_REMOTE is not set"
[ -n "$RECIPIENT" ] || fail "BACKUP_AGE_RECIPIENT is not set"
case $KEEP_DAYS$LOCAL_KEEP_DAYS in
*[!0-9]*) fail "BACKUP_KEEP_DAYS and BACKUP_LOCAL_KEEP_DAYS must be whole numbers of days" ;;
esac
[ "$KEEP_DAYS" -gt "$SOFT_DELETE_DAYS" ] ||
    fail "BACKUP_KEEP_DAYS ($KEEP_DAYS) must be more than the $SOFT_DELETE_DAYS-day soft-delete window"
[ "$LOCAL_KEEP_DAYS" -ge 1 ] || fail "BACKUP_LOCAL_KEEP_DAYS must be at least 1"
for tool in docker age rclone; do
    command -v "$tool" >/dev/null || fail "$tool is not installed"
done

# --- Dump and verify ---------------------------------------------------------
TMP=$(mktemp -d)
chmod 700 "$TMP"
DUMP="$TMP/filaments.dump"
NAME="filaments-$(date -u +%Y%m%dT%H%M%SZ).dump.age"
[ ! -e "backups/$NAME" ] || fail "backups/$NAME already exists (two runs in one second?)"

# The container's own env (from .env) names the database, and its pg_dump always
# matches the server's major version.
docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' >"$DUMP" ||
    fail "pg_dump failed (is the db service up?)"
[ -s "$DUMP" ] || fail "pg_dump produced an empty file"
docker compose exec -T db pg_restore --list <"$DUMP" >/dev/null ||
    fail "dump verification failed (pg_restore --list)"

# --- Encrypt -----------------------------------------------------------------
age -r "$RECIPIENT" -o "backups/$NAME.partial" "$DUMP" || fail "age encryption failed"
rm -f "$DUMP" # plaintext gone before anything leaves the laptop
mv "backups/$NAME.partial" "backups/$NAME"
SIZE=$(wc -c <"backups/$NAME" | tr -d ' ')

# --- Upload and check --------------------------------------------------------
rclone copyto "backups/$NAME" "$(remote_join "$REMOTE" "$NAME")" ||
    fail "upload failed; kept backups/$NAME locally, pruned nothing"
REMOTE_SIZE=$(rclone lsf --files-only --format s --include "$NAME" "$REMOTE") ||
    fail "upload check failed (could not list $REMOTE); pruned nothing"
[ "$REMOTE_SIZE" = "$SIZE" ] ||
    fail "upload check failed: remote size '${REMOTE_SIZE}' != local $SIZE; pruned nothing"

# --- Prune (only after a good upload; the new file is younger than either limit) --
# --drive-use-trash=false: on Google Drive, delete for real instead of filling the trash
# (other backends ignore the flag).
rclone delete --drive-use-trash=false --max-depth 1 --min-age "${KEEP_DAYS}d" \
    --include 'filaments-*.dump.age' "$REMOTE" ||
    fail "uploaded $NAME, but pruning the remote failed"
# -mmin, not -mtime: -mtime +7 rounds down to whole days and keeps files until day 8.
find backups -maxdepth 1 -name 'filaments-*.dump.age' -mmin "+$((LOCAL_KEEP_DAYS * 1440))" -delete ||
    fail "uploaded $NAME, but pruning backups/ failed"
log "ok $NAME $SIZE bytes"

# --- Purge (nightly) -----------------------------------------------------------
# Only reached after a verified upload, so nothing is deleted for good without a fresh
# backup. Runs before the healthcheck ping, so a failing purge is reported too.
if [ "$PURGE" = true ]; then
    PURGED=$(docker compose exec -T web python manage.py purge_deleted_filaments </dev/null 2>&1) ||
        fail "backup ok, but the purge failed: $(echo "$PURGED" | tail -n 1)"
    log "$PURGED"
fi

STATUS="ok"
