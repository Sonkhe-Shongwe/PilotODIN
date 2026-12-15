@echo off
setlocal
cd /d "%~dp0"
py -3 -I -B -u dev.py validate
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo Bridge stopped or validation failed. Preserve all receipts; do not run the old direct runner.
pause
exit /b %RC%
