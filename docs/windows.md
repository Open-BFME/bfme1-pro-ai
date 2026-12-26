# Pro AI for Windows

Download **Pro-AI-Windows.exe** from Releases. Save it outside the game folder and double-click it. Pro AI Launcher runs directly: no archive to extract, console, separate Python installation or runtime download. Use a normal user account. Don't disable Windows protections if blocked.

1. Start with a working BFME 1 **Patch 2.22** on Windows 10/11 x64 with standard 32-bit app support. Close the game and any sync tool. You need write access to the game folder.
2. **Browse** to the original `lotrbfme.exe` and click **Turn Pro AI ON**. The first time it builds from your own game files. Wait for **Pro AI ON** and a match code. You can **Close** now. Turning it on does not start the game.
3. When ready, click **Play Pro AI**. Choose Hard AI. For private games compare the version, Maps ID and match code first. Use the same map and no other mods. Matching codes cannot guarantee sync. The tool does not arrange matchmaking, connect networks or configure other clients. Native Windows, Freeplay and two-human multiplayer are unverified. Not for ranked play or Arena.

## What changes

- Setup builds `lotrbfme-proai.exe` beside the original. `%LOCALAPPDATA%\BFME1-ProAI` holds `pro.All.big` and `launcher.json` (selection, mode and file receipt). The original executable, archives, options, saves, Workshop, Ladder and Arena are not edited.
- **Turn Pro AI OFF** → **Play original** starts unmodified 2.22. ON/OFF controls the next Play action in this tool, not your existing shortcuts or other clients. Only **Play Pro AI** uses the separate EXE and `-mod`.
- **Update:** close the game and previous launcher, then use the new EXE. It recognizes the v0.1.0 ZIP's settings and generated files; the AI build is unchanged in v0.1.1. If the separate EXE is missing after a sync, use **Rebuild / Update**. Unsupported builds or files that have changed are refused, not overwritten. Inspect and move aside conflicts yourself. Use real local folders, not links or junctions.
- **Uninstall or switch folders:** close BFME and choose **Remove Pro AI**. This removes only matching generated files, retaining the folder selection in OFF mode. To finish uninstalling, close Pro AI Launcher, delete the downloaded EXE and remove the remaining `launcher.json` from the location above. You can download the launcher again to run Remove. No Ladder Sync needed.

## Different match codes?

Check the **Maps** ID first. Two known Patch 2.22 map sets are supported: `2A890BBE` and `DC26338D` (first eight SHA-256 digits of `_patch222maps.big`). They contain different multiplayer maps. If the IDs differ, both select the same supported Patch 2.22 version in your usual game setup, close it, reopen Pro AI and check again. Do not copy or rename game files. If the Maps IDs match but versions or codes differ, both use the same Pro AI release and run **Rebuild / Update**. Don't start a shared game with different codes.

On Linux, `python3 compatibility.py GAME_DIR [path/to/pro.All.big]` checks existing files (default mod: `build/pro.All.big`). The match code is the first 16 hex digits of SHA-256 of sorted `name:sha256` lines (LF) for both generated files, the original EXE and the nine gameplay archives listed in `compatibility.py`. No paths or timestamps. Custom maps, other mods and debug environment settings aren't covered.

## Reproduce the unsigned executable (maintainers)

From a clean `git archive` of the chosen commit on Linux, use Python 3.10+, MinGW-w64 (`i686-w64-mingw32-gcc`, `i686-w64-mingw32-windres`), curl and `pefile` for verification only. Reference versions: Python 3.14.10, GCC 16.2.0, binutils 2.47.20260726, pefile 2024.8.26. Use the same toolchain and clean LF source archive for byte comparisons. Use a fresh output path each time.

    curl --fail --location --max-time 90 -o ../python.zip https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-win32.zip
    python3 -B -m unittest bench.test_launcher
    python3 -B package_windows.py ../python.zip ../Pro-AI-Windows.exe
    python3 -B bench/check_windows_exe.py ../python.zip ../Pro-AI-Windows.exe

The packer checks the official SHA-256 from https://www.python.org/downloads/release/python-31317/ and embeds the private Python runtime (without the console executable), notices and selected project sources as Win32 resources. No game files or source checkout are needed on the player's PC. The GUI starts unelevated, stages verified resources in a new per-run directory under Local AppData, holds them read-only and removes its own staged files on exit. No persistent runtime installation, auto-updates or telemetry. Verify the unsigned PE first, then sign the final file, verify its signature and test the signed launcher before publishing. Signing changes the file checksum.
