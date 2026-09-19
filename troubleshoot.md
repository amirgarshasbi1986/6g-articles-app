# Troubleshoot 6G Telecom

Run these on the **VM** (`/home/amir/projects/6g_weekly`) unless a step says “from the host”.

Default app URL inside the guest: `http://127.0.0.1:3000`  
From the host (bridged NIC): `http://192.168.172.140:3000`

```bash
cd /home/amir/projects/6g_weekly
source .venv/bin/activate
export PYTHONPATH=.
```

---

## 1. One-shot status

```bash
python -m backend.check
```

Expect `database OK` and, if Llama is installed, `ollama daemon OK` plus `llama model OK`.

To **prove Llama actually generates text** (can take 30–90 seconds on CPU):

```bash
python -m backend.check --live
```

HTTP equivalent (no generate):

```bash
curl -s http://127.0.0.1:3000/health
# {"status":"ok","db":"connected","ollama":true,"ollama_has_model":true,...}
```

From the host:

```bash
curl -s http://192.168.172.140:3000/health
```

| Field | Good value | Meaning |
| --- | --- | --- |
| `status` | `ok` | Flask is up |
| `db` | `connected` | SQLite/Postgres answers |
| `ollama` | `true` | Ollama daemon on `OLLAMA_HOST` (default `http://127.0.0.1:11434`) |
| `ollama_has_model` | `true` | `OLLAMA_MODEL` (default `llama3.2`) is pulled |
| `telegram_configured` | `true` only if tokens set | Auto-post will try |
| `linkedin_configured` | `true` only if opt-in + tokens | LinkedIn will try |

If the site is up but `ollama` is `false`, **English extractive summaries still work**. Persian needs **Argos Translate** (`bash deploy/install_translate.sh`). The site will not show mixed glossary Farsi.

### Install Argos (real English→Persian)

llama3.2 is a weak Farsi writer. Production Persian comes from Argos Translate (en→fa), with Helsinki-NLP `opus-mt-en-fa` as an optional fallback.

```bash
cd /home/amir/projects/6g_weekly
git pull --ff-only origin cursor/6g-site-weekly-pipeline-01fc
source .venv/bin/activate
export PYTHONPATH=.
bash deploy/install_translate.sh
python -m backend.translate --test "This paper studies 6G RIS and ISAC in the THz band."
```

If the Argos package index is blocked, copy `translate-en_fa.argosmodel` onto the VM and:

```bash
python -m backend.translate --install-from /path/to/translate-en_fa.argosmodel
```

### Install Ollama on the VM (English briefs)

```bash
cd /home/amir/projects/6g_weekly
git pull --ff-only origin cursor/6g-site-weekly-pipeline-01fc
bash deploy/install_ollama.sh
source .venv/bin/activate
export PYTHONPATH=.
python -m backend.check --live
```

Need **~4 GB RAM minimum** (8 GB is more comfortable) for `llama3.2`. If `ollama.com` is blocked, download the Linux binary from [Ollama releases](https://github.com/ollama/ollama/releases) and copy the model folder from another machine into `~/.ollama`.

Optional: a stronger **English** writer if you have RAM. Persian still goes through Argos.

```bash
ollama pull qwen2.5:7b
# then in .env:
# OLLAMA_MODEL=qwen2.5:7b
```

### Fetch week 36, wipe bad Persian, and check quality

llama3.2 mixed English into Farsi. Wipe week 36 and refill with Argos:

```bash
cd /home/amir/projects/6g_weekly
source .venv/bin/activate
export PYTHONPATH=.
bash deploy/install_translate.sh

# Keep the same papers; only redo Farsi (fast, recommended if English is already good)
python -m backend.week --week 2026-36 --retranslate

# Or delete the week and search again (slow: Llama English + Argos FA)
python -m backend.week --week 2026-36 --reset
bash deploy/run_week.sh 2026-36
```

`--preview` prints each English brief next to its Persian brief. CPU Llama can take 15–40 minutes; Argos retranslate is usually a few minutes.

```bash
python -m backend.week --week 2026-36 --preview         # read stored briefs again
python -m backend.week --week 2026-36 --resummarize     # Llama English again, then Argos FA
```

---

## 2. Website (Flask / gunicorn)

```bash
# process
pgrep -af 'gunicorn|python3 ui.py'

# listen
ss -ltnp | grep 3000 || netstat -ltnp | grep 3000

# pages
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/articles
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/news
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/glossary
curl -sI http://127.0.0.1:3000/studio   # expect 302 to /admin
```

**Good:** `/` is `200`, `/studio` redirects to `/admin`.  
**Fail — connection refused:** gunicorn is not running. From the repo:

```bash
bash deploy/bootstrap_vm.sh
# or:
PYTHONPATH=. python ui.py
# or:
.venv/bin/gunicorn --bind 0.0.0.0:3000 --workers 2 ui:app
```

**Fail from the host only:** guest firewall or NIC mode. See [DEPLOYMENT.md](docs/DEPLOYMENT.md) (bridged vs NAT, `ufw allow 3000/tcp`, bind `0.0.0.0` not `127.0.0.1`).

Log: `/tmp/6gtelecom.log` (bootstrap) or the terminal that started `ui.py`.

---

## 3. Llama / Ollama

The pipeline talks to **Ollama** at `OLLAMA_HOST` (`.env`, default `http://127.0.0.1:11434`) and model `OLLAMA_MODEL` (default `llama3.2`).

### 3.1 Is the daemon running?

```bash
systemctl is-active ollama || true
curl -s http://127.0.0.1:11434/api/tags
```

**Good:** JSON with a `"models"` list.  
**Fail:** install and start:

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
curl -s http://127.0.0.1:11434/api/tags
```

Need **~4 GB RAM minimum** (8 GB is more comfortable) for `llama3.2`. On a 1–2 GB box, skip Ollama; the site still runs.

### 3.2 Is the model downloaded?

```bash
ollama list
```

You want a row for `llama3.2` (or whatever you set in `.env`). If missing:

```bash
ollama pull llama3.2
# tighter RAM:
# ollama pull llama3.2:1b
```

Then set `OLLAMA_MODEL=llama3.2:1b` in `.env` if you used the small tag.

### 3.3 Does generate work? (this is the real Llama check)

```bash
ollama run llama3.2 "In one sentence, what is RIS in 6G?"
```

**Good:** a short English answer, not an error. First run after pull can be slow.

Same test through the app helper:

```bash
python -m backend.check --live
```

Same test with curl:

```bash
curl -s http://127.0.0.1:11434/api/generate -d '{
  "model": "llama3.2",
  "prompt": "Reply with the single word: ok",
  "stream": false
}'
```

Look for `"response"` in the JSON.

### 3.4 Does the **site** use Llama, not the fallback?

```bash
cd /home/amir/projects/6g_weekly
source .venv/bin/activate
export PYTHONPATH=.
python - <<'PY'
from backend.summarizer import generate_summary, ollama_available
print("ollama_available", ollama_available())
text = (
    "We present a 6G reconfigurable intelligent surface prototype. "
    "Indoor terahertz trials show lower latency and higher throughput. "
    "The architecture is AI-native and supports integrated sensing and communication."
)
result = generate_summary(text)
print("method", result["method"])
print("summary", (result["summary"] or "")[:240])
print("has_fa", bool(result.get("summary_fa")))
print("persian_ok", result.get("summary_fa", "")[:80])
print("translate", result.get("translate_method"))
PY
```

| `method` | Meaning |
| --- | --- |
| `ollama:llama3.2` (or your model name) | Llama wrote the English brief |
| `extractive` | Ollama down or generate failed; keyword fallback |
| `none` | Input text too short |

| `translate_method` | Meaning |
| --- | --- |
| `argos-en-fa` | Argos Translate (this is the good path) |
| `marian-en-fa` | Helsinki opus-mt-en-fa |
| `ollama-translate` | Llama used as a translator — weak Farsi, install Argos |
| `none` | No translator installed |

After a weekly job, open a paper brief: English from Llama, Persian from Argos. Extractive English takeaways start with “For operators”. The site hides Farsi that still looks like English.

### 3.5 Common Llama failures

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `connection refused` on `:11434` | Daemon not running | `sudo systemctl start ollama` |
| `404 ... /api/generate` | `.env` has `llama3.2` but `ollama list` shows `llama3.2:3b` | Pull latest code (auto-resolves the tag) **or** set `OLLAMA_MODEL=llama3.2:3b` in `.env` |
| `Llama returned non-JSON English brief` and nothing saved | llama3.2 wrapped JSON in ` ``` ` fences; old code aborted the week | Pull latest, then `python -m backend.week --week 2026-36` again (nothing was saved, no `--reset` needed) |
| generate killed / Killed | Out of RAM | 4–8 GB box, or `llama3.2:1b` |
| `method` stays `extractive` | Host in `.env` wrong | `OLLAMA_HOST=http://127.0.0.1:11434` then restart gunicorn |
| Slow first token | Cold model on CPU | Wait; later calls are faster |

Restart the website after changing `.env`:

```bash
pkill -f 'gunicorn .*ui:app' || true
bash deploy/bootstrap_vm.sh
```

---

## 4. Database

Default is SQLite `data/app.db`.

```bash
curl -s http://127.0.0.1:3000/health | python3 -m json.tool
ls -l data/app.db
```

**Good:** `"db": "connected"`.  
If disconnected, the UI still serves `data/articles/*.json` and `data/news/*.json`. Reads / likes / plays need the DB.

Postgres (optional): check `DATABASE_URL` in `.env`, then `psql "$DATABASE_URL" -c 'SELECT 1'`.

---

## 5. Weekly pipeline (papers + news + briefs)

Live fetch for the current week (needs network + Ollama for English + Argos for Persian):

```bash
bash deploy/install_translate.sh
bash deploy/run_week.sh 2026-36
```

**Good:** writes `data/articles/2026-36.json` with **new unique** papers (not last week's list) and prints English vs Persian. Log lines mention `argos-en-fa`. Duplicate papers from earlier weeks are skipped.

To throw away a bad week-36 run and refill Farsi:

```bash
python -m backend.week --week 2026-36 --reset
python -m backend.week --week 2026-36
# faster if JSON is already there:
python -m backend.week --week 2026-36 --retranslate
```

Do **not** feed last week's JSON into `--week 2026-36` — uniqueness will drop every paper that already ran.

Or the generic Sunday job:

```bash
python -m backend.app --week 2026-36 --require-ollama --skip-announce
```

Cron (if installed):

```
0 6 * * 0  cd /home/amir/projects/6g_weekly && .venv/bin/python -m backend.app >> /var/log/6g-weekly.log 2>&1
```

`ENABLE_SCHEDULER=true` in `.env` starts an in-process job inside gunicorn. Prefer cron/systemd on a VM. Check: `systemctl list-timers | grep -i 6g` or `crontab -l`.

---

## 6. Studio (NotebookLM prompts — not public)

```bash
curl -sI http://127.0.0.1:3000/studio
# 302 Location: /admin?next=/studio
```

Set `ADMIN_PASSWORD` in `.env`, restart, open `/admin`.  
JSON API needs `TRIGGER_TOKEN`:

```bash
curl -s http://127.0.0.1:3000/api/studio
# 401 without token
curl -s -H "X-Trigger-Token: $TRIGGER_TOKEN" http://127.0.0.1:3000/api/studio
```

---

## 7. Telegram and LinkedIn

Not required for the website.

- Telegram: both `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`. After a weekly job, a message should appear in that chat. `health` → `telegram_configured: true`.
- LinkedIn: `ENABLE_LINKEDIN=true` plus `LINKEDIN_ACCESS_TOKEN` and `LINKEDIN_AUTHOR_URN`. Off by default.

Do not paste tokens into tickets or screenshots.

---

## 8. Unit tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

All tests should be `OK`. They do **not** require Ollama (summarizer falls back).

---

## 9. Quick failure map

| What you see | Check |
| --- | --- |
| Host browser cannot open the site | §2 + bridged/NAT in [DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Site OK, summaries generic / no Persian | §1 Argos + §3 Llama |
| `/health` db disconnected | §4 |
| Empty Papers/News after Sunday | §5 pipeline + API keys in `.env` |
| Studio visible to everyone | `ADMIN_PASSWORD` + restart; nav must not link `/studio` |
| Videos empty | Expected until you upload NotebookLM files under `videos/<week>/` |

More deploy/domain notes: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
