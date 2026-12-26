# BFME 1 Pro AI

An AI that plays like real players.

It is one mod file plus a patched copy of the game's exe.

| | Original Hard AI | Pro AI |
|---|:-:|:-:|
| Deals 50% more damage than a human player | ✅ | ❌ |
| Takes 50% less damage than a human player | ✅ | ❌ |
| Gets free resources | ✅ | ❌ |
| Gets 50% faster production | ✅ | ❌ |
| Builds a base and claims farms | ✅ | ✅ |
| Recruits heroes | ✅ | ✅ |
| Uses hero abilities and spell powers | ✅ | ✅ |
| Defends its own base | ✅ | ✅ |
| Answers your pings and brings siege engines to attack a base | ❌ | ✅ |
| Pings you when it attacks or needs help | ❌ | ✅ |
| Combines battalions | ❌ | ✅ |
| Attacks as one army instead of a trickle | ❌ | ✅ |
| Backs off from fights it would lose | ❌ | ✅ |
| Cavalry tramples soft troops and avoids pikes | ❌ | ✅ |
| Pikes step in front of cavalry; soldiers use shield walls | ❌ | ✅ |
| Several abilities at once to kill a hero | ❌ | ✅ |
| Siege engines travel together, with guards | ❌ | ✅ |
| Attacks together with its allies | ❌ | ✅ |
| Targets heroes | ❌ | ✅ |
| Keeps heroes behind the army, and pulls them out when hurt | ❌ | ✅ |
| Sells buildings it no longer needs | ❌ | ✅ |
| Switches strategy during the match | ❌ | ✅ |
| Mordor groups trolls around their drummers | ❌ | ✅ |
| Mordor charges with several Mumakil together | ❌ | ✅ |
| Buys upgrades for its whole army | ❌ | ✅ |
| Heals hurt troops at Wells | ❌ | ✅ |
| Raids farms and lumber mills | ❌ | ✅ |
| Builds a Well and statue on an outpost for its allies | ❌ | ✅ |
| Comes to help an ally under attack | ❌ | ✅ |

Also:

- Retakes lost farms and chases raiders away from buildings.
- Keeps attacking after losing its citadel.
- Never summons units inside a base, and gets powers no earlier than a fast player would.
- Fixes Gondor sometimes playing its early-game plan for the whole match.
- Fixes Mordor saving power points forever for a power it could not reach.
- Fixes Rohan never casting Elven Wood and Isengard never casting Taint.
- Fixes Saruman restarting his spells before they go off.
- Fixes summoned Rangers standing idle.
- Fixes a rare game crash when battalions combine.

## Play on Windows 10/11 x64

1. Both players: get the **Windows ZIP** from https://github.com/Open-BFME/bfme1-pro-ai/releases/latest (not “Source code”). **Extract All** outside the game folder. No Python install, administrator access or internet connection needed after download.
2. Close BFME and any sync tool. Double-click **Play Pro AI.cmd**, choose **Browse** → your original `lotrbfme.exe` (supported BFME 1 Patch 2.22), then **Set up / Update**. Keep the command window open. The game folder must be writable.
3. Both check **Pro AI ON**, the same version, **Maps** ID and **match code**. Different Maps IDs mean different Patch 2.22 map sets; use the same patch files before playing. Click **Play Pro AI**, then choose **Hard** opponents. For private games use the same map and no other mods. Not for ranked/Arena; matching codes are a check, not a guarantee against desync.

**Turn Pro AI OFF** → **Play original** starts unmodified 2.22. Your usual shortcuts never change. **Remove Pro AI** deletes the verified generated files; then close the launcher and delete the extracted folder. No Ladder Sync needed. See `docs/windows.md` for updates, troubleshooting and release packaging.

## Build manually (including Linux)

Needs Python 3 and BFME 1 with Patch 2.22.

    python3 extract.py /path/to/BFME1      # copies the AI scripts out of your own game
    python3 build.py pro @pro-ai.txt       # writes build/pro.All.big
    python3 native/patch.py /path/to/BFME1/lotrbfme.exe     # writes lotrbfme-proai.exe beside it
    python3 compatibility.py /path/to/BFME1     # compare match code with Windows
    lotrbfme-proai.exe -mod "C:\path\to\pro.All.big"

How it works: [docs/notes.md](docs/notes.md) and [native/README.md](native/README.md). What top players do: [docs/replays.md](docs/replays.md). What we build next: [docs/ideas.md](docs/ideas.md).
