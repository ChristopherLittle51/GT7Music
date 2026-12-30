# GT7Music

An offline music mod for Gran Turismo 7 with a settings panel inside the
[RyGT Mods proof of concept](https://github.com/ChristopherLittle51/RyGT).
The game handles playback, its BGM sliders, track changes and notifications.
Bring your own local music files.

**Add files** reads embedded title and artist tags locally. Missing titles use
the filename without its extension. A blank artist displays as `unknown` in
Now Playing. Review or edit the credits before applying. Adding a file again
keeps your edits. Original audio files are never retagged.

[Download the prebuilt mod ZIP](https://github.com/ChristopherLittle51/GT7Music/raw/main/dist/GT7Music.zip)
or [read the launcher mod contract](https://github.com/ChristopherLittle51/RyGT/blob/main/loader/MODS.md).

## Compatibility

Experimental. Only the US CUSA24769 offline 1.73 game executable with SHA-256
`e8ef0c3f791037f6ae45f8a5ace2f328ff6041824fa7041d1578d33c49f6fa1c`
is supported. This was measured on RyGT 92e3fb93 under Proton. Other conversions
including native Windows builds can differ. The integrated UI needs the fork's
launcher. Its build instructions are in the fork. The standalone editor can
also prepare the profile without loading a DLL in the launcher.

## Installation

1. Use a separate, working offline RyGT installation. Close GT7.
2. Extract the **contents** of GT7Music.zip beside RyGTLauncher.exe. The
   settings library belongs at `mods/CUSA24769/GT7Music/GT7Music.Settings.dll`.
3. Install Python 3.11+ with pip and venv, FFmpeg and ffprobe on PATH.
   Follow your platform's instructions below. Users of the packaged mod do
   not need to compile the music engine or settings DLL.

### Windows

Open `mods/CUSA24769/GT7Music` and run **setup.cmd** once to install the
Python dependencies into a local virtual environment. Run RyGT normally.
**Apply music** runs the local Python installer directly. It uses FFmpeg to
convert new files to 48 kHz stereo PCM WAV. Converted files are cached by
content hash. Repeated Apply operations reuse the cache.

### Linux with Proton

Install PyQt6 and pefile for Python 3, or run these commands from the RyGT
folder. Replace the launcher path on the last line with the command you
normally use to start this copy of RyGT. The command must stay running for
the life of the launcher.

```sh
mod=mods/CUSA24769/GT7Music
python3 -m venv "$mod/.venv"
"$mod/.venv/bin/python" -m pip install -r "$mod/requirements.txt"
sh "$mod/with-manager.sh" /path/to/your/rygt --game gt7
```

This helper handles Apply requests with native Linux Python and FFmpeg while
the launcher runs under Proton. It never plays audio. Use the Z: drive to
pick Linux music files. After setup, normal Play works without the helper
until you want to rebuild the library.

## Configure and play

1. Open **GT7 → Settings → Mods**. Refresh, select **GT7Music** and click
   **Configure**. Only open panels from trusted sources. They run as desktop
   code with the launcher's permissions.
2. Add files, edit the title and artist, and check locations per song.
   Select each location in Playback to set its mix and shuffle independently.
   Choose **GT7 only** to keep the checkboxes but disable custom songs.
3. Click **Apply music** and wait for confirmation before changing panels.
   Click **Enable** to confirm the prepared profile. Repeat after each rebuild.
4. Return home and click **Play**. Choose **Disable mods** for regular GT7.

The optional standalone editor opens via `Start.cmd` or `sh start.sh`. Use only
one editor at a time. The standalone editor automatically reads file metadata.
The embedded panel starts with the filename and accepts manual title and artist edits.

Apply reshuffles each enabled scene. The order stays fixed until the next Apply.
Hold L3 and tap D-pad left or right to skip. With default keyboard bindings
hold X and tap the left or right arrow. Game BGM settings still apply.
Empty scenes use stock music. A failed stream can fall back to stock.
Only existing BGM requests can be replaced. Some replays have no request.

The first Apply copies the local runtime and saves. Allow space for that copy
and roughly 11 MiB per minute of audio. Settings and progress in the copy can
diverge. The editor caches converted files. To remove the mod or refresh after a
runtime upgrade, back up any wanted profile saves and remove the GT7Music folder.
Never share a used folder. It can contain credentials, game files, songs and saves.

## Music locations

In the standalone editor, use the location selector above the track table. The checkboxes and playback
controls change together. All scenes and Disable affect all pages for selected songs.

* **Main & racing** covers menus, races, ordinary replays, pre-race, GT Auto,
  Garage and Other. Menus includes the day and night maps. Other includes jingles.
* **Dealerships & venues** covers Brand Central, Used Cars, Legend Cars, Tuning
  Shop, Café and Scapes.
* **Driving events** covers License Center, Missions, regional circuits,
  Circuit Experience, Sophy and Power Pack.
* **More locations** covers Sport, Multiplayer, Paddock, Meeting Place and
  Family Mode. Having a music group does not make an online feature available.

GT7 1.73 supplies these groups. Pre-race covers 26 intro and standby groups.
A first-visit fanfare can use Other. An unmatched request uses its underlying
scene. Screens sharing a group and song cannot be distinguished by this method.
Newly separated locations in existing libraries need their own track selections.
The replay switch targets ordinary replay BGM. Music Replay, VR replay, broadcast
replay and previews are excluded. This does not add songs to GT7's built-in library.

To bind additional locations, put a JSON object in `locations.json` alongside
`library.py` and reopen the editor. Each key is a new column name or an existing
key such as `pre_race`, `garage` or `gt_auto`. Values are arrays of exact group
names or direct song codes prefixed with #. The first match wins. These bindings
apply to Menus and Other only. Up to 32 total columns are supported. For example,
using placeholder identifiers,

```json
{"Cafe": ["example_group"], "garage": ["example_garage", "#example_song"]}
```

## Development

On x86-64 Linux with Mono mcs, GCC, GNU binutils and Python 3.11+, run `python3 package.py`
here to run the synthetic native tests, build the engine and package the editor
and corresponding source. The optional integration check is
`python3 test_library.py /path/to/prepared/RyGT` with the editor dependencies.
It tests a temporary copy and synthetic audio without starting GT7.

The Python catalogue defines the available locations and generates scenes.json
during packaging. Settings.cs implements the independent WinForms panel.
The C and assembly sources implement in-game playback. No RyGT checkout is
required to build this repository. Review changes to native code against the
supported game build. Do not commit songs, profiles, credentials or game files.

GPL-2.0-only. Developed with AI assistance. Testing was done on CachyOS with
Proton. Windows integration still needs a native end-to-end test.
