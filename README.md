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

Persian briefs: **Llama writes English**, then **Argos Translate** (en→fa) fills Farsi. Do not ask llama3.2 to author Persian.

```bash
bash deploy/install_ollama.sh
bash deploy/install_translate.sh
python -m backend.week --week 2026-36 --reset          # wipe that week
python -m backend.week --week 2026-36                  # search + English + Argos FA
# If English is already good and you only need new Farsi:
# python -m backend.week --week 2026-36 --retranslate
python -m backend.week --week 2026-36 --preview
```

## Docs

- **[Runbook: install, run, check results, fix](RUNBOOK.md)** ← start here
- [Troubleshoot (Llama, website, DB)](troubleshoot.md)
- [Deploy, domain, VPS](docs/DEPLOYMENT.md)
- [NotebookLM (private studio)](docs/NOTEBOOKLM.md)
- [Product notes](docs/PRODUCT.md)

## Tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
