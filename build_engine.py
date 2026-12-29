# SPDX-License-Identifier: GPL-2.0-only
# Rebuild the portable engine on x86-64 Linux with GCC and GNU binutils.
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
code = 135499776
state = code + 4096
targets = {
    "last_stream": state,
    "held": state + 4,
    "select_song": 0x25737D0,
    "ready": 0x68D50E0,
    "player": 0x68D4F88,
    "back_song": 0x25760C0,
    "next_song": 0x25736E0,
    "read_pad": 0x3FD5DD0,
    "wave": 0x256FDE0,
    "stock": 0x256FC40,
    "stock_fade": 0x25701A0,
}
targets.update(
    catalog=state + 4096,
    active_title=state + 8,
    active_artist=state + 16,
    control=state + 24,
)


def run(*cmd):
    subprocess.run(cmd, check=True)


with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp)
    option = "-DMULTI"
    extra = [tmp / "playlist.o"]
    run(
        "gcc",
        "-Os",
        "-fPIE",
        "-ffreestanding",
        "-mno-red-zone",
        "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables",
        "-c",
        "multi/playlist.c",
        "-o",
        extra[0],
    )
    for line in subprocess.check_output(
        ["objdump", "-r", extra[0]], text=True
    ).splitlines():
        if "R_X86_64_" in line and line.split()[1] not in (
            "R_X86_64_PC32",
            "R_X86_64_PLT32",
        ):
            raise ValueError("Unexpected non-relative music address")
    for unit in ["credits", "transport"]:
        run("gcc", option, "-c", unit + ".S", "-o", tmp / (unit + ".o"))
    elf = tmp / "music.elf"
    run(
        "ld",
        "--build-id=none",
        "-Ttext=" + hex(code),
        *["--defsym=" + k + "=" + hex(v) for k, v in targets.items()],
        "-e",
        "credits",
        tmp / "credits.o",
        tmp / "transport.o",
        *extra,
        "-o",
        elf,
    )
    run("objcopy", "-O", "binary", "-j", ".text", elf, tmp / "music.bin")
    routine = (tmp / "music.bin").read_bytes()
    if not 0 < len(routine) <= 4096:
        raise ValueError("Music engine must fit in one page.")
    symbols = {
        fields[2]: int(fields[0], 16)
        for line in subprocess.check_output(["nm", elf], text=True).splitlines()
        if len(fields := line.split()) == 3
    }
folder = Path("engine")
folder.mkdir(exist_ok=True)
(folder / "music.bin").write_bytes(routine)
names = ["credits", "step", "mix_request", "mix_fade", "read_music_pad"]
(folder / "manifest.json").write_text(
    json.dumps(
        {
            "code": code,
            "sha256": hashlib.sha256(routine).hexdigest(),
            "symbols": {n: symbols[n] for n in names},
        },
        indent=2,
    )
)
