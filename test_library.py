# SPDX-License-Identifier: GPL-2.0-only
"""Temporary GUI library + actual offline build, leaving the playable runtime alone."""

import hashlib
import json
import subprocess
import os
import shutil
import struct
import sys
import tempfile
import wave
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pefile
from PyQt6.QtTest import QTest

from library import Library, QApplication, QCheckBox, lib

app = QApplication([])
from PyQt6.QtWidgets import QMessageBox

QMessageBox.warning = lambda parent, title, msg: print(title, msg, flush=True)
with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    tmp = base / "mods/CUSA24769/GT7Music"
    tmp.mkdir(parents=True)
    shutil.copy(Path(sys.argv[1]) / lib.GAME, base / lib.GAME)
    (base / "RyGTLauncher.exe").touch()
    (base / "CUSA24769.RyGT.ini").write_text("online=0")
    for src in lib.BASE.glob("*.py"):
        shutil.copy(src, tmp)
    shutil.copytree(lib.BASE / "multi", tmp / "multi")
    shutil.copytree(lib.BASE / "engine", tmp / "engine")
    rt = tmp / "runtime"
    lib.BASE = tmp
    lib.SONGS = tmp / "songs.json"
    lib.save([])
    files = []
    for i in range(4):
        path = tmp / f"Test {i}.wav"
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 44100, 0, "NONE", ""))
            out.writeframes(bytes((i + 1) * 4410))
        files.append(str(path))
    tagged = tmp / "Tagged.ogg"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", files[0], "-metadata", "title=Tést",
         "-metadata", "artist=Performer", str(tagged)], check=True
    )
    request = {"job": "test", "paths": [str(tagged), files[0], str(tmp / "missing")]}
    (tmp / ".credits-input").write_text(json.dumps(request), encoding="utf-8")
    subprocess.run([sys.executable, str(tmp / "credits.py")], check=True)
    assert json.loads((tmp / ".credits-output").read_text(encoding="utf-8")) == {
        "job": "test",
        "songs": [{"title": "Tést", "artist": "Performer"},
                  {"title": "Test 0", "artist": ""}, None],
    }
    w = Library()
    w.show()
    w.import_files(files + files)
    assert len(w.rows) == 4

    def toggle(row, col):
        w.table.cellWidget(row, col).findChild(QCheckBox).click()

    for col in range(3, 2 + len(lib.SCENES)):
        toggle(0, col)
    toggle(1, 2)
    w.table.item(0, 0).setText("A “title”")
    w.table.item(0, 1).setText("Tést Artist")
    w.table.selectRow(3)
    w.mark(False)
    w.table.selectRow(2)
    w.move(-1)
    w.close()
    w = Library()
    w.show()
    assert w.rows[0]["scenes"] == ["menus"] and w.rows[1]["scenes"] == list(lib.SCENES)
    assert w.rows[2]["scenes"] == list(lib.SCENES[1:]) and not w.rows[3]["scenes"]
    w.table.selectRow(3)
    w.remove()
    assert Path(files[3]).exists()

    def apply():
        w.build()
        for _ in range(500):
            if not w.process:
                break
            QTest.qWait(20)
        assert w.status.text() == "Applied. Choose GT7Music on Play in RyGT.", w.log
        assert not (rt / "mods").exists()
        with (
            (base / lib.GAME).open("rb") as source,
            (rt / lib.GAME).open("rb") as result,
        ):
            assert (tmp / "profile.txt").read_text().splitlines() == [
                "RyGT-Profile-1",
                hashlib.file_digest(source, "sha256").hexdigest(),
                hashlib.file_digest(result, "sha256").hexdigest(),
            ]
        p = pefile.PE(str(rt / lib.GAME), fast_load=True)
        raw = p.sections[-1].get_data()

        def string(offset):
            return raw[offset:].split(b"\0")[0].decode()

        def group(i):
            start, n = struct.unpack_from("<II", raw, i * 8)
            return [
                tuple(map(string, struct.unpack_from("<III", raw, lib.HEADER + 12 * k)))
                for k in range(start, start + n)
            ]

        return [group(i) for i in range(len(lib.SCENES))]

    w.pages.setCurrentIndex(1)
    assert not w.table.isColumnHidden(9) and w.table.isColumnHidden(2)
    menus, races, replays, pre, auto, garage, other, *locations = apply()
    assert all(group == races for group in locations)
    w.policies["brand"][0].setCurrentIndex(2)
    locations[0] = []
    assert races == pre == auto == garage == other
    w.policies["pre_race"][0].setCurrentIndex(2)
    w.policies["replays"][0].setCurrentIndex(2)
    assert apply() == [menus, races, [], [], auto, garage, other, *locations]
    w.policies["replays"][0].setCurrentIndex(0)
    assert menus[0][1:] == ("A “title”", "Tést Artist")
    assert [r[1] for r in races] == ["Test 2", "Test 1"] and races == replays
    assert menus[1] == races[0]
    for path, *_ in menus + races:
        with wave.open(str(rt / lib.AUDIO / Path(path).name), "rb") as f:
            assert f.getnchannels() == 2 and f.getframerate() == 48000
    w.policies["menus"][0].setCurrentIndex(1)
    w.policies["replays"][1].setChecked(True)
    w.close()
    w = Library()
    w.show()
    assert w.policies["pre_race"][0].currentIndex() == 2
    assert w.policies["menus"][0].currentIndex() == 1
    assert (
        w.policies["replays"][1].isChecked() and not w.policies["menus"][1].isChecked()
    )
    assert not w.policies["races"][0].currentIndex()
    w.table.selectAll()
    w.mark(False)
    assert apply() == [[] for _ in lib.SCENES]
    print(
        "GUI import, deduplication, persistence, conversion, native catalog and empty scenes passed"
    )
