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

Dry-run without live APIs (same papers, so uniqueness will skip them for a new week):

```bash
python -m backend.app --from-json data/articles/2025-50.json --week 2025-50 --limit 5
```

Weekly lists and summaries are stored in **`data/articles/`** (papers) and **`data/news/`** (industry). A paper that already appeared in an earlier week is not listed again.

Persian briefs need **Ollama + Llama** on the VM (the glossary fallback is not used for the public site). Install and run week 36:

```bash
bash deploy/install_ollama.sh
bash deploy/run_week.sh 2026-36
```

Then `python -m backend.week --week 2026-36 --preview` to read English vs Persian side by side. Details: [troubleshoot.md](troubleshoot.md).

## Docs

- [Troubleshoot (Llama, website, DB)](troubleshoot.md)
- [Deploy, domain, VPS](docs/DEPLOYMENT.md)
- [NotebookLM (private studio)](docs/NOTEBOOKLM.md)
- [Product notes](docs/PRODUCT.md)

## Tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
