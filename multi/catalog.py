# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
import os
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / "runtime"
SONGS = BASE / "songs.json"
LABELS = {
    "menus": "Menus",
    "races": "Races",
    "replays": "Replays",
    "pre_race": "Pre-race",
    "gt_auto": "GT Auto",
    "garage": "Garage",
    "other": "Other",
}
# FEAT-GT7-918: GT7 1.73 scene 0 groups, separate from the scene 3 unlock cues.
LOCATIONS = {
    "brand": ("Brand Central", ["pavilion_brandcentral"]),
    "used": ("Used Cars", ["pavilion_usedcar"]),
    "legend": ("Legend Cars", ["pavilion_legendcar"]),
    "tuning": ("Tuning Shop", ["pavilion_tuningshop"]),
    "cafe": ("Café", ["pavilion_cafe"]),
    "scapes": ("Scapes", ["pavilion_scapes"]),
    "license": ("License Center", ["pavilion_license"]),
    "missions": ("Missions", ["pavilion_mission"]),
    "circuits": ("Circuits", ["crs_asia", "crs_eu", "crs_usa"]),
    "experience": ("Circuit Exp.", ["circuit_experience"]),
    "sophy": ("Sophy", ["pavilion_sophy"]),
    "power": ("Power Pack", ["pavilion_powerpack"]),
    "sport": ("Sport", ["pavilion_sport"]),
    "multi": ("Multiplayer", ["pavilion_multi"]),
    "paddock": ("Paddock", ["paddock"]),
    "meeting": ("Meeting Place", ["meetingplace"]),
    "family": ("Family Mode", ["family_mode_1", "family_mode_2", "family_mode_3"]),
}
LABELS.update({k: v[0] for k, v in LOCATIONS.items()})
SCENES = tuple(LABELS)
MAX_SCENES = 32
HEADER = MAX_SCENES * 12
REGIONS = ("asia", "eu", "usa")
ROUTES = {
    "pre_race": [
        f"race_intro_ev_{r}_{event}"
        for r in REGIONS
        for event in ("sunday", "clubman", "gtcup")
    ]
    + [f"race_standby_ev_{r}_gtcup" for r in REGIONS]
    + [f"race_intro_ac_{r}" for r in REGIONS]
    + [f"race_intro_ep{i:02d}" for i in range(1, 12)],
    "gt_auto": ["pavilion_gtauto"],
    "garage": ["pavilion_home"],
    **{k: v[1] for k, v in LOCATIONS.items()},
}


def load_locations():
    """Add local group bindings without rebuilding the native engine."""
    global SCENES
    file = BASE / "locations.json"
    if not file.exists():
        return
    custom = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(custom, dict):
        raise TypeError("Expected a location name and list of music groups.")
    for name, rules in custom.items():
        if (
            not name.strip()
            or len(name) > 32
            or not isinstance(rules, list)
            or not rules
        ):
            raise ValueError("Each location needs a name and at least one music group.")
        if any(
            not isinstance(rule, str)
            or not rule.strip("# ")
            or "\0" in rule
            or len(rule) > 100
            for rule in rules
        ):
            raise ValueError("Invalid music group or song code.")
        LABELS.setdefault(name, name)
        ROUTES[name] = rules
    if len(LABELS) > MAX_SCENES:
        raise ValueError(f"Up to {MAX_SCENES} scenes supported.")
    SCENES = tuple(LABELS)


AUDIO = Path("user/savedata/CUSA24769/download0/APP_DATA")
GAME = "Gran Turismo 7.exe"


def inspect_song(path):
    path = Path(path).resolve(strict=True)
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name:stream_tags=title,artist:format_tags=title,artist",
            "-of",
            "json",
            path,
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    info = json.loads(result.stdout) if not result.returncode else {}
    if not info.get("streams"):
        raise ValueError(f"Cannot read audio from {path.name}")
    tags = {
        k.lower(): v.strip()
        for source in (info.get("format", {}), info["streams"][0])
        for k, v in source.get("tags", {}).items()
        if v.strip()
    }
    return {
        "path": str(path),
        "title": tags.get("title") or path.stem,
        "artist": tags.get("artist") or "",
        "scenes": list(SCENES),
    }


def load():
    if SONGS.exists():
        return json.loads(SONGS.read_text(encoding="utf-8"))
    return []


def options():
    path = BASE / "playback.json"
    prefs = json.loads(path.read_text()) if path.exists() else {}
    return {
        s: {
            k: bool(prefs.get(s, {}).get(k, False))
            for k in ("only", "shuffle", "disabled")
        }
        for s in SCENES
    }


def save_options(prefs):
    tmp = BASE / "playback.tmp"
    tmp.write_text(json.dumps(prefs, indent=2))
    tmp.replace(BASE / "playback.json")


def save(items):
    with tempfile.NamedTemporaryFile(
        dir=BASE, mode="w", encoding="utf-8", delete=False
    ) as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, SONGS)


def pack(items, prefs=None, rng=None):
    # All references are offsets so the executable can relocate normally.
    prefs = prefs or {}
    groups = [
        []
        if prefs.get(s, {}).get("disabled")
        else [item for item in items if s in item["scenes"]]
        for s in SCENES
    ]
    rng = rng or random.SystemRandom()
    for s, group in zip(SCENES, groups):
        if prefs.get(s, {}).get("shuffle"):
            rng.shuffle(group)
    offset = HEADER + 12 * sum(map(len, groups))
    strings = bytearray()
    offsets = {}

    def string(value):
        if "\0" in value:
            raise ValueError("Tags cannot contain a null character")
        if value not in offsets:
            offsets[value] = offset + len(strings)
            strings.extend(value.encode("utf-8") + b"\0")
        return offsets[value]

    header = bytearray()
    tracks = bytearray()
    for s, group in zip(SCENES, groups):
        only = bool(group and prefs.get(s, {}).get("only"))
        header.extend(
            struct.pack("<II", len(tracks) // 12, len(group) | (int(only) << 31))
        )
        for t in group:
            tracks.extend(
                struct.pack(
                    "<III",
                    string("/APP_DATA/" + t["file"]),
                    string(t["title"]),
                    # GT7 hides the whole Now Playing card for an empty artist.
                    string((t.get("artist") or "").strip() or "unknown"),
                )
            )
    header.extend(bytes(8 * (MAX_SCENES - len(SCENES))))
    for scene in SCENES:
        rules = ROUTES.get(scene, [])
        header.extend(struct.pack("<I", offset + len(strings) if rules else 0))
        for rule in rules:
            strings.extend(
                (rule if rule.startswith("#") else "@" + rule).encode("utf-8") + b"\0"
            )
        if rules:
            strings.append(0)
    header.extend(bytes(4 * (MAX_SCENES - len(SCENES))))
    return bytes(header + tracks + strings)


def prepare(items, folder, report=print):
    folder.mkdir(parents=True, exist_ok=True)
    prepared = []
    for row in items:
        if not row["scenes"]:
            continue
        if set(row["scenes"]) - set(SCENES):
            raise ValueError("Unknown scene")
        source = Path(row["path"])
        if not source.is_file():
            raise ValueError(f"Missing audio file: {source}")
        report("Preparing " + source.name)
        with source.open("rb") as f:
            key = hashlib.file_digest(f, "sha256").hexdigest()[:20]
        dest = folder / f"gtmusic_{key}.wav"
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=folder) as d:
                tmp = Path(d) / "track.wav"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-xerror",
                        "-protocol_whitelist",
                        "file",
                        "-i",
                        source.resolve(),
                        "-map",
                        "0:a:0",
                        "-map_metadata",
                        "-1",
                        "-fflags",
                        "+bitexact",
                        "-ac",
                        "2",
                        "-ar",
                        "48000",
                        "-c:a",
                        "pcm_s16le",
                        tmp,
                    ],
                    check=True,
                )
                os.replace(tmp, dest)
        with wave.open(str(dest), "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (
                2,
                2,
                48000,
            ) or not w.getnframes():
                raise ValueError(f"Invalid converted audio for {source.name}")
        prepared.append(dict(row, file=dest.name))
    return prepared
