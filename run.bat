@echo off
cd /d "%~dp0"
echo ==================================================
echo   Starting DocVerify AI - Forensic Verification
echo ==================================================
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating Python virtual environment...
    python -m venv .venv
)
echo [2/3] Installing required packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip -q
".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
echo [3/3] Launching Flask server at http://127.0.0.1:5000 ...
start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" app.py
pause
