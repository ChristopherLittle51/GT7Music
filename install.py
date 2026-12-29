# SPDX-License-Identifier: GPL-2.0-only
"""Install the original music engine into a disposable local offline game copy."""

import hashlib
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path

import pefile
from PyQt6.QtCore import QLockFile

from multi.catalog import (
    AUDIO,
    BASE,
    GAME,
    ROOT,
    load,
    load_locations,
    options,
    pack,
    prepare,
)
from multi.portable import offline, original, seed

os.chdir(BASE)
load_locations()
lock = QLockFile(str(BASE / ".install.lock"))
if not lock.tryLock():
    raise SystemExit("Another music build is running.")
if os.name == "nt":
    running = (
        b"gran turismo 7.exe"
        in subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"]).lower()
    )
else:
    running = (
        subprocess.run(
            ["pgrep", "-if", "Gran Turismo 7[.]exe$"],
            check=False,
            stdout=subprocess.DEVNULL,
        ).returncode
        == 0
    )
if running:
    raise SystemExit("Exit GT7 before applying changes.")
root = ROOT
src = original()
game = GAME
data = bytearray((src / game).read_bytes())
supported = "e8ef0c3f791037f6ae45f8a5ace2f328ff6041824fa7041d1578d33c49f6fa1c"
if hashlib.sha256(data).hexdigest() != supported:
    raise SystemExit(
        "Unsupported executable. This release requires the matching offline RyGT 92e3fb93 GT7 1.73 build."
    )
offline(src)
manifest = json.loads(Path("engine/manifest.json").read_text())
symbols = manifest["symbols"]
routine = Path("engine/music.bin").read_bytes()
if hashlib.sha256(routine).hexdigest() != manifest["sha256"]:
    raise SystemExit("Music engine file is damaged.")
pe = pefile.PE(data=bytes(data), fast_load=True)
opt = pe.OPTIONAL_HEADER
code = opt.SizeOfImage
if code != manifest["code"]:
    raise SystemExit("Unexpected executable layout.")
state = code + 4096
targets = {
    "select_song": 0x25737D0,
    "read_pad": 0x3FD5DD0,
    "stock": 0x256FC40,
    "stock_fade": 0x25701A0,
}
print("Checking the offline runtime…", flush=True)
seed(src)
offline(root)
items = prepare(load(), root / AUDIO, lambda msg: print(msg, flush=True))
tracks = pack(items, options())
if not (len(routine) <= 4096 and symbols["credits"] == code):
    raise ValueError("Incompatible GT7 engine or executable layout.")
if not (
    opt.SectionAlignment == 4096 and opt.FileAlignment == 512 and len(data) % 512 == 0
):
    raise ValueError("Incompatible GT7 engine or executable layout.")
pos = pe.sections[-1].get_file_offset() + 40
sections = 3
if not (
    pos + sections * 40 <= opt.SizeOfHeaders
    and not any(data[pos : pos + sections * 40])
):
    raise ValueError("Incompatible GT7 engine or executable layout.")


def section(offset, name, size, rva, length, ptr, flags):
    struct.pack_into(
        "<8sIIIIIIHHI", data, offset, name, size, rva, length, ptr, 0, 0, 0, 0, flags
    )


def aligned(size, unit):
    return (size + unit - 1) // unit * unit


raw = aligned(len(routine), 512)
state_size = 328
section(pos, b".music", len(routine), code, raw, len(data), 0x60000020)
section(pos + 40, b".playing", state_size, state, 0, 0, 0xC0000080)
data.extend(routine.ljust(raw, b"\0"))
size = aligned(len(tracks), 512)
section(pos + 80, b".tracks", len(tracks), state + 4096, size, len(data), 0x40000040)
data.extend(tracks.ljust(size, b"\0"))
for header, key, increment in [
    (pe.FILE_HEADER, "NumberOfSections", sections),
    (opt, "SizeOfImage", 8192 + aligned(len(tracks), 4096)),
    (opt, "SizeOfInitializedData", aligned(len(tracks), 512)),
    (opt, "SizeOfCode", raw),
    (opt, "SizeOfUninitializedData", state_size),
]:
    struct.pack_into(
        "<H" if key == "NumberOfSections" else "<I",
        data,
        header.get_field_absolute_offset(key),
        getattr(header, key) + increment,
    )


def branch(start, end, opcode, target):
    if not (pe.get_offset_from_rva(start) == start):
        raise ValueError("Incompatible GT7 engine or executable layout.")
    data[start:end] = (bytes([opcode]) + struct.pack("<i", target - start - 5)).ljust(
        end - start, b"\x90"
    )


branch(0x2576AA6, 0x2576AD0, 0xE8, code)
sites = {0x25733F3: ("mix_request", "stock"), 0x25734AF: ("mix_fade", "stock_fade")}
for address in [0x2573727, 0x2576101]:
    sites[address] = ("step", "select_song")
for address in [0xA6C18B, 0x34815EE, 0x3482E24]:
    sites[address] = ("read_music_pad", "read_pad")
for address, (handler, target_name) in sites.items():
    if not (
        data[address] == 0xE8
        and address + 5 + struct.unpack_from("<i", data, address + 1)[0]
        == targets[target_name]
    ):
        raise ValueError("Incompatible GT7 engine or executable layout.")
    branch(address, address + 5, 0xE8, symbols[handler])
test = pefile.PE(data=bytes(data), fast_load=True)
if not (
    test.get_data(code, len(routine)) == routine
    and test.get_section_by_rva(state).VirtualAddress == state
):
    raise ValueError("Incompatible GT7 engine or executable layout.")
if not (test.get_data(state + 4096, len(tracks)) == tracks):
    raise ValueError("Incompatible GT7 engine or executable layout.")

with tempfile.TemporaryDirectory(dir=BASE) as staging:
    out = Path(staging) / game
    out.write_bytes(data)
    out.chmod(0o755)
    marker = Path(staging) / "profile.txt"
    marker.write_text(
        "RyGT-Profile-1\n" + supported + "\n" + hashlib.sha256(data).hexdigest() + "\n",
        encoding="ascii",
    )
    out.replace(root / game)
    marker.replace(BASE / "profile.txt")
print("Applied music library.")
