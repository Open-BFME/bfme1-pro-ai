# Pro AI for Windows

Use the Windows ZIP from Releases, not the source archive. **Extract All** into a local folder outside BFME. Run **Play Pro AI.cmd** there (the `app` subfolder must stay with it). **Browse** to the original `lotrbfme.exe`, then **Set up / Update**. Wait for ON and a match code. Select **Play Pro AI** for skirmish or private games with the same build. Use Hard AI. The launcher does not arrange matchmaking, connect networks or configure any third-party service. Two-PC multiplayer and native Windows are not yet verified.

- Requires Windows 10/11 x64 with normal 32-bit app support, an already working BFME 1 Patch 2.22 installation and write access to its folder. Setup runs locally using the bundled private Python runtime. No elevation, security changes, global installation, updates or telemetry. If blocked, don't disable protection. Check your release download and use a supported writable location.
- `lotrbfme-proai.exe` goes beside the original for game asset discovery. `%LOCALAPPDATA%\BFME1-ProAI` holds `pro.All.big` and `launcher.json` (selection, mode and file receipt). Only ON uses the extra EXE and `-mod`. OFF runs `lotrbfme.exe` directly. Changing modes affects the next launch, not an open match. Nothing is installed into Workshop, Ladder or Arena. No game options or saves are edited by setup.
- **Update:** exit the game and launcher, extract the new release separately and choose **Set up / Update**. Use the same button if sync removed the extra EXE. A changed base game or missing archive is refused; use the supported 2.22 installation or wait for a compatible release. A patch name alone doesn't identify the right build. The launcher never repairs or replaces originals. If a file collides or changed, inspect and move it aside yourself. Use real local paths, not shortcuts, junctions or linked files.
- **Uninstall or switch game folders:** close BFME, choose **Remove Pro AI** first. This removes only matching generated files and leaves the folder selection in OFF mode. For complete removal close the launcher and delete its extracted folder and the remaining `launcher.json` in the location above. Normal shortcuts work even if you deleted the launcher first; extract the ZIP again to use Remove.
- **Compare:** check both ON, the same version (generator + recipe + payload ID), and identical match codes. `python3 compatibility.py GAME_DIR [path/to/pro.All.big]` checks existing files on Linux; default mod is `build/pro.All.big` in this checkout. Code = first 16 hex digits of SHA-256 of the sorted `name:sha256` lines (LF) for both generated files, original EXE and the nine gameplay archives listed in `compatibility.py`. No paths or timestamps. Extra mods, custom maps, debug environment overrides and other files/settings aren't covered. Never share game files to fix a mismatch.

## Different match codes?

Check the **Maps** ID first. Two known Patch 2.22 map sets are supported: `2A890BBE` and `DC26338D` (first eight SHA-256 digits of `_patch222maps.big`). They contain different multiplayer maps. If the IDs differ, both select the same supported Patch 2.22 version in your usual game setup, close it, reopen Pro AI and check again. Do not copy or rename game files. If the Maps IDs match but versions or codes differ, both extract the same Pro AI release and run **Set up / Update**. Don't start a shared game with different codes.

## Packaging a release (maintainers only)

Run from a clean source archive of the exact release commit, with Python 3.10+. Download the official CPython embeddable ZIP once for packaging. No player-side download. The packer verifies the SHA-256 from https://www.python.org/downloads/release/python-31317/ before use. It adds the app directory to the runtime's isolated search path and includes the runtime notices. No Python site packages, game files, benchmark data or developer directories are needed.

    curl --fail --location --max-time 90 -o ../python-3.13.17-embed-win32.zip https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-win32.zip
    python3 -B -m unittest bench.test_launcher
    python3 -B package_windows.py ../python-3.13.17-embed-win32.zip ../Pro-AI-Windows.zip
    unzip -t ../Pro-AI-Windows.zip

Use a fresh output filename. Check the printed SHA-256 against the distributed ZIP. The ZIP uses a fixed entry order and timestamps; use the same Python/zlib toolchain to reproduce its bytes. Test from a freshly extracted folder with spaces before release.
