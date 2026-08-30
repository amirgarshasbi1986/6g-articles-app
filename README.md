# 6G Workgroup MCI

Sunday newsroom for 6G research: the site pulls new papers, keeps **five**, summarizes them with a **local Llama model**, and prepares **NotebookLM prompts** for two video/podcast episodes.

## What changed in this upgrade

- One pipeline (`python -m backend.app`) instead of two conflicting weekly jobs
- Rank by topic fit, ideas, recency, source quality, and completeness — then pick 5 with topic diversity
- More sources: arXiv, Semantic Scholar, OpenAlex, Europe PMC, Crossref, CORE, IEEE, Elsevier, plus 6G-filtered RSS
- Free summaries: Ollama `llama3.2` first, extractive fallback if Ollama is down
- Sunday schedule (not Monday)
- Studio page with copy-paste NotebookLM prompts
- Topics map, article pages, RSS, search
- Site runs on SQLite by default so a new machine does not need PostgreSQL
- Dark 6G visual system, shared templates, and a fixed article-click API

## Quick start (new machine)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
git clone <this-repo> && cd 6g-articles-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
mkdir -p data videos/main podcasts/main
```

Install Ollama (free, local):

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
```

Run the site:

```bash
export PYTHONPATH=.
python ui.py
```

Open http://localhost:3000

Dry-run ranking on last week's JSON (no API keys needed):

```bash
python -m backend.app --from-json backend/articles_week_2025-50.json --week 2025-50
```

Live Sunday job:

```bash
python -m backend.app
```

## Weekly flow

1. **Sunday 06:00** — cron/systemd timer runs `python -m backend.app`
2. Search recent papers (about 21 days, fill from 90 days)
3. Score and keep **5**
4. Summarize with Llama (or extractive fallback)
5. Write `backend/articles_week_YYYY-WW.json`
6. Write studio briefs for **2** papers → `/studio`
7. **You** open NotebookLM, paste the prompts, download mp4/mp3, drop files into `videos/<week>/` and `podcasts/<week>/`

## Docs

- [Deploy + domain](docs/DEPLOYMENT.md) — VPS, nginx, Let's Encrypt, Cloudflare Tunnel
- [NotebookLM prompts](docs/NOTEBOOKLM.md)
- [Product ideas and open questions](docs/PRODUCT.md)

## Tests

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```
