#!/usr/bin/env bash
# Fetch unique papers for one ISO week and summarize them with Llama (English + Persian).
# Usage:
#   bash deploy/run_week.sh              # current calendar week
#   bash deploy/run_week.sh 2026-36      # specific week
#   bash deploy/run_week.sh 2026-36 preview
#   bash deploy/run_week.sh 2026-36 resummarize
set -euo pipefail

APP_DIR="${APP_DIR:-/home/amir/projects/6g_weekly}"
WEEK="${1:-}"
MODE="${2:-run}"

cd "${APP_DIR}"
# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="${APP_DIR}"

if [[ -z "${WEEK}" ]]; then
  WEEK="$(python -c 'from backend.textutil import iso_week; print(iso_week())')"
fi

echo "==> Week ${WEEK}  mode=${MODE}"
python -m backend.check

case "${MODE}" in
  preview)
    python -m backend.week --week "${WEEK}" --preview
    ;;
  resummarize)
    python -m backend.week --week "${WEEK}" --resummarize
    ;;
  run|*)
    python -m backend.week --week "${WEEK}"
    ;;
esac

echo "==> Open http://192.168.172.140:3000/?week=${WEEK}"
echo "    Persian: click فا, then open a paper Brief (چکیده)"
echo "    JSON:    data/articles/${WEEK}.json"
