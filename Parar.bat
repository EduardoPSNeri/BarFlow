@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Execute Instalar.bat primeiro.
    if not defined BARFLOW_NO_PAUSE pause
    exit /b 1
)
".venv\Scripts\python.exe" -m scripts.desktop stop
set "RESULTADO=%ERRORLEVEL%"
if not defined BARFLOW_NO_PAUSE pause
exit /b %RESULTADO%
