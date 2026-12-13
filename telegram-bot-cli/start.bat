@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

echo ==================================================
echo   telegram-bot-cli - Live Telegram Bot Panel
echo   Bots: [1] @enable_proud_33_bot  ^|  [2] @Onishfhbot
echo ==================================================

where python >nul 2>nul
if errorlevel 1 (
  echo Error: Python 3 is not installed or not in PATH.
  echo Install Python 3 from https://www.python.org/downloads/ and check "Add Python to PATH".
  pause
  exit /b 1
)

if not exist "venv\Scripts\python.exe" (
  echo Creating Python virtual environment and installing Telethon...
  python -m venv venv
  venv\Scripts\python.exe -m pip install --upgrade pip >nul
  venv\Scripts\python.exe -m pip install -r requirements.txt
)

venv\Scripts\python.exe client.py
pause
