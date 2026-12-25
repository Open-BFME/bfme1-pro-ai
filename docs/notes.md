# Notes

## Script engine facts that are easy to get wrong

- Script counters, flags and timers are per player. Two AIs can only talk through objects: one creates an invisible
  marker object, the other counts it with `PLAYER_HAS_OBJECT_COMPARISON`.
- Players are named `Player_<start position>`. `<This Player's Enemy>` rotates through the enemies every few seconds.
- `<This Team>` works in the conditions of a team hook script, not in the conditions of a subroutine it calls.
- A team has 32 hook slots; `mapedit.hooks()` handles the first 16.
- `TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF` is true when the team has *more* than X.
- `EVAL_TEAM_HEALTH` is living soldiers over battalion size. It never recovers.
- **Never use `TEAM_GUARD_OBJECT` on something that can die.** An order to a busy unit is stored with the target's
  id; if the target is dead when the order runs, the game crashes (`AIUpdateInterface::privateGuardObject`, null
  object, `0x00679407`). `TEAM_GUARD_TEAM` is safe.
- **Never merge battalions from a script on a team** (`RECRUIT_COMBO_UNITS_FROM_TEAM`). Team scripts run while battalions
  that died or changed formation in the same frame are still in their team as empty, destroyed copies; merging one with a
  banner carrier crashes the game a frame later (`0x00678833`). Player scripts run before any such copy is made. EA's
  own Rohan script has the flaw. 8 of 8 stress games crashed before, 0 of 46 after.
- `<This Team>` is nobody in a subroutine called from a *sequential* script: its actions silently do nothing.
- Heroes keep their leadership while they attack. Only the Drummer Troll loses his (`AllowPowerWhenAttacking`).
- **Do not send battalions into a citadel** (probable cause, traced twice, not proven). The citadel ends up pointing to a
  script team that has been destroyed, and the game crashes the next time something asks whose it is (`0x004EE7D6`,
  `0x004F0E11`).
- EA gives every Hard AI 150% production and damage, and money gifts at higher tech levels. These are untouched.

## Results against the stock Hard AI (25 Dec 2026)

Same map, seed and seats played twice, once with this AI on the tested side and once with stock. Share is the tested
side's army and buildings as a part of both sides'.

| Suite | Pairs | Share gained | t | Won/lost/undecided | Stock on the same side |
|---|---|---|---|---|---|
| **Current AI** (`pro-ai.txt`, no free power points): 2v2, mixed teams, called at a 2:1 lead | 32 | +0.194 | 5.5 | 27/0/5 | 7/7/18 |
| First release: 2v2, mixed teams, called at a 2:1 lead | 32 | +0.197 | 5.7 | 28/0/4 | 7/7/18 |
| 2v2, Good against Evil, 30 minutes | 40 | +0.154 | 3.2 | 17/3/20 | 5/5/30 |
| 4v4, called at a 2:1 lead | 8 | +0.073 | 3.9 | 4/2/2 | 1/1/6 |
| 1v1, Fords of Isen | 24 | +0.036 | 1.1 | 15/8/1 | 11/7/6 |
| 1v1, Rohan and Westfold | 32 | +0.173 | 2.8 | 16/3/13 | 10/3/19 |

Games are exactly repeatable for a given seed, but the seed changes a game completely, so single games mean nothing.

## Testing

`bench/automatch.cpp` is a hook for a *copy* of the game exe that starts a skirmish from environment variables, runs it
as fast as the machine allows and writes telemetry. It is built with Open-BFME-1's `tools/modbuild.py`
(`bench/mkexe.sh`); `bench/speedpatch.py` makes it 1.7 times faster without changing the game. `bench/nxq.py` is the game queue that runs on a Linux server with Wine and Xvfb, and `bench/nx` is
its client; the server's name and paths are written into both files.

## Layout

- `pro-ai.txt`: the features the AI is made of, with their parameters. `features/*.py`: one behaviour per file;
  `python3 build.py --list` describes each.
- `core.py`, `mapedit.py`, `mapscript.py`, `big.py`: reading and writing the game's script libraries and archives.
- `build.py NAME @pro-ai.txt my_feature --vs @pro-ai.txt` builds a mod in which one side runs your change and the other
  the current AI. That is how every change is judged.
- No EA files are in the repository. Licence: GPL-3.0, as Open-BFME-1.

## The native brain against the same AI without it (25 Dec 2026)

Same scripts on both sides, the brain on for one side only.

| Suite | Pairs | Share gained | t | Won/lost/undecided | Same side without the brain |
|---|---|---|---|---|---|
| 2v2, mixed teams, Anorien | 32 | +0.178 | 7.1 | 18/0/14 | 5/5/22 |
| 1v1, Fords of Isen | 24 | +0.064 | 1.9 | 15/7/2 | 12/9/3 |

Rohan gains nothing in 1v1 yet. Choosing targets for archers made them worse than the engine's own choice (`counter_fire`, off).

Against the original Hard AI, 2v2 on Anorien, Good against Evil, full 30 minutes, 40 pairs: share +0.360 (t 7.7), won 28,
lost 0, undecided 12; the original AI on the same side won 5, lost 5. Evil won 20 of 20, Good 8 of 20.
