@echo off
cd /d "%~dp0"

if "%~1"=="" (
  echo Usage: cmd.bat ^<any command or message^>
  echo Example: cmd.bat /start
  exit /b 1
)

if not exist "venv\Scripts\python.exe" (
  echo Run start.bat first to install dependencies and login.
  exit /b 1
)

venv\Scripts\python.exe client.py send %*
