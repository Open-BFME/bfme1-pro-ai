# Pro AI for Windows

Download **Pro-AI-Windows.exe** from Releases. Save it outside the game folder and double-click it. Pro AI Launcher runs directly: no archive to extract, console, separate Python installation or runtime download. Use a normal user account. Don't disable Windows protections if blocked.

1. Start with a working BFME 1 **Patch 2.22** on Windows 10/11 x64 with standard 32-bit app support. Close the game and any sync tool. Use writable folders for the game and the launcher.
2. The launcher remembers your selection. On first run it checks the 32-bit Windows `InstallPath` registration and `C:\BFME1`. It verifies the game files before accepting the folder. If the folder is missing, ambiguous or unsupported, use **Browse** to select the original `lotrbfme.exe`.
3. **Turn Pro AI ON**. The first time, wait while the launcher builds from your files. When the match code appears you can close the launcher. Neither ON nor OFF starts the game.
4. To play, open the **BFME 1 Pro AI** shortcut beside the downloaded EXE. Choose Hard AI. For private games compare the version, Maps ID and match code first. Use the same map and no other mods. Matching codes cannot guarantee sync. One whole network match of two people against two Hard AIs stayed in step, on two copies of the game under Wine; native Windows is unverified. Not for ranked play or Arena.

## What changes

- ON creates `BFME 1 Pro AI.lnk` beside the launcher, not on the desktop unless that's where you keep the EXE. Leave the EXE there. The shortcut calls the launcher to recheck ON, game files and the match code, then runs `lotrbfme-proai.exe` beside the original with the absolute `-mod` path. The launcher stores `pro.All.big` and `launcher.json` in `%LOCALAPPDATA%\BFME1-ProAI`.
- **Turn Pro AI OFF** removes that shortcut but keeps generated files. Your original shortcuts still start your normal game. The toggle doesn't affect an open game, Workshop, Arena, Freeplay or other clients. No originals, saves or game options are edited.
- **Update:** close the previous launcher and save the new EXE over the old one. When Pro AI or the game's own exe has changed (Patch 2.22 got a new one on 28 Dec 2026), it says `Your game or Pro AI has a new version`: choose **Rebuild / Update** and compare the new match code. The v0.1.0 and v0.1.1 game files and selection are recognized. Choose **Turn Pro AI ON** to add the new shortcut; no rebuild is needed for the same AI. If the launcher moves or the shortcut disappears, switch OFF and ON again. If a sync removes the generated EXE, use **Rebuild / Update**. This rebuilds and turns ON. Changed or foreign files are refused; inspect and move aside any conflicts before retrying. Use real local folders, not links or junctions.
- **Uninstall or switch game folders:** close BFME and choose **Remove Pro AI**. This removes the verified shortcut and generated files, retaining the folder selection in OFF mode. To finish uninstalling, close Pro AI Launcher, delete the downloaded EXE and remove the remaining `launcher.json` from the location above. No Ladder Sync needed.

## Different match codes?

Check the **Maps** ID first. Two known Patch 2.22 map sets are supported: `2A890BBE` and `DC26338D` (first eight SHA-256 digits of `_patch222maps.big`). They contain different multiplayer maps. If the IDs differ, both select the same supported Patch 2.22 version in your usual game setup, close it, reopen Pro AI and check again. Do not copy or rename game files. Patch 2.22 has two exes, from before and since 28 Dec 2026, and Pro AI 0.2.1 takes both; the codes differ, and everyone in a match needs the same one, so update the game. If the Maps IDs match but versions or codes differ, both use the same Pro AI release and run **Rebuild / Update**. Don't start a shared game with different codes.

On Linux, `python3 compatibility.py GAME_DIR [path/to/pro.All.big]` checks existing files (default mod: `build/pro.All.big`). The match code is the first 16 hex digits of SHA-256 of sorted `name:sha256` lines (LF) for both generated files, the original EXE and the nine gameplay archives listed in `compatibility.py`. No paths or timestamps. Custom maps, other mods and debug environment settings aren't covered.

## Reproduce the unsigned executable (maintainers)

From a clean `git archive` of the chosen commit on Linux, use Python 3.10+, MinGW-w64 (`i686-w64-mingw32-gcc`, `i686-w64-mingw32-windres`), curl and `pefile` for verification only. Reference versions: Python 3.14.10, GCC 16.2.0, binutils 2.47.20260726, pefile 2024.8.26. Use the same toolchain and clean LF source archive for byte comparisons. Use a fresh output path each time.

    curl --fail --location --max-time 90 -o ../python.zip https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-win32.zip
    python3 -B -m unittest bench.test_launcher
    python3 -B package_windows.py ../python.zip ../Pro-AI-Windows.exe
    python3 -B bench/check_windows_exe.py ../python.zip ../Pro-AI-Windows.exe

The packer checks the official SHA-256 from https://www.python.org/downloads/release/python-31317/ and embeds the private Python runtime (without the console executable), notices and selected project sources as Win32 resources. No game files or source checkout are needed on the player's PC. The GUI starts unelevated, stages verified resources in a new per-run directory under Local AppData, holds them read-only and removes its own staged files on exit. No persistent runtime installation, auto-updates or telemetry. Verify the unsigned PE first, then sign the final file, verify its signature and test the signed launcher before publishing. Signing changes the file checksum.
