# BFME 1 Pro AI

A Hard skirmish AI for The Battle for Middle-earth (Patch 2.22) that plays more like a good person and cheats less.
It is one mod file plus a patched copy of the game's exe; your own game stays as it is.

| | Original AI | Pro AI |
|---|:-:|:-:|
| Builds a base and claims farms | ✅ | ✅ |
| Recruits heroes | ✅ | ✅ |
| Uses hero abilities and spell powers | ✅ | ✅ |
| Defends its own base | ✅ | ✅ |
| Responds to your pings | ❌ | ✅ |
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
| Mordor's trolls rush together, with three drummers behind them | ❌ | ✅ |
| Buys upgrades for its whole army | ❌ | ✅ |
| Heals hurt troops at Wells | ❌ | ✅ |
| Raids farms and lumber mills | ❌ | ✅ |
| Builds a Well and statue on an outpost for its allies | ❌ | ✅ |
| Comes to help an ally under attack | ❌ | ✅ |

The fighting is done by a brain inside the game that orders battalions one by one, as a player does. It sees only what
its player can see and gives at most 150 orders a minute. With it the same AI won 18 and lost 0 of 32 test matches against
itself without it. Against the original Hard AI: 28 won, 0 lost, 12 undecided after 30 minutes.

Also:

- Never summons units inside a base, and gets powers no earlier than a fast player would.
- Fixes Gondor sometimes playing its early-game plan for the whole match.
- Fixes Mordor saving power points forever for a power it could not reach.
- Fixes Rohan never casting Elven Wood and Isengard never casting Taint.
- Fixes Saruman restarting his spells before they go off.
- Fixes summoned Rangers standing idle.
- Fixes a rare game crash when battalions combine.

The only cheats left are EA's own Hard bonuses (150% production and damage, some free money). We want those gone too.

## Play

Needs Python 3 and BFME 1 with Patch 2.22.

    python3 extract.py /path/to/BFME1      # copies the AI scripts out of your own game
    python3 build.py pro @pro-ai.txt       # writes build/pro.All.big
    python3 native/patch.py /path/to/BFME1/lotrbfme.exe     # writes lotrbfme-proai.exe beside it
    lotrbfme-proai.exe -mod C:\path\to\pro.All.big

Choose **Hard** opponents. Ctrl+B pings, also in solo skirmish. Online, every player needs the same two files.

How it works: [docs/notes.md](docs/notes.md) and [native/README.md](native/README.md). What top players do: [docs/replays.md](docs/replays.md). What we build next: [docs/ideas.md](docs/ideas.md).
