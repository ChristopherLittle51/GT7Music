# SPDX-License-Identifier: GPL-2.0-only
"""Read local audio tags for the launcher without modifying the saved library."""

import json
import subprocess
from pathlib import Path

from multi.catalog import inspect_song

base = Path(__file__).resolve().parent


def credits(path):
    try:
        file = Path(path)
        if file.is_absolute() and file.is_file():
            song = inspect_song(file)
            return {"title": song["title"], "artist": song["artist"]}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


if __name__ == "__main__":
    request = base / ".credits-input"
    batch = json.loads(request.read_text(encoding="utf-8"))
    request.unlink()
    result = [credits(path) for path in batch["paths"]]
    (base / ".credits-output").write_text(
        json.dumps({"job": batch["job"], "songs": result}), encoding="utf-8"
    )
