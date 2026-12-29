@echo off
cd /d "%~dp0"
if exist "desktop\dist\AC Mirror.exe" (
    start "" "desktop\dist\AC Mirror.exe"
    exit /b 0
)
set "PY=%AC_MIRROR_PYTHONW%"
if not defined PY if exist ".venv\Scripts\pythonw.exe" set "PY=.venv\Scripts\pythonw.exe"
if not defined PY set "PY=pythonw"
start "" "%PY%" "desktop\ac_mirror_app.py"
