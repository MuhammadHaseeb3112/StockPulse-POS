#!/usr/bin/env bash
# Put a backup back: the database (and optionally the uploaded files).
# This REPLACES all current data. Use it to move to a new server or to undo a disaster.
#   bash scripts/restore.sh backups/db-20261205-0230.dump [backups/media-20261205-0230.tar.gz]
source "$(dirname "$0")/_common.sh"

db_file="${1:-}"
media_file="${2:-}"
if [[ -z "$db_file" || ! -f "$db_file" ]]; then
  echo "Usage: $0 <db-backup.dump> [media-backup.tar.gz]" >&2
  exit 1
fi

echo "This replaces ALL data on this server with $db_file."
read -r -p "Type RESTORE to continue: " answer
[[ "$answer" == "RESTORE" ]] || { echo "Stopped. Nothing changed."; exit 1; }

log "Stopping the app (the database keeps running)"
compose stop backend frontend caddy

log "Emptying the database"
compose exec -T db psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres \
  -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE);" \
  -c "CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\";"

log "Restoring $db_file"
compose exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error <"$db_file"

if [[ -n "$media_file" ]]; then
  log "Restoring uploaded files from $media_file"
  compose run --rm --no-deps -T --entrypoint sh backend -c "rm -rf /app/media/* && tar -xzf - -C /app" <"$media_file"
fi

log "Starting the app (migrations run on start)"
compose up -d
log "Restore done. Log in and check a few bills, stock and udhaar."
