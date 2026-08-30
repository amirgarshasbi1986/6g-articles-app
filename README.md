# 6G Newsroom

Sunday newsroom for next-generation wireless. Academic papers sit on one desk, industry news on another. Briefs are written for **researchers, operators, and students**, in **English and Persian**.

## What a week looks like

1. **Sunday** — `python -m backend.app` fetches new papers and industry RSS
2. Rank and keep **5 papers** + **5 industry items**
3. Summarize with local Llama (`llama3.2`) or an extractive fallback
4. Each item gets a **60-second operator takeaway**
5. Two papers get NotebookLM prompts (~**12 min** podcast, ~**5 min** video) — studio is **editor-only**, not public
6. Optional auto-post to **Telegram** (LinkedIn if you turn it on)

Public pages: Papers, Industry news, **IMT-2030 tracker**, **glossary** (RIS, ISAC, URLLC, UM-MIMO, and more), Topics, Videos, Podcasts. Reads, plays, and video like/dislike are stored.

## Quick start

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip
git clone <this-repo> && cd 6g-articles-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
mkdir -p data videos/main podcasts/main
```

Optional free summaries:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
```

```bash
export PYTHONPATH=.
python ui.py
```

Open http://localhost:3000 — switch **EN / فا** in the nav.

Dry-run ranking (no live APIs):

```bash
python -m backend.app --from-json backend/articles_week_2025-50.json --week 2026-35
```

Live Sunday job:

```bash
python -m backend.app
```

Editor studio (NotebookLM prompts): set `ADMIN_PASSWORD` in `.env`, then `/admin`.

## Docs

- [Deploy, domain, VPS size](docs/DEPLOYMENT.md)
- [NotebookLM (private studio)](docs/NOTEBOOKLM.md)
- [Product notes](docs/PRODUCT.md)

## Tests

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```
