# BFME 1 Pro AI

A better Hard skirmish AI for The Battle for Middle-earth (Patch 2.22). The goal is an AI that plays like a good
person rather than one that wins by cheating.

**It is a mod, not a new exe.** The game's skirmish AI is a set of script libraries inside `libraries.big`. This repo
edits those scripts and packs them into one `.big` file, which the unmodified game loads with its own `-mod` switch.

## What it does that the stock Hard AI does not

- Combines battalions (soldiers + archers, orcs + orc archers, Uruks + crossbows, ...).
- Pushes with its army at once, then regroups. Stock sends a trickle every five seconds.
- Picks a plan per faction and changes it on what the enemy builds. Mordor gathers a troll band; Isengard goes Uruks
  or wargs; Gondor and Rohan go riders or foot.
- Buys upgrades and its main heroes, buys fallen heroes again, and keeps heroes with the army.
- Sells buildings it no longer needs and builds something useful on the plot.
- Allies agree on a target, push together and answer calls for help.
- Buys spell powers no earlier than a fast human player, and never summons inside a base.
- Fixes about ten bugs in the stock scripts (`fix_*` features).

Known weak spots: Gondor and Rohan are weaker than Isengard and Mordor, and Gondor does not beat stock in 1v1.

## Build and play

You need Python 3 and an installed BFME 1 with Patch 2.22.

    python3 extract.py /path/to/BFME1        # reads the AI scripts out of your own game files into game/
    python3 build.py pro @pro-ai.txt         # writes build/pro.All.big
    lotrbfme.exe -mod C:\path\to\pro.All.big

Then Solo Play > Skirmish, with opponents set to **Hard**. Skirmish only: online players without the same file would
go out of sync.

## How it is put together

- `pro-ai.txt`: the features the AI is made of, with their parameters.
- `features/*.py`: one behaviour per file. `python3 build.py --list` describes each.
- `core.py`, `mapedit.py`, `mapscript.py`, `big.py`: reading and writing the game's script libraries and archives.
- `bench/`: headless AI-against-AI testing.
- `docs/notes.md`: how the engine's scripts really behave, and measured results.

`build.py NAME @pro-ai.txt my_feature --vs @pro-ai.txt` builds a mod in which one side runs your change and the other
the current AI. That is how every change is judged.

No EA files are in this repository. Licence: GPL-3.0, as Open-BFME-1.
