#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v node >/dev/null 2>&1; then
  echo "[MiniPomodoro] Node.js 18+ is required: https://nodejs.org/"
  exit 1
fi

if [ ! -d "node_modules/electron" ]; then
  echo "[MiniPomodoro] Installing dependencies on first run..."
  npm install
fi

echo "[MiniPomodoro] Launching desktop widget..."
node "./bin/minipomodoro.js"
