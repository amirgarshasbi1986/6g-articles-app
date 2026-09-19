#!/usr/bin/env bash
# Install Argos Translate + the English→Persian package.
# llama3.2 is a weak Farsi writer; Argos is the production translator.
# Run on the VM: bash deploy/install_translate.sh
set -euo pipefail

APP_DIR="${APP_DIR:-/home/amir/projects/6g_weekly}"
cd "${APP_DIR}"

if [[ ! -d .venv ]]; then
  echo "Missing .venv. Create it first: python3 -m venv .venv && source .venv/bin/activate && pip install -r backend/requirements.txt"
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="${APP_DIR}"

echo "==> Installing argostranslate"
pip install -r requirements-translate.txt

if [[ -n "${ARGOS_MODEL:-}" && -f "${ARGOS_MODEL}" ]]; then
  echo "==> Installing local Argos package ${ARGOS_MODEL}"
  python -m backend.translate --install-from "${ARGOS_MODEL}"
else
  echo "==> Downloading Argos en→fa package (needs network to the Argos index)"
  if ! python -m backend.translate --install; then
    echo
    echo "Argos index download failed (common if GitHub/argosopentech is blocked)."
    echo "On a machine with internet, download:"
    echo "  https://github.com/argosopentech/argos-translate"
    echo "Look for translate-en_fa-*.argosmodel, copy it to the VM, then:"
    echo "  ARGOS_MODEL=/path/to/translate-en_fa.argosmodel bash deploy/install_translate.sh"
    echo "  # or: python -m backend.translate --install-from /path/to/translate-en_fa.argosmodel"
    exit 1
  fi
fi

echo "==> Test translation"
python -m backend.translate --test "This paper studies 6G RIS and ISAC in the THz band for operators."
echo "==> Done. Wipe week 36 Persian and redo with:"
echo "    python -m backend.week --week 2026-36 --retranslate"
echo "    # or delete the week and fetch again:"
echo "    python -m backend.week --week 2026-36 --reset"
echo "    python -m backend.week --week 2026-36"
