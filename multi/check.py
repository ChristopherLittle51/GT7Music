# SPDX-License-Identifier: GPL-2.0-only
import os
import random
import struct
import subprocess
import tempfile
from pathlib import Path

from catalog import BASE, HEADER, SCENES, pack

os.chdir(BASE)

# Exercise the card strings read by GT7 without changing the stored metadata.
for metadata, expected in [
    ({}, "unknown"),
    ({"artist": None}, "unknown"),
    ({"artist": ""}, "unknown"),
    ({"artist": " \t "}, "unknown"),
    ({"artist": "  Tést Artist  "}, "Tést Artist"),
]:
    song = {"file": "card.wav", "title": "Track", "scenes": ["menus"], **metadata}
    card = pack([song])
    _, title, artist = struct.unpack_from("<III", card, HEADER)
    assert card[title:].split(b"\0", 1)[0] == b"Track"
    assert card[artist:].split(b"\0", 1)[0].decode() == expected
    assert song.get("artist") == metadata.get("artist")
print("Now Playing title and artist fallbacks passed")

with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    files = []
    for i in range(16):
        files.append(
            {
                "title": f"Song {i}",
                "artist": "Test artist",
                "file": f"audio{i}.wav",
                "scenes": [s for n, s in enumerate(SCENES[:3]) if i & (1 << n)],
            }
        )
    (tmp / "test.raw").write_bytes(pack(files))
    (tmp / "test.S").write_text(
        f'.section .rodata\n.global catalog\ncatalog: .incbin "{tmp}/test.raw"\n.section .note.GNU-stack,"",@progbits\n'
    )
    subprocess.run(
        [
            "gcc",
            "-DMULTI",
            "-O2",
            "-o",
            tmp / "test",
            "multi/test.c",
            "multi/playlist.c",
            "transport_test.S",
            "credits_test.S",
            "transport.S",
            "credits.S",
            tmp / "test.S",
        ],
        check=True,
    )
    subprocess.run([tmp / "test"], check=True)
with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    for t in files:
        t["scenes"] = list(SCENES)
    prefs = {
        "menus": {"only": True},
        "replays": {"only": True},
        "gt_auto": {"disabled": True},
    }
    raw = pack(files[:3], prefs)
    (tmp / "test.raw").write_bytes(raw)
    (tmp / "test.S").write_text(
        f'.section .rodata\n.global catalog\ncatalog: .incbin "{tmp}/test.raw"\n.section .note.GNU-stack,"",@progbits\n'
    )
    subprocess.run(
        [
            "gcc",
            "-O2",
            "-o",
            tmp / "test",
            "multi/policies.c",
            "multi/playlist.c",
            tmp / "test.S",
        ],
        check=True,
    )
    subprocess.run([tmp / "test"], check=True)
    assert pack([], prefs)[: 8 * len(SCENES)] == bytes(8 * len(SCENES))
    prefs["menus"]["shuffle"] = True
    raw = pack(files, prefs, random.Random(7))

    def titles(scene):
        start, n = struct.unpack_from("<II", raw, 8 * scene)
        return [
            raw[struct.unpack_from("<I", raw, HEADER + 4 + i * 12)[0] :].split(b"\0")[0]
            for i in range(start, start + (n & 0x7FFFFFFF))
        ]

    assert titles(0) != titles(1) == titles(2) and sorted(titles(0)) == sorted(
        titles(1)
    )
    print("Shuffle isolation, no duplicate slots and empty scenes passed")
