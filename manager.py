# SPDX-License-Identifier: GPL-2.0-only
"""Run the normal Proton launcher while servicing local import and Apply requests."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QLockFile

from multi.portable import original

base = Path(__file__).resolve().parent
alive = base / ".manager-alive"
request = base / ".apply-request"
result = base / ".apply-result"


def publish(text):
    temp = base / ".apply-result.tmp"
    temp.write_text(text, encoding="utf-8")
    temp.replace(result)


def serve(command):
    original()
    if not command:
        raise SystemExit("Pass the normal RyGT launcher command after with-manager.sh.")
    lock = QLockFile(str(base / ".manager.lock"))
    if not lock.tryLock():
        raise SystemExit("The music manager is already running.")
    request.unlink(missing_ok=True)
    result.unlink(missing_ok=True)
    app = subprocess.Popen(command)
    task = None
    try:
        while app.poll() is None or task is not None:
            alive.touch()
            if task is None and request.exists():
                try:
                    token = json.loads(request.read_text(encoding="utf-8"))
                except ValueError:
                    token = None
                request.unlink(missing_ok=True)
                if isinstance(token, str) and re.fullmatch(r"(credits-)?[a-f0-9]{32}", token):
                    # The request is only a correlation ID. Never run a supplied command.
                    script = "credits.py" if token.startswith("credits-") else "install.py"
                    task = subprocess.Popen([sys.executable, script], cwd=base)
            if task is not None and task.poll() is not None:
                publish(
                    token
                    + "\n"
                    + (
                        "OK"
                        if task.returncode == 0
                        else "Build failed. See launcher terminal for details."
                    )
                )
                task = None
            time.sleep(0.35)
    finally:
        alive.unlink(missing_ok=True)
        lock.unlock()
    return app.wait()


if __name__ == "__main__":
    sys.exit(serve(sys.argv[1:]))
