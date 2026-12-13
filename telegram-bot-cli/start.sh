#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${APP_DIR}"

echo "=================================================="
echo "  telegram-bot-cli — Live Telegram Bot Panel"
echo "  Bots: [1] @enable_proud_33_bot  |  [2] @Onishfhbot"
echo "=================================================="

# Pick python3 or python (works on Termux, Kali Linux, Ubuntu, macOS)
if command -v python3 >/dev/null 2>&1; then
  PY_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="python"
else
  echo "Python 3 not found!"
  echo "  Termux : pkg update && pkg install -y python"
  echo "  Kali   : sudo apt update && sudo apt install -y python3 python3-venv"
  exit 1
fi

# Termux: direct pip install works smoothly without venv issues
if [ -n "${TERMUX_VERSION:-}" ] || [ -d "/data/data/com.termux/files/usr" ]; then
  if ! "${PY_BIN}" -c "import telethon, dotenv" >/dev/null 2>&1; then
    echo "Installing telethon and python-dotenv for Termux..."
    pip install --upgrade pip >/dev/null 2>&1 || true
    pip install -r requirements.txt
  fi
  exec "${PY_BIN}" client.py
fi

# Kali Linux / Debian / macOS: use isolated venv (avoids PEP 668 errors)
if [ ! -d "${APP_DIR}/venv" ]; then
  echo "Creating Python virtual environment and installing Telethon..."
  if ! "${PY_BIN}" -m venv "${APP_DIR}/venv"; then
    echo "Error: python3-venv is missing. Install it with:"
    echo "  sudo apt update && sudo apt install -y python3-venv"
    exit 1
  fi
  "${APP_DIR}/venv/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
  "${APP_DIR}/venv/bin/pip" install -r requirements.txt
fi

exec "${APP_DIR}/venv/bin/python" client.py
