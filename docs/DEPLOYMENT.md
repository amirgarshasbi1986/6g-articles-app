# Put 6G Telecom on a host

Flask + SQLite by default. PostgreSQL and Ollama are optional.

## Local check on the LAN VM (192.168.172.140)

Path: `/home/amir/projects/6g_weekly`

```bash
# from this repo, on a machine that can SSH to the VM:
scp deploy/bootstrap_vm.sh amir@192.168.172.140:/tmp/bootstrap_vm.sh
ssh amir@192.168.172.140 'APP_DIR=/home/amir/projects/6g_weekly bash /tmp/bootstrap_vm.sh'
```

Or on the VM itself:

```bash
cd /home/amir/projects/6g_weekly
bash deploy/bootstrap_vm.sh
```

Then open **http://192.168.172.140:3000** (gunicorn binds `0.0.0.0:3000`). Health: `/health`.

This cloud agent cannot reach `192.168.172.140` (private LAN). Run the script on the VM or from a host on that network.

## Domain

Brand domain: **`6gtelecom.com`** (and `www.6gtelecom.com`).

## Minimum VPS (public internet later)

| Role | vCPU | RAM | Disk |
| --- | --- | --- | --- |
| Site only | 1 | 1–2 GB | 20 GB |
| Site + Llama `llama3.2` | 2 | 4 GB min (8 GB better) | 40 GB |

Suggested region: Frankfurt or Helsinki + Cloudflare.

Set in `.env`:

```
SECRET_KEY=<long-random-string>
ADMIN_PASSWORD=<editor password for /admin>
SITE_URL=https://6gtelecom.com
APP_NAME=6G Telecom
TRIGGER_TOKEN=<random>
```

Nginx `server_name 6gtelecom.com www.6gtelecom.com;` then certbot for those names.

Telegram / LinkedIn env vars are in `.env.example`.

## Sunday timer

```cron
0 6 * * 0  cd /home/amir/projects/6g_weekly && .venv/bin/python -m backend.app >> /var/log/6g-weekly.log 2>&1
```
