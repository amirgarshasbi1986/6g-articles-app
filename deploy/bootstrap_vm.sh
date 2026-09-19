#!/usr/bin/env bash
# Install and run 6G Telecom on a local VM for checking the site.
# Default path matches: /home/amir/projects/6g_weekly on 192.168.172.140
set -euo pipefail

APP_DIR="${APP_DIR:-/home/amir/projects/6g_weekly}"
REPO_URL="${REPO_URL:-https://github.com/amirgarshasbi1986/6g-articles-app.git}"
BRANCH="${BRANCH:-cursor/6g-site-weekly-pipeline-01fc}"
BIND="${BIND:-0.0.0.0:3000}"
PORT="${PORT:-3000}"

echo "==> 6G Telecom local install in ${APP_DIR}"

if command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -y
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
    python3 python3-venv python3-pip git ffmpeg
fi

if [[ -d "${APP_DIR}/.git" ]]; then
  git -C "${APP_DIR}" fetch origin
  git -C "${APP_DIR}" checkout "${BRANCH}"
  git -C "${APP_DIR}" pull --ff-only origin "${BRANCH}" || true
else
  mkdir -p "$(dirname "${APP_DIR}")"
  git clone --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
fi

cd "${APP_DIR}"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip
pip install -r backend/requirements.txt

mkdir -p data/articles data/news data videos/main podcasts/main
if [[ ! -f .env ]]; then
  cp .env.example .env
  python3 - <<'PY'
import secrets
from pathlib import Path
p = Path(".env")
text = p.read_text(encoding="utf-8")
text = text.replace("SECRET_KEY=change-me-to-a-long-random-string", f"SECRET_KEY={secrets.token_hex(32)}")
text = text.replace("APP_NAME=6G Telecom", "APP_NAME=6G Telecom")
text = text.replace("SITE_URL=http://localhost:3000", "SITE_URL=http://192.168.172.140:3000")
p.write_text(text, encoding="utf-8")
PY
fi

# Stop a previous copy if this script is re-run.
pkill -f "gunicorn .*ui:app" 2>/dev/null || true
pkill -f "python3 ui.py" 2>/dev/null || true
sleep 1

# Allow the host browser to reach the guest (ignore if no firewall tool).
if command -v ufw >/dev/null 2>&1; then
  sudo ufw allow 3000/tcp || true
fi
if command -v firewall-cmd >/dev/null 2>&1; then
  sudo firewall-cmd --add-port=3000/tcp --permanent || true
  sudo firewall-cmd --reload || true
fi

export PYTHONPATH="${APP_DIR}"
nohup .venv/bin/gunicorn --bind "${BIND}" --workers 2 --chdir "${APP_DIR}" ui:app \
  >> /tmp/6gtelecom.log 2>&1 &
echo $! > /tmp/6gtelecom.pid
sleep 2
if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null; then
  echo "==> Site is up inside the VM: http://127.0.0.1:${PORT}"
  echo "==> From the HOST browser:   http://192.168.172.140:${PORT}"
  echo "==> Health check:            http://192.168.172.140:${PORT}/health"
else
  echo "==> Gunicorn started but /health did not answer yet. Log: /tmp/6gtelecom.log"
  tail -n 40 /tmp/6gtelecom.log || true
fi
