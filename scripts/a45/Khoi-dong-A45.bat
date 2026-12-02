@echo off
rem Khoi dong site Frappe CRM (project Docker rieng: cellphones-c360-source) va mo trinh duyet.
rem Khong xoa du lieu. Can Docker Desktop dang chay.
setlocal
set "ROOT=%~dp0..\.."
set "COMPOSE=%ROOT%\deployment\cellphones-c360\docker-compose.yml"
set "URL=http://crm.localhost:8001/crm/customer360/CUST-00009"

docker info >nul 2>&1
if errorlevel 1 (
  echo [LOI] Docker Desktop chua chay. Hay mo Docker Desktop, doi bieu tuong xanh, roi chay lai file nay.
  pause
  exit /b 1
)

if not exist "%ROOT%\deployment\cellphones-c360\.env" (
  echo [LOI] Thieu file deployment\cellphones-c360\.env ^(chua cai moi truong^). Xem START_HERE.md.
  pause
  exit /b 1
)

echo Dang khoi dong he thong...
docker compose --project-name cellphones-c360-source -f "%COMPOSE%" up -d
if errorlevel 1 (
  echo [LOI] Khong khoi dong duoc. Xem thong bao phia tren.
  pause
  exit /b 1
)

echo Dang doi website san sang ^(toi da 3 phut^)...
set /a TRIES=0
:wait
powershell -NoProfile -Command "try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 http://localhost:8001/api/method/ping -Headers @{Host='crm.localhost:8001'}).StatusCode } catch { 0 }" | findstr /b "200" >nul
if not errorlevel 1 goto ready
set /a TRIES+=1
if %TRIES% geq 36 (
  echo [CANH BAO] Website chua phan hoi. Thu mo %URL% sau 1-2 phut.
  goto open
)
timeout /t 5 /nobreak >nul
goto wait

:ready
echo San sang.
:open
start "" "%URL%"
echo.
echo Dia chi: %URL%
echo Dang nhap: Administrator ^(mat khau xem trong START_HERE.md^).
echo De tat he thong: chay Tat-A45.bat
pause
