#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 22.04 / 24.04 server (Oracle Cloud ARM or any VPS).
# Installs Docker, opens ports 80/443, adds swap, turns on security updates, sets the
# time zone and adds the nightly backup (and demo reset) to cron.
#   sudo bash scripts/server-setup.sh
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Run with sudo: sudo bash $0" >&2
  exit 1
fi

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="${SUDO_USER:-ubuntu}"

echo "== Packages"
apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -q
DEBIAN_FRONTEND=noninteractive apt-get install -y -q \
  docker.io docker-compose-v2 git curl unattended-upgrades iptables-persistent rclone
systemctl enable --now docker
usermod -aG docker "$APP_USER"

echo "== Automatic security updates"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== Time zone"
timedatectl set-timezone Asia/Karachi

echo "== Firewall: allow web traffic (Oracle images block everything except SSH)"
for rule in "-p tcp --dport 80" "-p tcp --dport 443" "-p udp --dport 443"; do
  # shellcheck disable=SC2086
  iptables -C INPUT $rule -j ACCEPT 2>/dev/null || iptables -I INPUT 1 $rule -j ACCEPT
done
netfilter-persistent save

echo "== Swap (2 GB) so builds never run out of memory"
if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi

echo "== Nightly jobs (cron)"
chmod +x "$DEPLOY_DIR"/scripts/*.sh
# The scripts come from Windows without the "executable" flag; do not let that block git pull.
git -C "$DEPLOY_DIR/.." config core.fileMode false
mkdir -p "$DEPLOY_DIR/backups"
chown -R "$APP_USER" "$DEPLOY_DIR/backups"
cron_file=/etc/cron.d/stockpulse
{
  echo "# StockPulse nightly jobs (Asia/Karachi time)"
  echo "30 2 * * * $APP_USER /bin/bash $DEPLOY_DIR/scripts/backup.sh >> $DEPLOY_DIR/backups/backup.log 2>&1"
  if grep -qi '^DEMO_MODE=true' "$DEPLOY_DIR/.env" 2>/dev/null; then
    echo "30 3 * * * $APP_USER /bin/bash $DEPLOY_DIR/scripts/demo-reset.sh >> $DEPLOY_DIR/backups/demo-reset.log 2>&1"
  fi
} >"$cron_file"
chmod 644 "$cron_file"

echo
echo "Done. Log out and back in once (so '$APP_USER' can use docker), then:"
echo "  cd $DEPLOY_DIR && docker network create web && docker compose --profile caddy up -d --build"
echo "Also open ports 80 and 443 in Oracle Cloud: Networking > VCN > Security List > Ingress rules."
