@echo off
setlocal
cd /d "%~dp0"
echo VoltGuardian AI - local simulated network
docker compose version >nul 2>&1
if errorlevel 1 goto missing
if exist .env goto start
node -e "const r=require('node:crypto').randomBytes;require('node:fs').writeFileSync('.env','JWT_SECRET='+r(32).toString('hex')+'\nPOSTGRES_PASSWORD='+r(20).toString('hex')+'\nDEMO_PASSWORD=VoltDemo!42\n',{flag:'wx'})" 2>nul
if exist .env goto start
python scripts/setup.py
if not exist .env goto missing
:start
echo Starting services. Initial installation downloads open-source packages and images.
docker compose up -d --build --wait --wait-timeout 600
if errorlevel 1 goto failed
echo Dashboard http://127.0.0.1:3017
echo Sign in as admin, partner, tech1, tech2 or driver.
echo Default demo password is VoltDemo!42
start "" "http://127.0.0.1:3017"
exit /b 0
:missing
echo Install Docker with Compose v2 and either Node.js or Python. See README.md.
pause
exit /b 1
:failed
docker compose ps
echo Check that Docker is running and ports 3017 and 8017 are free. See README.md for native setup.
pause
exit /b 1
