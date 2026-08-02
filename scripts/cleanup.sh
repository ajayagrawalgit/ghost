#!/usr/bin/env bash
#
# cleanup.sh - remove generated cruft that should never be pushed to GitHub.
#
# By default it clears Python/tooling caches and build artifacts.
# Pass --deep to ALSO remove the regenerable heavyweights: virtualenvs
# (.venv / .venv2 / venv) and frontend/node_modules.
#
# Usage:
#   bash scripts/cleanup.sh          # caches + build artifacts
#   bash scripts/cleanup.sh --deep   # also remove venvs + node_modules
#
set -euo pipefail

# Always operate from the repo root, no matter where this is called from.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

DEEP=0
if [[ "${1:-}" == "--deep" ]]; then
  DEEP=1
fi

echo "Cleaning repo at: $ROOT"

# Directories (by name) removed anywhere in the tree.
CACHE_DIRS=(
  "__pycache__"
  ".pytest_cache"
  ".ruff_cache"
  ".mypy_cache"
  ".ipynb_checkpoints"
  ".next"
  ".turbo"
)

# File patterns removed anywhere in the tree.
CACHE_FILES=(
  "*.pyc"
  "*.pyo"
  "*.pyd"
  "*.egg-info"
  "*.tsbuildinfo"
  ".DS_Store"
  ".coverage"
  "coverage.xml"
  ".dmypy.json"
  "dmypy.json"
)

# Skip descending into these so we don't waste time or (in non-deep mode)
# delete caches inside dependency trees we are about to leave alone.
PRUNE=( -path "*/.git/*" )

removed=0

remove_dirs() {
  local name="$1"
  while IFS= read -r -d '' d; do
    rm -rf "$d"
    echo "  removed dir  $d"
    removed=$((removed + 1))
  done < <(find . -type d -name "$name" -not -path "*/.git/*" -print0 2>/dev/null)
}

remove_files() {
  local pat="$1"
  while IFS= read -r -d '' f; do
    rm -rf "$f"
    echo "  removed file $f"
    removed=$((removed + 1))
  done < <(find . \( -name "$pat" \) -not -path "*/.git/*" -print0 2>/dev/null)
}

echo "-> caches and build artifacts"
for d in "${CACHE_DIRS[@]}"; do remove_dirs "$d"; done
for f in "${CACHE_FILES[@]}"; do remove_files "$f"; done

if [[ "$DEEP" -eq 1 ]]; then
  echo "-> deep clean: virtualenvs and node_modules"
  for d in ".venv" ".venv2" "venv" "env"; do
    if [[ -d "$ROOT/$d" ]]; then
      rm -rf "$ROOT/$d"
      echo "  removed dir  ./$d"
      removed=$((removed + 1))
    fi
  done
  while IFS= read -r -d '' d; do
    rm -rf "$d"
    echo "  removed dir  $d"
    removed=$((removed + 1))
  done < <(find . -type d -name "node_modules" -not -path "*/.git/*" -print0 2>/dev/null)
fi

echo "Done. Removed $removed item(s)."
if [[ "$DEEP" -eq 0 ]]; then
  echo "Tip: run 'bash scripts/cleanup.sh --deep' to also remove .venv* and node_modules."
fi
