@echo off
cd /d "%~dp0"
where ffmpeg >nul 2>&1 || goto tools
where ffprobe >nul 2>&1 || goto tools
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || goto failed
)
.venv\Scripts\python.exe -c "import PyQt6,pefile" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt || goto failed
.venv\Scripts\python.exe library.py || goto failed
exit /b 0
:tools
echo Install FFmpeg with ffprobe on PATH, then reopen this file.
:failed
echo Check README.md for setup requirements.
pause
exit /b 1
