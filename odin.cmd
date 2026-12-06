@echo off
setlocal
set "ODIN_PY=%LOCALAPPDATA%\PilotODIN-C5\venv\Scripts\python.exe"
if not exist "%ODIN_PY%" (
    echo Retained Python environment not found. No installation attempted.
    exit /b 1
)
"%ODIN_PY%" -I -B "%~dp0tools\odin_qa.py" %*
exit /b %ERRORLEVEL%
