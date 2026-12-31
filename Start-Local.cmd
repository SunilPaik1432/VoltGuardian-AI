@echo off
setlocal
cd /d "%~dp0"
set "NEXT_TELEMETRY_DISABLED=1"
set "PIP_CACHE_DIR=%CD%\.cache\pip"
set "npm_config_cache=%CD%\.cache\npm"
if not exist ".cache" mkdir ".cache"
set "TEMP=%CD%\.cache"
set "TMP=%CD%\.cache"
if not exist ".runtime\Scripts\python.exe" python -m venv .runtime
if not exist ".runtime\Scripts\python.exe" goto failed
".runtime\Scripts\python.exe" scripts\setup.py
if errorlevel 1 goto failed
".runtime\Scripts\python.exe" -c "import fastapi,uvicorn,langgraph,sqlalchemy,argon2,jwt,redis,psycopg,httpx" 2>nul
if errorlevel 1 (
  ".runtime\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
if not exist "web\node_modules\next\dist\bin\next" (
  call npm --prefix web ci
  if errorlevel 1 goto failed
)
if not exist "web\.next\BUILD_ID" (
  call npm --prefix web run build
  if errorlevel 1 goto failed
)
".runtime\Scripts\python.exe" scripts\serve_local.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check that Python 3.12 and Node.js 22+ with npm are installed and the demo ports are free.
echo Open VoltGuardian-Demo.html for the offline walkthrough.
pause
exit /b 1
