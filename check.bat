@echo off
cd /d "%~dp0"
title stem2score check
if not exist ".venv\Scripts\python.exe" (
  echo stem2score is not installed yet. Please double-click setup.bat first.
  pause
  exit /b 1
)
set PYTHONUTF8=1
".venv\Scripts\python.exe" doctor.py
pause
