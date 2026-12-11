@echo off
setlocal
cd /d "%~dp0"
title BarFlow - Instalador Windows
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar_windows.ps1"
set "RESULTADO=%ERRORLEVEL%"
if "%RESULTADO%"=="0" exit /b 0
echo.
echo [ERRO] Instalacao nao concluida. Codigo: %RESULTADO%
if not defined BARFLOW_NO_PAUSE pause
exit /b %RESULTADO%
