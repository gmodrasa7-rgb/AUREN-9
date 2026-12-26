@echo off
setlocal
chcp 65001 >nul
set "AUREN_PY=C:\sd.webui\system\python\python.exe"
if exist "%AUREN_PY%" (
  "%AUREN_PY%" "%~dp0auren_local_assistant.py"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python을 찾지 못했습니다. 기존 Python을 변경하거나 설치하지 않았습니다.
    pause
    exit /b 1
  )
  python "%~dp0auren_local_assistant.py"
)
if errorlevel 1 pause
