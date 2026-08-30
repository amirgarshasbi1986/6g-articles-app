# Put 6G Newsroom on a public host

Flask + SQLite by default. PostgreSQL and Ollama are optional.

## Minimum VPS

Two useful sizes:

| Role | vCPU | RAM | Disk | Notes |
| --- | --- | --- | --- | --- |
| Site only (JSON + SQLite, extractive summaries) | 1 | **1–2 GB** | 20 GB | Enough for nginx + gunicorn + this app |
| Site + local Llama `llama3.2` | 2 | **4 GB min** (8 GB is comfortable) | 40 GB | Ollama needs headroom; 1B variant fits tighter boxes |

You do **not** need a GPU for `llama3.2` on CPU, but weekly jobs will be slower. Swap helps on 4 GB.

OS: Ubuntu 22.04 or 24.04. Providers: Hetzner, DigitalOcean, Linode, Oracle Cloud free tier, or a home PC behind [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) (no open ports).

### Where to put the server

You were unsure. A practical default:

- **EU (Frankfurt or Helsinki)** — decent path both to Iran and to a global audience, cheap VPS, GDPR-simple.
- Put **Cloudflare** in front (DNS + HTTPS + cache). That hides the origin IP and helps readers on slow or filtered paths.
- An `.ir` VPS is optional later if most readers are domestic; keep the origin in the EU until you measure.

## Domain

Prefer **`.com`** if the name is free. Try in this order:

1. `6gnewsroom.com` (matches the brand)
2. `6g-newsroom.com` / `thenextg.com` if the first is taken
3. Cheaper TLDs that still look serious: **`.org`**, **`.net`**, **`.dev`**, **`.xyz`**, **`.site`**

Price ballpark (registrar, not aftermarket):

- Cloudflare Registrar / Porkbun **`.com`**: often about **US$10 / year**
- **`.xyz` / `.site`**: often **US$1–4 / year** the first year, then more — fine for a lab site
- Avoid random novelty TLDs if you want operators to trust the RSS feed

Buy at [Cloudflare Registrar](https://www.cloudflare.com/products/registrar/), Porkbun, or Namecheap. Point an **A** record to the VPS, or skip public IPs and use Cloudflare Tunnel.

## 1. Machine setup

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip nginx git ffmpeg
```

Clone the repo, create `.venv`, `pip install -r backend/requirements.txt`, copy `.env.example` to `.env`.

Set at least:

```
SECRET_KEY=<long-random-string>
ADMIN_PASSWORD=<editor password for /admin>
CONTACT_EMAIL=you@yourdomain.com
SITE_URL=https://yourdomain.com
TRIGGER_TOKEN=<random-token-for-manual-runs>
APP_NAME=6G Newsroom
```

Telegram (auto-post when both are set):

```
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

LinkedIn (off until you opt in):

```
ENABLE_LINKEDIN=true
LINKEDIN_ACCESS_TOKEN=
LINKEDIN_AUTHOR_URN=urn:li:person:...
```

## 2. Free summarization on that machine

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
# tighter RAM:
# ollama pull llama3.2:1b
sudo systemctl enable --now ollama
```

The pipeline talks to `http://127.0.0.1:11434`. If Ollama is down, summaries still generate with the extractive fallback (English operator takeaway; Persian fields stay empty until Llama is up).

## 3. Reverse proxy + HTTPS

Install `deploy/6g-articles-ui.service` (edit paths/user). Then nginx:

```nginx
server {
    listen 80;
    server_name 6gnewsroom.com www.6gnewsroom.com;
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 200m;
    }
}
```

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d 6gnewsroom.com -d www.6gnewsroom.com
sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable
```

## 4. Sunday timer

```cron
0 6 * * 0  cd /home/ubuntu/6g-articles-app && .venv/bin/python -m backend.app >> /var/log/6g-weekly.log 2>&1
```

Manual: `curl -X POST https://yourdomain.com/api/trigger-search -H "X-Trigger-Token: $TRIGGER_TOKEN"`

## 5. PostgreSQL (optional)

`DATABASE_URL=postgresql://user:pass@localhost:5432/db_6g`. New columns are added automatically. If the database is down, the site still serves JSON files.

## 6. Media files

Keep `videos/` and `podcasts/` off git. After NotebookLM:

```
videos/2026-35/<slug>.mp4
podcasts/2026-35/<slug>.mp3
```

and `videos.json` / `podcasts.json` in that folder (see `data/media_template.json`).
