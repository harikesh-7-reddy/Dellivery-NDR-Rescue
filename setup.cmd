@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python deploy_ndr_rescue.py --local
) else (
  py -3 deploy_ndr_rescue.py --local
)
if errorlevel 1 pause

