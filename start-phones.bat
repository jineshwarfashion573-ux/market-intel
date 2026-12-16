@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
start "" /min cmd /c "timeout /t 2 >nul & start http://localhost:8000"
echo Market Intel is running. Keep this window open. Phones must be on the same Wi-Fi. Close it to stop.
%PY% serve.py --lan
pause
