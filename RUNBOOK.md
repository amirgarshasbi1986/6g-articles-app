# 6G Telecom runbook

Everything needed to install, run, verify, and repair the site on the VM
(`/home/amir/projects/6g_weekly`, reachable from the host at `http://192.168.172.140:3000`).

Deeper per-service detail: [troubleshoot.md](troubleshoot.md). Host/domain notes: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Every command below assumes this prelude:

```bash
cd /home/amir/projects/6g_weekly
source .venv/bin/activate
export PYTHONPATH=.
```

---

## 1. What the pieces are

| Piece | Job | Needed to browse the site? |
| --- | --- | --- |
| Flask/gunicorn (`ui.py`) | Serves the website on port 3000 | Yes |
| `data/articles/YYYY-WW.json` | Academic papers for a week | Yes (content) |
| `data/news/YYYY-WW.json` | Industry items for a week | Yes (content) |
| SQLite `data/app.db` | Likes, plays, clicks | No, site degrades gracefully |
| Ollama + llama3.2 | Writes the **English** brief | Only when fetching a new week |
| Argos Translate en→fa | Writes the **Persian** brief | Only when fetching/retranslating |

Rule of thumb: the website only reads JSON files. The weekly job is what creates them.

---

## 2. First install

```bash
# 1. Code + venv + gunicorn, all in one
APP_DIR=/home/amir/projects/6g_weekly bash deploy/bootstrap_vm.sh

# 2. English brief engine (needs ~4 GB RAM, 8 GB better)
bash deploy/install_ollama.sh

# 3. Persian translation engine
bash deploy/install_translate.sh
```

Then confirm all three:

```bash
python -m backend.check --live
python -m backend.translate
curl -s http://127.0.0.1:3000/health
```

Good output: `database OK`, `ollama daemon OK`, `llama model OK`, `llama generate OK`,
and `backend: argos-en-fa`.

If `ollama.com` or the Argos index is blocked, see [troubleshoot.md §1](troubleshoot.md) for the
offline install (GitHub release binary, `.argosmodel` file).

---

## 3. Run the website

```bash
bash deploy/bootstrap_vm.sh          # restarts gunicorn on 0.0.0.0:3000
```

Or manually:

```bash
.venv/bin/gunicorn --bind 0.0.0.0:3000 --workers 2 ui:app
# development only (auto-reload off, single process):
python ui.py
```

Verify:

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/       # 200
curl -sI http://127.0.0.1:3000/studio | head -1                        # 302 → /admin
```

From the host browser: **http://192.168.172.140:3000**

Flask does not hot-reload in production mode. After changing code or `.env`:

```bash
pkill -f 'gunicorn .*ui:app' || true
bash deploy/bootstrap_vm.sh
```

Log: `/tmp/6gtelecom.log`.

---

## 4. Build a week of content

`YYYY-WW` is the ISO calendar week, e.g. `2026-36`. Print the current one with:

```bash
python -c "from backend.textutil import iso_week; print(iso_week())"
```

```bash
# Full run: search APIs → pick unique papers → Llama English → Argos Persian
python -m backend.week --week 2026-36

# Omit --week to use the current calendar week
python -m backend.week
```

This takes 15–40 minutes on CPU. Each paper is saved as it finishes, so a crash
partway through still leaves the earlier papers on disk.

Other modes:

| Command | What it does | When to use |
| --- | --- | --- |
| `--preview` | Print stored EN/FA briefs, change nothing | Check quality |
| `--retranslate` | Keep English, redo Persian only | Farsi is bad, English is fine (fast) |
| `--resummarize` | Redo Llama English + Persian, no new search | English is bad, papers are fine |
| `--reset` | Delete that week's JSON and stop | Start the week over from scratch |
| `--allow-without-ollama` | Extractive English instead of failing | Llama is down and you want content anyway |

Wrapper script with the same modes:

```bash
bash deploy/run_week.sh 2026-36                # full run
bash deploy/run_week.sh 2026-36 preview
bash deploy/run_week.sh 2026-36 retranslate
bash deploy/run_week.sh 2026-36 reset
```

Scheduled (optional): `deploy/6g-weekly.service` + `deploy/6g-weekly.timer`, or cron:

```
0 6 * * 0  cd /home/amir/projects/6g_weekly && .venv/bin/python -m backend.app >> /var/log/6g-weekly.log 2>&1
```

---

## 5. Check the result

### 5.1 From the terminal

```bash
python -m backend.week --week 2026-36 --preview
```

Read three things per item:

- `method` — `ollama:llama3.2:3b` means Llama wrote the English. `extractive` means it fell back to keyword sentences.
- `translate` — `argos-en-fa` is the good path. `ollama-translate` or `none` means Argos is missing.
- `persian` — `OK` means the site will show the Farsi brief; `WEAK / MISSING` means it will be hidden.

The last line is the verdict: *all stored briefs look like fluent Farsi*, or a count of failures.

Weeks created before this pipeline show `method ?` and `translate none`; that is stale data, not a
failure. Refresh them with `--resummarize` (new English) or `--retranslate` (new Farsi only).

### 5.2 Files on disk

```bash
ls -l data/articles/2026-36.json data/news/2026-36.json
python -c "import json;d=json.load(open('data/articles/2026-36.json'));print(len(d),[a['title'][:60] for a in d])"
```

### 5.3 In the browser

```
http://192.168.172.140:3000/?week=2026-36
http://192.168.172.140:3000/articles?week=2026-36
http://192.168.172.140:3000/news?week=2026-36
```

Hard-refresh (`Ctrl+Shift+R`). Click **فا** in the header, open a paper, and look for the
**چکیده** block. The page must be right-to-left and use the Vazirmatn font.

If a paper shows English where Farsi should be, that item failed the Persian check and the
site is hiding the bad translation on purpose — rerun `--retranslate`.

---

## 6. Troubleshooting map

| Symptom | Cause | Fix |
| --- | --- | --- |
| Browser cannot reach the site from the host | VM NIC is NAT, or firewall | Bridged NIC or port-forward 3000; `sudo ufw allow 3000/tcp` — [DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| `connection refused` on 3000 inside the VM | gunicorn not running | `bash deploy/bootstrap_vm.sh`; read `/tmp/6gtelecom.log` |
| Site loads, week shows no papers | That week's JSON does not exist | `python -m backend.week --week <week>` |
| `404 ... /api/generate` | `.env` says `llama3.2`, installed tag is `llama3.2:3b` | Already auto-resolved; or set `OLLAMA_MODEL=llama3.2:3b` |
| `Llama returned non-JSON English brief` | llama3.2 wrapped JSON in ``` fences | Fixed: parser strips fences and falls back to extractive. Pull latest and rerun |
| `method` is `extractive` everywhere | Ollama down or wrong host | `python -m backend.check --live`; `OLLAMA_HOST=http://127.0.0.1:11434` |
| Persian is English-ish or mixed | Argos not installed, Llama used as translator | `bash deploy/install_translate.sh` then `--retranslate` |
| `translator none` in preview | argostranslate missing or model not installed | `python -m backend.translate --install` (or `--install-from file.argosmodel`) |
| Ollama process `Killed` | Out of RAM | Use 4–8 GB, or `ollama pull llama3.2:1b` |
| `/health` says db disconnected | SQLite path or Postgres URL | Check `DATABASE_URL`; site still serves JSON |
| Same papers as last week | Should not happen | Uniqueness is JSON-based; do not feed an old week's JSON into a new `--week` |
| Studio visible to the public | `ADMIN_PASSWORD` unset | Set it in `.env`, restart |

Full detail per service: [troubleshoot.md](troubleshoot.md).

---

## 7. Start a week over

```bash
python -m backend.week --week 2026-36 --reset   # delete the JSON
python -m backend.week --week 2026-36           # search and rebuild
```

`--reset` re-runs the search, so uniqueness may pick a **different** set of papers than before.
To keep the same papers, use `--resummarize` or `--retranslate` instead.

---

## 8. Tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

All tests must pass and none of them require Ollama or Argos — those paths fall back or skip.
