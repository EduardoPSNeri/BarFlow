@echo off
setlocal
cd /d "%~dp0"
title BarFlow - Instalador Windows
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar_windows.ps1"
set "RESULTADO=%ERRORLEVEL%"
echo.
if not "%RESULTADO%"=="0" (
  echo [ERRO] Instalacao nao concluida. Codigo: %RESULTADO%
) else (
  echo [OK] Instalacao finalizada. Abra BarFlow.exe na pasta da instalacao.
)
if not defined BARFLOW_NO_PAUSE pause
exit /b %RESULTADO%
