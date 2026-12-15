@echo off
setlocal
cd /d "%~dp0"
title stem2score setup
echo ==========================================================
echo   stem2score setup  (takes 10-20 minutes the first time)
echo ==========================================================
echo.

rem ---- 1. Find Python 3.11 (3.12 / 3.10 also work) -------------------------
set "PYCMD="
for %%V in (3.11 3.12 3.10) do (
  if not defined PYCMD (
    py -%%V -c "import sys" >nul 2>&1 && set "PYCMD=py -%%V"
  )
)
if not defined PYCMD if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set PYCMD="%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not defined PYCMD (
  echo [1/4] Python 3.11 not found. Installing it with winget...
  winget install -e --id Python.Python.3.11 --accept-source-agreements --accept-package-agreements
  py -3.11 -c "import sys" >nul 2>&1 && set "PYCMD=py -3.11"
)
if not defined PYCMD if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set PYCMD="%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not defined PYCMD (
  echo.
  echo Could not find or install Python 3.11.
  echo Please install it from:
  echo   https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe
  echo then run setup.bat again.
  goto :fail
)
echo [1/4] Using Python: %PYCMD%

rem ---- 2. Virtual environment (recreate if it uses the wrong version) --------
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>&1
  if errorlevel 1 (
    echo [2/4] Existing .venv uses an unsupported Python version. Recreating it...
    rmdir /s /q .venv
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo [2/4] Creating virtual environment...
  %PYCMD% -m venv .venv
  if errorlevel 1 goto :fail
) else (
  echo [2/4] Virtual environment already exists.
)
set "VPY=.venv\Scripts\python.exe"
set PYTHONUTF8=1

rem ---- 3. Packages -----------------------------------------------------------
echo [3/4] Installing packages. This downloads about 1GB, please wait...
"%VPY%" -m pip install --upgrade pip
if errorlevel 1 goto :fail
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
"%VPY%" -m pip install --no-deps basic-pitch==0.4.0
if errorlevel 1 goto :fail

rem ---- 4. Self check ---------------------------------------------------------
echo.
echo [4/4] Checking the installation (downloads the separation model the first time)...
"%VPY%" doctor.py
if errorlevel 1 goto :fail

echo.
echo ==========================================================
echo   Setup complete!  Double-click run.bat to start.
echo ==========================================================
pause
exit /b 0

:fail
echo.
echo ==========================================================
echo   Setup failed. Please copy the error messages above
echo   (or take a screenshot) and send them.
echo ==========================================================
pause
exit /b 1
