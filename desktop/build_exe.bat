@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PY=%AC_MIRROR_PYTHON%"
if not defined PY if exist "%~dp0..\.venv\Scripts\python.exe" set "PY=%~dp0..\.venv\Scripts\python.exe"
if not defined PY set "PY=python"
"%PY%" -m PyInstaller --noconfirm --clean --distpath "%~dp0dist" --workpath "%~dp0build" "%~dp0AC Mirror.spec"
if errorlevel 1 exit /b 1
dir "%~dp0dist\AC Mirror.exe"
if not "%1"=="--nopause" pause
endlocal
