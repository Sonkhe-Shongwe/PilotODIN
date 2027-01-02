@echo off
setlocal
if "%~1"=="" goto help
if /i "%~1"=="help" goto help
set "ODIN_PY=%LOCALAPPDATA%\PilotODIN-C5\venv\Scripts\python.exe"
if not exist "%ODIN_PY%" (
    echo Retained Python environment not found. No installation attempted.
    exit /b 1
)
if /i "%~1"=="plan" goto plan
echo Historical C5 QA sandbox command - not the current migration candidate.
"%ODIN_PY%" -I -B "%~dp0tools\odin_qa.py" %*
exit /b %ERRORLEVEL%

:plan
if "%~2"=="" goto usage
if "%~3"=="" goto usage
if not "%~4"=="" goto usage
"%ODIN_PY%" -I -B -c "import sys,runpy; sys.path.insert(0,sys.argv[1]); sys.argv=sys.argv[2:]; runpy.run_path(sys.argv[0],run_name='__main__')" "%~dp0tools" "%~dp0tools\rapid_hybrid_plan.py" --expected-head "%~2" --target "%~3" --task source
exit /b %ERRORLEVEL%

:usage
echo Usage: odin plan EXACT_LIVE_HEAD EXACT_CANDIDATE
exit /b 1

:help
echo PilotODIN local-first development
echo   odin plan EXACT_LIVE_HEAD EXACT_CANDIDATE   Read-only source plan
echo   odin status / runs / logs                  Historical C5 QA receipts
echo   Historical init, sync and test are held during migration.
echo   Read docs\PILOTODIN_P4_CODEX_LOCAL_HANDOFF_CURRENT.md for the active route.
echo   No build or launch authority is granted.
exit /b 0
