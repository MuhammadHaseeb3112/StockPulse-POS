#!/usr/bin/env bash
# Get the newest code from GitHub and restart with it. A backup is taken first.
#   bash scripts/update.sh            # current branch
#   bash scripts/update.sh main       # switch to a branch first
source "$(dirname "$0")/_common.sh"

bash "$DEPLOY_DIR/scripts/backup.sh"

cd "$DEPLOY_DIR/.."
if [[ -n "${1:-}" ]]; then
  git fetch origin
  git checkout "$1"
fi
git pull --ff-only
cd "$DEPLOY_DIR"

# Build the new images first while the old containers keep serving; the site is down only
# for the short restart below.
log "Building the new version (the site stays up)"
compose build
log "Restarting with the new version (migrations run on start)"
compose up -d
docker image prune -f >/dev/null
log "Update done: $(git -C .. log -1 --format='%h %s')"
