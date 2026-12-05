# Deployment — StockPulse

How StockPulse runs on a server, how to put it there, and how to back it up, update it and move it.
Everything for the server lives in `deploy/`.

## What runs on the server

```
Internet ─▶ caddy      HTTPS (Let's Encrypt, renews by itself), ports 80/443, security headers
         ─▶ frontend   nginx: the React app + forwards /api and /admin
         ─▶ backend    Django + Gunicorn (migrations run on every start)
         ─▶ db         PostgreSQL 16 (never open to the internet)
         ─▶ redis      cache for login limits (no data kept)
```

| File | Purpose |
|---|---|
| `deploy/docker-compose.yml` | The production stack above |
| `deploy/Caddyfile` | HTTPS and security headers |
| `deploy/nginx.conf` | nginx for production (passes Caddy's https and client IP on) |
| `deploy/env.example` | Settings to copy into `deploy/.env` (never commit `.env`) |
| `deploy/scripts/server-setup.sh` | One-time server setup: Docker, firewall, swap, security updates, cron |
| `deploy/scripts/backup.sh` | Database + uploaded files backup (cron, every night 2:30 am) |
| `deploy/scripts/restore.sh` | Put a backup back (same or a new server) |
| `deploy/scripts/update.sh` | Backup, then pull the newest code and restart |
| `deploy/scripts/demo-reset.sh` | Demo server only: empty and rebuild the demo store (cron, 3:30 am) |

Security built in: HTTPS only (HTTP redirects), HSTS, database and Django not reachable from outside,
secure cookies, login rate limit per real client IP (`NUM_PROXIES=2`), automatic Ubuntu security
updates, firewall open only for 22/80/443, log files capped in size.

## Server size

A 2 OCPU / 12 GB Oracle ARM server (Always Free) is enough for the demo and for about 50 stores.
Any Ubuntu 22.04/24.04 VPS with 2 vCPU and 4 GB RAM also works. ARM and x86 both work.

## First deploy (Oracle Cloud, demo)

Before a domain is bought, use the server IP with **sslip.io**: IP `140.238.1.2` → domain
`140-238-1-2.sslip.io`. It points to the server by itself and gets a real HTTPS certificate.

### 1. Create the server (Oracle console)
1. Compute → Instances → Create instance. Image: **Canonical Ubuntu 24.04**. Shape: **VM.Standard.A1.Flex**
   (Ampere), 2 OCPU, 12 GB. Boot volume: 50–100 GB.
2. Add an SSH key: choose "Generate a key pair for me" and **save the private key**, or paste your public key.
3. After it starts, note the **Public IP address**.
4. Networking → Virtual Cloud Networks → your VCN → Security Lists → Default → **Add Ingress Rules**:
   source `0.0.0.0/0`, TCP, destination port `80`; again for `443`.

### 2. Connect
If your network blocks SSH, use **Cloud Shell** (the `>_` icon in the Oracle console). Upload the private
key there (Cloud Shell menu → Upload), then:

```bash
chmod 600 ~/your-key.key
ssh -i ~/your-key.key ubuntu@<PUBLIC_IP>
```

### 3. Get the code
The repo is private, so make a GitHub **fine-grained token** with read-only "Contents" access to
`StockPulse-POS` only (GitHub → Settings → Developer settings → Fine-grained tokens). Then on the server:

```bash
git clone https://github.com/MuhammadHaseeb3112/StockPulse-POS.git ~/stockpulse
# Username: your GitHub username. Password: the token.
cd ~/stockpulse
git checkout phase-1c            # or main after the phase is merged
```

### 4. Settings
```bash
cd ~/stockpulse/deploy
cp env.example .env
openssl rand -base64 48 | tr -d '\n/+='; echo     # run twice: SECRET_KEY and POSTGRES_PASSWORD
nano .env
```
Fill in: `SITE_DOMAIN` (e.g. `140-238-1-2.sslip.io`), `ACME_EMAIL`, `SECRET_KEY`,
`POSTGRES_PASSWORD`, and `DEMO_MODE=True` for the demo server. Save with Ctrl+O, Enter, Ctrl+X.

### 5. Set up the server and start
```bash
sudo bash scripts/server-setup.sh
exit                                  # log out once so docker works without sudo
ssh -i ~/your-key.key ubuntu@<PUBLIC_IP>
cd ~/stockpulse/deploy
docker compose up -d --build          # first build takes 5–10 minutes on ARM
docker compose ps                     # all should be "running" / "healthy"
```

### 6. Demo store and Super Admin
```bash
docker compose exec backend python manage.py setup_demo
docker compose exec backend python manage.py createsuperuser
```
Open `https://<SITE_DOMAIN>`. Demo logins: `demo` (owner), `demo_manager`, `demo_cashier`,
password `Demo@12345` (buttons on the login page when `DEMO_MODE=True`). Super Admin:
`https://<SITE_DOMAIN>/admin/` (create real stores there).

## Every day

| Task | Command (in `~/stockpulse/deploy`) |
|---|---|
| See status | `docker compose ps` |
| See errors | `docker compose logs --tail=100 backend` |
| Backup now | `bash scripts/backup.sh` |
| Update to new code | `bash scripts/update.sh` (takes a backup first) |
| Restart | `docker compose restart` |

Backups are in `deploy/backups/` (14 days by default). To also keep them off the server, set up rclone
once (`rclone config`, e.g. Oracle Object Storage or Google Drive) and set `BACKUP_REMOTE` in `.env`.

## Domain later
1. Buy the domain. In its DNS add an **A record**: `demo` (or `@`) → the server's public IP.
2. In `deploy/.env` set `SITE_DOMAIN=demo.yourdomain.pk`.
3. `docker compose up -d` — Caddy gets the new certificate by itself.

## Moving to another server (no data lost)
All data is the PostgreSQL database + uploaded files (`media`) + `deploy/.env`.

1. New server: steps 1–5 above, with the **same `deploy/.env`** (same `SECRET_KEY`, so users stay logged in).
2. Old server, at night when shops are closed: `docker compose stop frontend caddy`, then `bash scripts/backup.sh`.
3. Copy the newest `backups/db-*.dump` and `backups/media-*.tar.gz` to the new server's `deploy/backups/`.
4. New server: `bash scripts/restore.sh backups/db-....dump backups/media-....tar.gz` (type `RESTORE`).
5. Point the domain's A record to the new IP. Users log in with the same passwords and see all their data.

Tested: a dump and restore gives the same bills, users, customers and udhaar balances, and the
restored users log in with their old passwords. ARM → x86 moves work too (the dump does not depend on the CPU).

## Demo server vs. real stores
The demo uses `DEMO_MODE=True`: one-tap demo logins, passwords cannot be changed, and **the whole
database is emptied and rebuilt every night** (`demo-reset.sh` refuses to run without `DEMO_MODE=True`).
Real stores must run on a stack with `DEMO_MODE=False` — never put real shops on the demo server.
