#!/usr/bin/env bash
# Install Ollama and pull the model used for English + Persian briefs.
# Run on the VM: bash deploy/install_ollama.sh
set -euo pipefail

MODEL="${OLLAMA_MODEL:-llama3.2}"

echo "==> Installing Ollama (needs ~4 GB RAM, 8 GB is more comfortable)"

if ! command -v ollama >/dev/null 2>&1; then
  if curl -fsSL https://ollama.com/install.sh | sh; then
    echo "==> Official installer finished"
  else
    echo "==> ollama.com installer failed (common if that host is blocked)."
    echo "    Download a Linux amd64 package from https://github.com/ollama/ollama/releases"
    echo "    then: sudo install -m 755 ollama /usr/local/bin/ollama"
    exit 1
  fi
else
  echo "==> ollama already on PATH: $(command -v ollama)"
fi

if command -v systemctl >/dev/null 2>&1; then
  sudo systemctl enable --now ollama || sudo systemctl start ollama || true
fi

echo "==> Waiting for http://127.0.0.1:11434"
ok=0
for _ in $(seq 1 40); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done
if [[ "$ok" -ne 1 ]]; then
  echo "Ollama daemon did not answer on :11434"
  echo "Try: sudo systemctl status ollama"
  exit 1
fi

echo "==> Pulling model ${MODEL} (several GB; can take a while)"
ollama pull "${MODEL}"

echo "==> Smoke generate"
ollama run "${MODEL}" "Reply with the single word: ok"

echo "==> Done. Next:"
echo "    cd /home/amir/projects/6g_weekly"
echo "    source .venv/bin/activate && export PYTHONPATH=."
echo "    python -m backend.check --live"
echo "    bash deploy/run_week.sh 2026-36"
