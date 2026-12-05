#!/usr/bin/env bash
# Demo server only: empty the whole database and build the demo store again.
# Cron runs it every night when DEMO_MODE=True (see scripts/server-setup.sh).
#   bash scripts/demo-reset.sh
source "$(dirname "$0")/_common.sh"

if [[ "${DEMO_MODE,,}" != "true" ]]; then
  echo "DEMO_MODE is not True in deploy/.env. This would delete real data, so nothing was done." >&2
  exit 1
fi

log "Emptying the demo database"
compose exec -T backend python manage.py flush --no-input
log "Building the demo store"
compose exec -T backend python manage.py setup_demo
log "Demo reset done"
