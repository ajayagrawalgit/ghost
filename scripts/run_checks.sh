#!/usr/bin/env bash
set -e

echo "=== GHOST PHASE 1 QA CHECK SUITE ==="

echo "[1/6] Running Ruff check..."
python3 -m ruff check .

echo "[2/6] Running Black format check..."
python3 -m black --check .

echo "[3/6] Running Mypy strict typecheck..."
python3 -m mypy --strict analytics backend bundles compiler context decision evidence media personalization policy replay runtime safety timeline tests

echo "[4/6] Running Pytest backend suite..."
python3 -m pytest

echo "[5/6] Running Frontend ESLint & TypeScript check..."
cd frontend
npm run lint
npm run typecheck

echo "[6/6] Running Frontend production build..."
npm run build

echo "=== ALL QUALITY GATES PASSED WITH ZERO ERRORS AND ZERO WARNINGS! ==="
