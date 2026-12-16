@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
start "" /min cmd /c "timeout /t 2 >nul & start http://localhost:8000"
echo Market Intel is running. Leave this window open. Close it to stop.
%PY% serve.py
pause
