@echo off
cd /d "%~dp0"
title stem2score
if not exist ".venv\Scripts\python.exe" (
  echo stem2score is not installed yet. Please double-click setup.bat first.
  pause
  exit /b 1
)
set PYTHONUTF8=1
echo Starting stem2score... your browser will open automatically.
echo   Address: http://127.0.0.1:7860
echo   To quit: close this window.
echo.
".venv\Scripts\python.exe" app.py
echo.
echo stem2score stopped. If you saw an error above, please send a screenshot.
pause
