#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -r backend/requirements.txt
mkdir -p data videos/main podcasts/main
if [[ ! -f .env ]]; then
  cp .env.example .env
fi
echo "Setup complete. Start with: PYTHONPATH=. python ui.py"
