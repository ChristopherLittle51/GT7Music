# SPDX-License-Identifier: GPL-2.0-only
"""FEAT-GT7-918: build a shareable mod from source, without a game installation."""

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from multi.catalog import LABELS

base = Path(__file__).resolve().parent
for script in ("multi/check.py", "build_engine.py"):
    subprocess.run([sys.executable, script], cwd=base, check=True)
(base / "scenes.json").write_text(json.dumps(LABELS, indent=2), encoding="utf-8")
if shutil.which("mcs"):
    subprocess.run(["mcs", "@build-panel.rsp"], cwd=base, check=True)
elif (
    not (base / "GT7Music.Settings.dll").exists()
    or (base / "GT7Music.Settings.dll").stat().st_mtime
    < (base / "Settings.cs").stat().st_mtime
):
    raise SystemExit(
        "Install Mono mcs or first compile Settings.cs with @build-panel.rsp."
    )
files = [
    "mod.json",
    "scenes.json",
    "GT7Music.Settings.dll",
    "Settings.cs",
    "build-panel.rsp",
    "with-manager.sh",
    "manager.py",
    "credits.py",
    "README.md",
    "Start.cmd",
    "setup.cmd",
    "start.sh",
    "library.py",
    "install.py",
    "requirements.txt",
    "engine/manifest.json",
    "engine/music.bin",
    "multi/portable.py",
    "multi/catalog.py",
    "multi/check.svg",
    "build_engine.py",
    "credits.S",
    "credits_test.S",
    "transport.S",
    "transport_test.S",
    "multi/check.py",
    "multi/playlist.c",
    "multi/policies.c",
    "multi/test.c",
    "test_library.py",
    "package.py",
]
with zipfile.ZipFile(
    base / "GT7Music.zip", "w", compression=zipfile.ZIP_DEFLATED
) as archive:
    for name in sorted(files + ["LICENSE"]):
        source = base / name
        if source.is_symlink() or not source.resolve().is_relative_to(base):
            raise ValueError("Expected files in the music directory")
        dest = "mods/CUSA24769/GT7Music/" + name
        if source.suffix == ".cmd":
            archive.writestr(
                dest,
                source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"),
            )
        else:
            archive.write(source, dest)
