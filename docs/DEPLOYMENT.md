# Put the site on a new machine and on the public internet

This stack is a Flask app + optional local Ollama. You do **not** need PostgreSQL unless you already have it.

## 1. Machine

Any small VPS works (Ubuntu 22.04/24.04, 2 GB RAM minimum, 8 GB if you run Llama).

Providers: Hetzner, DigitalOcean, Linode, Oracle Cloud free tier, a home PC with a public IP, or a machine behind [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) (no open ports).

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip nginx git ffmpeg
```

Clone the repo, create `.venv`, `pip install -r backend/requirements.txt`, copy `.env.example` to `.env`.

Set in `.env`:

```
SECRET_KEY=<long-random-string>
CONTACT_EMAIL=you@yourdomain.com
SITE_URL=https://yourdomain.com
TRIGGER_TOKEN=<random-token-for-manual-runs>
```

## 2. Free summarization on that machine

Best option (already wired):

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
# lighter CPU box:
# ollama pull llama3.2:1b
sudo systemctl enable --now ollama
```

The pipeline talks to `http://127.0.0.1:11434`. If Ollama is down, summaries still generate with the extractive fallback.

Other free options you can add later:

- [Groq](https://console.groq.com) free tier (Llama 3.1/3.3) — add an HTTP client in `summarizer.py`
- Hugging Face Inference API (rate-limited)
- Do **not** rely on paid OpenAI for the default path

## 3. Domain name

1. Buy a name at [Cloudflare Registrar](https://www.cloudflare.com/products/registrar/), Namecheap, or Porkbun (example: `6gbrief.com`, `nextg-lab.org`).
2. Create a DNS **A** record: `@` → your VPS IPv4. Add `www` the same way.
3. Wait for DNS (often minutes).

If you cannot open ports 80/443, skip A records and use **Cloudflare Tunnel** (`cloudflared`) so `https://yourdomain.com` reaches localhost:3000.

## 4. Reverse proxy + HTTPS

Install the systemd unit in `deploy/6g-articles-ui.service` (edit paths/user). Then nginx:

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 200m;
    }
}
```

TLS:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

Firewall: `sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable`

## 5. Sunday timer

```cron
0 6 * * 0  cd /home/ubuntu/6g-articles-app && .venv/bin/python -m backend.app >> /var/log/6g-weekly.log 2>&1
```

Or enable `deploy/6g-weekly.service` + `deploy/6g-weekly.timer`.

Manual: `curl -X POST https://yourdomain.com/api/trigger-search -H "X-Trigger-Token: $TRIGGER_TOKEN"`

## 6. PostgreSQL (optional)

Keep using your existing `db_6g` by setting `DATABASE_URL=postgresql://user:pass@localhost:5432/db_6g`. New columns are added automatically. If the database is down, the site still serves JSON files.

## 7. Media files

NotebookLM downloads are large. Keep `videos/` and `podcasts/` off git. After generating:

```
videos/2026-35/<slug>.mp4
podcasts/2026-35/<slug>.mp3
```

and a `videos.json` / `podcasts.json` in that folder (see `data/media_template.json`).
