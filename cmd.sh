#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${APP_DIR}"

if [ $# -eq 0 ]; then
  echo "Usage: bash cmd.sh <any command or message>"
  echo "Example: bash cmd.sh /start"
  exit 1
fi

if [ -x "${APP_DIR}/venv/bin/python" ]; then
  exec "${APP_DIR}/venv/bin/python" client.py send "$@"
elif command -v python3 >/dev/null 2>&1; then
  exec python3 client.py send "$@"
else
  exec python client.py send "$@"
fi
