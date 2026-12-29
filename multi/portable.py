# SPDX-License-Identifier: GPL-2.0-only
"""FEAT-GT7-918: prepare the private runtime beside the editor, excluding other profiles."""

import shutil
import tempfile
from pathlib import Path

from .catalog import AUDIO, BASE, GAME, ROOT


def original():
    source = BASE.parents[2]
    if (
        BASE != source / "mods" / "CUSA24769" / "GT7Music"
        or not (source / "RyGTLauncher.exe").is_file()
    ):
        raise ValueError("Extract the entire mods folder beside RyGTLauncher.exe.")
    return source


def offline(root):
    lines = (
        (root / "CUSA24769.RyGT.ini")
        .read_text(encoding="utf-8-sig", errors="replace")
        .splitlines()
    )
    flags = [
        x.strip() for x in lines if x.lower().partition("=")[0].strip() == "online"
    ]
    if flags != ["online=0"]:
        raise ValueError("Select Offline in RyGT before applying music.")


def check_copy(folder, source):
    for rel in (GAME, "CUSA24769.RyGT.ini", AUDIO, *AUDIO.parents):
        path = folder / rel
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError("Cannot isolate linked game, settings or save paths.")
    if not (folder / GAME).is_file() or (folder / GAME).samefile(source / GAME):
        raise ValueError("Expected an independent music runtime.")


def seed(source):
    if ROOT.is_symlink():
        raise ValueError("A private runtime directory is required.")
    if ROOT.exists():
        check_copy(ROOT, source)
        return
    exclude = {
        "mods",
        "Photos",
        "temp",
        "temp0",
        "logs",
        "convert",
        "shaders",
        "RyGTLauncher.exe",
    }

    def skip(folder, names):
        if Path(folder) != source:
            return []
        return [name for name in names if name in exclude or ".previous-" in name]

    with tempfile.TemporaryDirectory(dir=BASE) as d:
        target = Path(d) / "copy"
        shutil.copytree(source, target, ignore=skip, symlinks=True)
        check_copy(target, source)
        for rel in ("logs/CUSA24769", "shaders", "temp", "temp0"):
            (target / rel).mkdir(parents=True, exist_ok=True)
        target.rename(ROOT)
