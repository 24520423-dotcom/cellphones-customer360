@echo off
rem Tat he thong Frappe CRM. Chi DUNG container, KHONG xoa du lieu (khong dung "down -v").
setlocal
set "ROOT=%~dp0..\.."
set "COMPOSE=%ROOT%\deployment\cellphones-c360\docker-compose.yml"

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop khong chay, khong co gi de tat.
  pause
  exit /b 0
)

docker compose --project-name cellphones-c360-source -f "%COMPOSE%" stop
echo.
echo Da tat. Du lieu van duoc giu. Muon bat lai: chay Khoi-dong-A45.bat
pause
