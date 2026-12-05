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

Two ways to run it:
- **Empty server**: StockPulse brings its own Caddy (`--profile caddy`). Steps: "First deploy" below.
- **Server that already has a Caddy** for other sites: StockPulse runs without its own Caddy and the
  existing Caddy forwards the domain to it. Steps: "Shared server" below. The live demo runs this way.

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
`POSTGRES_PASSWORD`, `ADMIN_URL` (a secret admin path, make one with
`echo "manage-$(openssl rand -hex 4)/"`), and `DEMO_MODE=True` for the demo server.
Save with Ctrl+O, Enter, Ctrl+X. Keep a copy of `.env` in a password manager.

### 5. Set up the server and start
```bash
sudo bash scripts/server-setup.sh
exit                                  # log out once so docker works without sudo
ssh -i ~/your-key.key ubuntu@<PUBLIC_IP>
cd ~/stockpulse/deploy
docker network create web             # once: the network the frontend joins
docker compose --profile caddy up -d --build   # first build takes 5–15 minutes on ARM
docker compose ps                     # all should be "running" / "healthy"
```

### 6. Demo store and Super Admin
```bash
docker compose exec backend python manage.py setup_demo
docker compose exec backend python manage.py createsuperuser
```
Open `https://<SITE_DOMAIN>`. Demo logins: `demo` (owner), `demo_manager`, `demo_cashier`,
password `Demo@12345` (buttons on the login page when `DEMO_MODE=True`). Super Admin:
`https://<SITE_DOMAIN>/<ADMIN_URL>` (create real stores there). `/admin/` only shows the app.
The admin login locks a username or IP for 15 minutes after 5 wrong passwords.

## Shared server (a Caddy already runs there)

Use this when the server already serves other sites with its own Caddy container. StockPulse then
runs **without** its own Caddy: its nginx (`frontend`) joins the existing Caddy's Docker network with
the name `stockpulse-frontend`, and one block in that Caddy's Caddyfile sends the domain to it.

**Live demo:** `https://stockpulse-pos.duckdns.org` on the Oracle server `mhtalk` (84.12.174.243).
Its Caddy is `mhtalk-caddy-1`, on the Docker network `edge`. The Caddyfile is in the MHTalk repo
(`deploy/Caddyfile`); a push to MHTalk `main` redeploys that Caddy through GitHub Actions.

1. **Domain.** Point it to the server IP (DuckDNS: create the subdomain and set the IP).
2. **Code and settings.** Steps 3 and 4 of "First deploy", with these values in `deploy/.env`:
   `SITE_DOMAIN=<domain>`, `PROXY_NETWORK=<the Caddy's network>` (here `edge`),
   `ADMIN_URL=<secret path>/`, `DEMO_MODE=True` for a demo, `GUNICORN_WORKERS=2`. `ACME_EMAIL` is not used.
   Find the network with `docker inspect <caddy container> --format '{{json .NetworkSettings.Networks}}'`.
3. **Do not run `server-setup.sh`.** It changes the firewall, updates and the time zone of a server
   that other sites use. Docker is already installed.
4. **Start** (no `--profile caddy`):
   ```bash
   cd ~/stockpulse/deploy
   chmod 600 .env
   nohup docker compose up -d --build > build.log 2>&1 &    # build keeps going if the shell closes
   tail -5 build.log                                        # wait for "Started"
   docker compose ps                                        # db, redis, backend healthy; frontend up
   docker compose exec backend python manage.py setup_demo  # demo store (demo only)
   ```
5. **Check the Caddy can reach StockPulse** before changing the Caddyfile:
   ```bash
   docker network inspect edge --format '{{range .Containers}}{{.Name}} {{end}}'  # deploy-frontend-1 is listed
   docker exec mhtalk-caddy-1 wget -qO- http://stockpulse-frontend/ | head -c 150 # prints <!doctype html>
   ```
6. **Add the domain to the Caddyfile** (at the end, change nothing else), then redeploy that Caddy:
   ```
   stockpulse-pos.duckdns.org {
   	encode zstd gzip
   	header {
   		Strict-Transport-Security "max-age=31536000"
   		X-Content-Type-Options "nosniff"
   		X-Frame-Options "DENY"
   		Referrer-Policy "strict-origin-when-cross-origin"
   		-Server
   	}
   	reverse_proxy stockpulse-frontend:80
   }
   ```
   Then open the site and check the server's other sites still open.
7. **Nightly jobs** (cron). The shared server runs on UTC, so 21:30 / 22:30 UTC = 2:30 / 3:30 am
   Pakistan time:
   ```bash
   sudo tee /etc/cron.d/stockpulse >/dev/null <<'EOF'
   30 21 * * * ubuntu bash /home/ubuntu/stockpulse/deploy/scripts/backup.sh >> /home/ubuntu/stockpulse/deploy/cron.log 2>&1
   30 22 * * * ubuntu bash /home/ubuntu/stockpulse/deploy/scripts/demo-reset.sh >> /home/ubuntu/stockpulse/deploy/cron.log 2>&1
   EOF
   bash ~/stockpulse/deploy/scripts/backup.sh      # test once
   ```
   Leave out the `demo-reset.sh` line on a server with real stores.

Keep a copy of `deploy/.env` in a password manager (not in git, chat or screenshots). Moving or
restoring the server needs the same file.

## Every day

| Task | Command (in `~/stockpulse/deploy`) |
|---|---|
| See status | `docker compose ps` |
| See errors | `docker compose logs --tail=100 backend` |
| Backup now | `bash scripts/backup.sh` |
| Update to new code | `bash scripts/update.sh` (backup, then build while the site runs, then a short restart) |
| Restart | `docker compose restart` |

Backups are in `deploy/backups/` (14 days by default). Keep a copy off the server too (below).

## Shared Caddy headers
On a shared server the server's own Caddy is in front, and the headers in `deploy/Caddyfile` are not
used. So the security headers are sent by nginx inside the frontend container (`deploy/nginx.conf`):
`Content-Security-Policy`, `Permissions-Policy` (camera for barcode scanning only), `X-Frame-Options`,
`X-Content-Type-Options`, `Referrer-Policy`. They work the same behind any proxy. HSTS still comes
from Caddy. Check them with:
```bash
curl -sI https://<SITE_DOMAIN>/login | grep -iE "content-security|permissions-policy|x-frame"
```
If error tracking is on, set `CSP_CONNECT_EXTRA` to the Sentry host so the browser may send reports.

Sentry values in `deploy/.env` are plain, one per line, with no quotes, commas or comments:

```
SENTRY_DSN=https://<key>@o<org>.ingest.us.sentry.io/<backend project id>
VITE_SENTRY_DSN=https://<key>@o<org>.ingest.us.sentry.io/<frontend project id>
CSP_CONNECT_EXTRA=https://o<org>.ingest.us.sentry.io
```

A wrong `SENTRY_DSN` no longer stops the app: Django logs "Sentry is off: SENTRY_DSN is not valid" and
starts without Sentry. Check with `docker compose logs --tail=20 backend`. After changing only
`SENTRY_DSN`, `docker compose up -d backend` is enough; `VITE_SENTRY_DSN` and `CSP_CONNECT_EXTRA`
need `bash scripts/update.sh` (the frontend is rebuilt).

## Uptime monitor
Use **UptimeRobot** (free): New monitor → HTTP(s) → URL `https://<SITE_DOMAIN>/api/health/`, every
5 minutes, alert by email (and the mobile app). The health check answers `{"status": "ok"}` only when
Django can reach the database, so it catches a stopped app and a stopped database.

## Off-server backups
A backup on the same server is lost with the server. Copy each night's backup somewhere else:
1. Install rclone once: `sudo apt install -y rclone` (already done by `server-setup.sh`).
2. `rclone config` → new remote, e.g. name `gdrive`, type Google Drive (or `oci` for Oracle Object
   Storage). Follow the questions; for Google Drive on a server answer "No" to auto config and paste
   the code from your PC.
3. In `deploy/.env`: `BACKUP_REMOTE=gdrive:StockPulse/backups`
4. Test now and check the files are there:
   ```bash
   bash scripts/backup.sh
   rclone ls gdrive:StockPulse/backups | tail -4
   ```
After that the nightly cron copies every backup. Look at `rclone ls` once a week. Copies older than
`BACKUP_REMOTE_KEEP_DAYS` days (default 30) are deleted there for good (not moved to the Drive
trash), so a free 15 GB Drive does not fill up. Only `db-*.dump` and `media-*.tar.gz` files are
touched. Set it to `0` to keep every copy. Check free space with `rclone about gdrive:`.

## Monthly restore test
A backup is only good if it restores. Once a month, restore the newest backup into a throwaway
PostgreSQL container (the live site is not touched) and compare a few numbers:
```bash
cd ~/stockpulse/deploy
latest=$(ls -t backups/db-*.dump | head -1); echo "$latest"
docker run -d --name sp-restore-test -e POSTGRES_PASSWORD=test postgres:16-alpine
sleep 10
docker cp "$latest" sp-restore-test:/tmp/db.dump
docker exec sp-restore-test createdb -U postgres restoretest
docker exec sp-restore-test pg_restore -U postgres -d restoretest --no-owner /tmp/db.dump
Q="SELECT (SELECT count(*) FROM sales_sale WHERE status='completed') AS bills,
  (SELECT coalesce(sum(total),0) FROM sales_sale WHERE status='completed') AS sales_total,
  (SELECT coalesce(sum(quantity),0) FROM inventory_stockitem) AS stock_qty,
  (SELECT coalesce(sum(balance),0) FROM customers_customer) AS udhaar,
  (SELECT max(created_at) FROM sales_sale) AS last_bill;"
docker exec sp-restore-test psql -U postgres -d restoretest -c "$Q"                      # backup
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<<"$Q"     # live
docker rm -f sp-restore-test
```
Bills, stock and udhaar must match the live numbers, apart from bills made since the backup time
(`last_bill`). If the restore fails or the numbers differ, fix backups before anything else.

## Domain later
1. Buy the domain. In its DNS add an **A record**: `demo` (or `@`) → the server's public IP.
2. In `deploy/.env` set `SITE_DOMAIN=demo.yourdomain.pk`.
3. `docker compose up -d` — Caddy gets the new certificate by itself.

On the shared server: also change the domain in the server Caddy's block (MHTalk `deploy/Caddyfile`)
and redeploy that Caddy.

## Updating to a new version (checklist)
1. Read what changed (new `.env` values are listed in the release notes / `deploy/env.example`).
2. Add new values to `deploy/.env` first, then `bash scripts/update.sh`.
3. Open the site, log in, and check `docker compose ps`.

New in the hardening release (Dec 2026): `ADMIN_URL` (secret admin path), `LOGIN_RATE=5/min`,
optional `SENTRY_DSN`, `VITE_SENTRY_DSN`, `CSP_CONNECT_EXTRA`, and `BACKUP_REMOTE` (off-server copy).
While `ADMIN_URL` is missing the scripts print a warning and the admin stays on `/admin/`.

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
