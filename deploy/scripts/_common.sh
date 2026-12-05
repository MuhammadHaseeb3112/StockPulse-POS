#!/usr/bin/env bash
# Shared helpers for the StockPulse server scripts. Not run on its own.
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DEPLOY_DIR"

if [[ ! -f .env ]]; then
  echo "deploy/.env is missing. Copy env.example to .env and fill it in." >&2
  exit 1
fi

# Read deploy/.env (simple KEY=value lines).
set -a
# shellcheck disable=SC1091
source ./.env
set +a

POSTGRES_DB="${POSTGRES_DB:-stockpulse}"
POSTGRES_USER="${POSTGRES_USER:-stockpulse}"
export BACKUP_DIR="$DEPLOY_DIR/backups"

compose() {
  docker compose "$@"
}

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}
