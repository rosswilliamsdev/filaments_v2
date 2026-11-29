#!/usr/bin/env bash
# Restore a Filaments backup. See docs/backups.md.
#
#   ops/restore.sh -i KEY [BACKUP] [--keep]     drill: restore into a throwaway container
#   ops/restore.sh -i KEY [BACKUP] --into-compose-db
#                                               recovery: overwrite the Compose db (asks first)
#
# KEY is the age identity file (the private key). BACKUP is a file name on the remote
# (e.g. filaments-20261124T090000Z.dump.age) or a local path; default: the newest backup
# on BACKUP_RCLONE_REMOTE. Needs docker and age, plus rclone unless BACKUP is a local file.
# Portable to macOS bash 3.2 and GNU/Linux.

set -euo pipefail

cd "$(dirname "$0")/.."

usage() {
    sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
}

die() {
    echo "restore: $*" >&2
    exit 1
}

# env_get KEY: the environment first, then the last KEY= line in .env (never sourced).
env_get() {
    local key=$1 value=""
    if [ -n "${!key-}" ]; then
        value=${!key}
    elif [ -f .env ]; then
        value=$(grep -E "^${key}=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r') || true
        value=${value#\"}
        value=${value%\"}
    fi
    echo "$value"
}

remote_join() {
    local base=${1%/}
    case $base in
    *:) echo "$base$2" ;;
    *) echo "$base/$2" ;;
    esac
}

IDENTITY=""
BACKUP=""
KEEP=false
INTO_COMPOSE=false
while [ $# -gt 0 ]; do
    case $1 in
    -i)
        [ $# -ge 2 ] || usage
        IDENTITY=$2
        shift 2
        ;;
    --keep) KEEP=true && shift ;;
    --into-compose-db) INTO_COMPOSE=true && shift ;;
    -h | --help) usage ;;
    -*) usage ;;
    *)
        [ -z "$BACKUP" ] || usage
        BACKUP=$1
        shift
        ;;
    esac
done
[ -n "$IDENTITY" ] || usage
[ -f "$IDENTITY" ] || die "identity file not found: $IDENTITY"
for tool in docker age; do
    command -v "$tool" >/dev/null || die "$tool is not installed"
done

WORK=$(mktemp -d)
chmod 700 "$WORK"
CONTAINER=""
cleanup() {
    rm -rf "$WORK"
    if [ -n "$CONTAINER" ] && [ "$KEEP" = false ]; then
        docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT

# --- Fetch -------------------------------------------------------------------
if [ -n "$BACKUP" ] && [ -f "$BACKUP" ]; then
    ENCRYPTED=$BACKUP
    NAME=$(basename "$BACKUP")
else
    REMOTE=$(env_get BACKUP_RCLONE_REMOTE)
    [ -n "$REMOTE" ] || die "BACKUP_RCLONE_REMOTE is not set (or pass a local backup file)"
    command -v rclone >/dev/null || die "rclone is not installed"
    NAME=$BACKUP
    if [ -z "$NAME" ]; then
        # Names carry a UTC timestamp, so the last in sort order is the newest.
        NAME=$(rclone lsf --files-only --max-depth 1 --include 'filaments-*.dump.age' "$REMOTE" |
            sort | tail -n 1)
        [ -n "$NAME" ] || die "no backups found on $REMOTE"
    fi
    ENCRYPTED="$WORK/$NAME"
    rclone copyto "$(remote_join "$REMOTE" "$NAME")" "$ENCRYPTED" || die "could not download $NAME"
fi

# --- Decrypt (before any container exists) -----------------------------------
DUMP="$WORK/filaments.dump"
age -d -i "$IDENTITY" -o "$DUMP" "$ENCRYPTED" 2>/dev/null ||
    die "could not decrypt $NAME with $IDENTITY (wrong key?)"
LABEL=${NAME%.dump.age}

counts_sql="SELECT count(*), count(*) FILTER (WHERE deleted_at IS NOT NULL),
    (SELECT count(*) FROM filaments_tag) FROM filaments_filament"

report() { # report "total|deleted|tags"
    local total deleted tags
    IFS='|' read -r total deleted tags <<<"$1"
    echo "Restored $LABEL: $total filaments ($deleted soft-deleted), $tags tags"
}

# --- Real recovery into the Compose db -----------------------------------------
if [ "$INTO_COMPOSE" = true ]; then
    # </dev/null: `exec` would otherwise swallow the confirmation typed below.
    DB_NAME=$(docker compose exec -T db sh -c 'echo "$POSTGRES_DB"' </dev/null) ||
        die "the Compose db service is not running (docker compose up -d db)"
    echo "This OVERWRITES every note in the '$DB_NAME' database with $LABEL."
    printf "Type the database name (%s) to continue: " "$DB_NAME"
    read -r answer
    [ "$answer" = "$DB_NAME" ] || die "aborted; nothing changed"

    # Stop whatever talks to the database; start the same services again afterwards.
    RUNNING=$(docker compose --profile public ps --services --status running |
        grep -E '^(web|mcp)$' || true)
    if [ -n "$RUNNING" ]; then
        # shellcheck disable=SC2086 # word-splitting the service list is intended
        docker compose --profile public stop $RUNNING
    fi
    status=0
    docker compose exec -T db sh -c \
        'pg_restore --clean --if-exists --no-owner --no-privileges --exit-on-error -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
        <"$DUMP" || status=$?
    if [ -n "$RUNNING" ]; then
        # shellcheck disable=SC2086
        docker compose --profile public start $RUNNING
    fi
    [ "$status" -eq 0 ] || die "pg_restore failed (exit $status); see the output above"
    report "$(docker compose exec -T db sh -c 'psql -tA -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$0"' "$counts_sql")"
    exit 0
fi

# --- Drill: a throwaway container --------------------------------------------
CONTAINER="filaments-restore-$$"
docker run -d --rm --name "$CONTAINER" \
    -e POSTGRES_USER=filaments -e POSTGRES_PASSWORD=restore-drill -e POSTGRES_DB=filaments \
    postgres:17 >/dev/null || die "could not start a postgres:17 container"

# Ask over TCP: the image's init-time server listens on the socket only, so this waits
# for the real server.
for _ in $(seq 1 60); do
    if docker exec "$CONTAINER" pg_isready -q -h 127.0.0.1 -U filaments; then break; fi
    sleep 1
done
docker exec "$CONTAINER" pg_isready -q -h 127.0.0.1 -U filaments ||
    die "throwaway postgres did not start"

docker exec -i "$CONTAINER" pg_restore --no-owner --no-privileges --exit-on-error \
    -U filaments -d filaments <"$DUMP" || die "pg_restore failed"
report "$(docker exec "$CONTAINER" psql -tA -U filaments -d filaments -c "$counts_sql")"

if [ "$KEEP" = true ]; then
    echo "Kept container $CONTAINER. Inspect: docker exec -it $CONTAINER psql -U filaments"
    echo "Remove: docker rm -f $CONTAINER"
fi
