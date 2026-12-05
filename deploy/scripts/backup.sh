#!/usr/bin/env bash
# Daily backup: database (pg_dump custom format) + uploaded files (media).
# Keeps BACKUP_KEEP_DAYS days on the server and, if BACKUP_REMOTE is set, copies them off
# the server with rclone. Cron runs it every night (see scripts/server-setup.sh).
#   bash scripts/backup.sh
source "$(dirname "$0")/_common.sh"

stamp="$(date +%Y%m%d-%H%M)"
mkdir -p "$BACKUP_DIR"
db_file="$BACKUP_DIR/db-$stamp.dump"
media_file="$BACKUP_DIR/media-$stamp.tar.gz"

log "Backing up the database to $db_file"
compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner >"$db_file.part"
# A good dump lists its tables; an empty or broken file fails here and is not kept.
compose exec -T db pg_restore --list <"$db_file.part" >/dev/null
mv "$db_file.part" "$db_file"

log "Backing up uploaded files to $media_file"
compose exec -T backend tar -czf - -C /app media >"$media_file"

chmod 600 "$db_file" "$media_file"

keep="${BACKUP_KEEP_DAYS:-14}"
find "$BACKUP_DIR" -name 'db-*.dump' -mtime +"$keep" -delete
find "$BACKUP_DIR" -name 'media-*.tar.gz' -mtime +"$keep" -delete

if [[ -n "${BACKUP_REMOTE:-}" ]]; then
  log "Copying to $BACKUP_REMOTE"
  rclone copy "$db_file" "$BACKUP_REMOTE/"
  rclone copy "$media_file" "$BACKUP_REMOTE/"
fi

log "Backup done: $(du -h "$db_file" | cut -f1) database, $(du -h "$media_file" | cut -f1) files"
