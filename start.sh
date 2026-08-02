#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3.12+ is required."; exit 1; }
command -v node >/dev/null || { echo "Node.js 18+ is required."; exit 1; }
if command -v ollama >/dev/null; then ollama list | grep -q 'llama3.2' || echo 'Ollama model missing. Run: ollama pull llama3.2  Then restart Ghost.'; else echo 'Ollama not found; Ghost routing remains available without optional local models.'; fi
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -q -e '.[dev]'
[[ -d frontend/node_modules ]] || (cd frontend && npm install)
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 >/tmp/ghost-backend.log 2>&1 &
npm --prefix frontend run dev -- --hostname 127.0.0.1 --port 3000 >/tmp/ghost-frontend.log 2>&1 &
for _ in $(seq 1 90); do curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null && curl -fsS http://127.0.0.1:3000 >/dev/null && break; sleep 1; done
command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:3000 || true
echo 'Ghost is ready. Mission Control: http://127.0.0.1:3000  Swagger: http://127.0.0.1:8000/docs  Health: http://127.0.0.1:8000/health'
