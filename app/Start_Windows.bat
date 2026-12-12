@echo off
title MJS Studio v7.21
cd /d "%~dp0"
echo ===============================================
echo   MJS Studio v7.21 - Muhammad Javaid Soomro
echo   Ready to use - no setup needed
echo ===============================================
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3 is needed. Install it free from python.org,
  echo tick "Add Python to PATH", then open this file again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo First run: preparing the studio ^(one time, a few minutes^)...
  %PY% -m venv .venv
)
echo Checking components...
".venv\Scripts\python.exe" -m pip install -q --prefer-binary "faster-whisper==1.2.1" "av>=14,<19" imageio-ffmpeg certifi edge-tts
echo Opening MJS Studio in your browser...
echo Keep this window open while you work. Close it to stop the studio.
".venv\Scripts\python.exe" app.py
pause
