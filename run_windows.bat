@echo off
setlocal
cd /d "%~dp0"
echo Checking Python launcher...
py --version
if errorlevel 1 (
  echo Python launcher was not found. Install Python from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -m venv .venv
  if errorlevel 1 goto failed
)
echo Installing or updating dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Starting app at http://127.0.0.1:5000
".venv\Scripts\python.exe" app.py
pause
exit /b 0
:failed
echo.
echo Setup failed. Please copy the error above and share it for troubleshooting.
pause
exit /b 1
