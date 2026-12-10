@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist "BarFlow.exe" (
    echo BarFlow.exe ausente. Extraia todos os arquivos do pacote Windows.
    if not defined BARFLOW_NO_PAUSE pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar_windows.ps1" -PacoteDesktop
set "RESULTADO=%ERRORLEVEL%"
if not defined BARFLOW_NO_PAUSE pause
exit /b %RESULTADO%
