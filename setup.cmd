@echo off
cd /d "%~dp0"
where ffmpeg >nul 2>&1 || goto failed
where ffprobe >nul 2>&1 || goto failed
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || goto failed
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto failed
echo Ready. Open Settings - Mods in RyGT.
pause
exit /b 0
:failed
echo Check Python 3.11+, pip, FFmpeg and ffprobe on PATH.
pause
exit /b 1
