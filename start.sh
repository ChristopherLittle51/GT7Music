#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || { echo 'Install ffmpeg and ffprobe on PATH.'; exit 1; }
if python3 -c 'import PyQt6,pefile' 2>/dev/null; then exec python3 library.py; fi
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -c 'import PyQt6,pefile' 2>/dev/null || .venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python library.py
