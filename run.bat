@echo off
REM Windows: double-click to start the app, then open http://localhost:8000
cd /d "%~dp0backend"
python -m uvicorn app:app --port 8000
pause
