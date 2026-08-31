# 6G Telecom

Sunday brief for next-generation wireless. Academic papers sit on one desk, industry news on another. English is the default language; Persian is optional via **فا**.

Public brand: **6G Telecom** · intended domain **6gtelecom.com**.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
mkdir -p data/articles data/news data videos/main podcasts/main
export PYTHONPATH=.
python ui.py
```

Open http://localhost:3000

On the LAN VM (`192.168.172.140`):

```bash
APP_DIR=/home/amir/projects/6g_weekly bash deploy/bootstrap_vm.sh
```

Then open http://192.168.172.140:3000

## Weekly job

```bash
python -m backend.app
```

Dry-run without live APIs:

```bash
python -m backend.app --from-json data/articles/2025-50.json --week 2026-36
```

Weekly lists and summaries are stored in **`data/articles/`** (papers) and **`data/news/`** (industry). A paper that already appeared in an earlier week is not listed again.

## Docs

- [Troubleshoot (Llama, website, DB)](troubleshoot.md)
- [Deploy, domain, VPS](docs/DEPLOYMENT.md)
- [NotebookLM (private studio)](docs/NOTEBOOKLM.md)
- [Product notes](docs/PRODUCT.md)

## Tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
