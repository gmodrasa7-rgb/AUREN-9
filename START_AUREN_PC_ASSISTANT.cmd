@echo off
setlocal EnableExtensions
chcp 65001 >nul
title AUREN PC Assistant

set "AUREN_SCRIPT=%~dp0tools\windows\auren_local_assistant.py"
if not exist "%AUREN_SCRIPT%" (
  echo [ERROR] AUREN assistant script not found:
  echo "%AUREN_SCRIPT%"
  echo Extract the complete repository ZIP, then run this file from its root folder.
  pause
  exit /b 2
)

set "AUREN_PY=C:\sd.webui\system\python\python.exe"
if not exist "%AUREN_PY%" set "AUREN_PY="
if not defined AUREN_PY (
  where python >nul 2>nul
  if errorlevel 1 (
    echo [ERROR] Python was not found. No Python environment was changed.
    pause
    exit /b 3
  )
  set "AUREN_PY=python"
)

echo [AUREN] Python: %AUREN_PY%
echo [AUREN] Script: %AUREN_SCRIPT%
echo [AUREN] Starting local assistant. Keep this window open.
"%AUREN_PY%" -u "%AUREN_SCRIPT%"
set "AUREN_EXIT=%ERRORLEVEL%"
if not "%AUREN_EXIT%"=="0" (
  echo.
  echo [ERROR] AUREN exited with code %AUREN_EXIT%.
  pause
)
exit /b %AUREN_EXIT%
