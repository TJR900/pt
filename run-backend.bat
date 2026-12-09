@echo off
cd /d "%~dp0"
echo Starting Prayer Time API on port 3000
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 3000
) else (
    python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 3000
)
pause
