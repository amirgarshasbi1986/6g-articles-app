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

### Pull this branch again (fonts + home-page cleanup)

If the site is already installed on the VM:

```bash
cd /home/amir/projects/6g_weekly
git fetch origin
git checkout cursor/6g-site-weekly-pipeline-01fc
git pull --ff-only origin cursor/6g-site-weekly-pipeline-01fc
pkill -f "gunicorn .*ui:app" || true
pkill -f "python3 ui.py" || true
bash deploy/bootstrap_vm.sh
```

Hard-refresh the host browser (`Ctrl+Shift+R` / `Cmd+Shift+R`) so the new self-hosted fonts load. Check `http://192.168.172.140:3000/static/fonts/source-sans-3-400.woff2` returns a file, not 404.

To check Llama, Argos, and every other service: see [troubleshoot.md](../troubleshoot.md). Short form on the VM:

```bash
cd /home/amir/projects/6g_weekly && source .venv/bin/activate && PYTHONPATH=. python -m backend.check --live
bash deploy/install_translate.sh
python -m backend.translate
```

### Open from the HOST (the machine that runs the VM)

This cloud agent sits on another network (`172.30.0.2`) and **cannot SSH into 192.168.172.140**. You must run `bootstrap_vm.sh` *inside* the guest, then:

1. **Guest NIC mode**
   - Prefer **Bridged** so the VM really has `192.168.172.140` on the same LAN as the host.
   - If the VM uses **NAT**, the host cannot use that IP. Add a port forward instead: host `3000` → guest `3000`, then open `http://127.0.0.1:3000`.
2. **Guest firewall** — the bootstrap script opens TCP **3000** in ufw/firewalld. Manual: `sudo ufw allow 3000/tcp`.
3. **Bind address** — already `0.0.0.0:3000` (not `127.0.0.1`). If you still only get it inside the VM, the process is bound to localhost; restart with the script.
4. **From the host**
   ```bash
   ping 192.168.172.140
   curl http://192.168.172.140:3000/health
   ```
   Browser: **http://192.168.172.140:3000**
5. **Optional name** — on the host, add to `/etc/hosts` (Linux/macOS) or `C:\Windows\System32\drivers\etc\hosts` (Windows):
   ```
   192.168.172.140  6gtelecom.local
   ```
   Then open **http://6gtelecom.local:3000**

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
