# Notes

## Script engine facts that are easy to get wrong

- Script counters, flags and timers are per player. Two AIs can only talk through objects: one creates an invisible
  marker object, the other counts it with `PLAYER_HAS_OBJECT_COMPARISON`.
- Players are named `Player_<start position>`. `<This Player's Enemy>` rotates through the enemies every few seconds.
- `<This Team>` works in the conditions of a team hook script, not in the conditions of a subroutine it calls.
- A team has 32 hook slots; `mapedit.hooks()` handles the first 16.
- `UPGRADE_NEAREST_WALL` puts up castle towers, wall trebuchets and posterns **for free**. With EA's scripts every Gondor and
  Rohan AI got them that way: in 12 of 12 games up to 8 towers each, and 6 trebuchets for Gondor (list price 800 and 1,600).
  `fair` makes Hard pay from spare money. `PLAYER_GIVE_MONEY` with a negative amount takes money.
- `TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF` is true when the team has *more* than X.
- `EVAL_TEAM_HEALTH` is living soldiers over battalion size. It can recover at a Well.
- **Never use `TEAM_GUARD_OBJECT` on something that can die.** An order to a busy unit is stored with the target's
  id; if the target is dead when the order runs, the game crashes (`AIUpdateInterface::privateGuardObject`, null
  object, `0x00679407`). `TEAM_GUARD_TEAM` is safe. The patched exe repairs this crash and the two below (`native/fixes.cpp`), and since 28 Dec 2026
  the game's own exe does; the rules stay for those who play the mod with an older one.
- **Never merge battalions from a script on a team** (`RECRUIT_COMBO_UNITS_FROM_TEAM`). Team scripts run while battalions
  that died or changed formation in the same frame are still in their team as empty, destroyed copies; merging one with a
  banner carrier crashes the game a frame later (`0x00678833`). Player scripts run before any such copy is made. EA's
  own Rohan script has the flaw. 8 of 8 stress games crashed before, 0 of 46 after.
- `<This Team>` is nobody in a subroutine called from a *sequential* script: its actions silently do nothing.
- Heroes keep their leadership while they attack. Only the Drummer Troll loses his (`AllowPowerWhenAttacking`).
- **Do not send battalions into a citadel.** While they are inside, the citadel belongs to their player's standing team and remembers its
  own, a script team, by address. That team is empty then and gets deleted; when the men leave, the citadel goes back to it, and the game
  crashes the next time something asks whose it is (`0x004EE7D6`, `0x004F0E11`).
- EA gives Hard AI 150% damage, +50% armour and 150% production. `fair` requires both EA's Hard upgrade and a
  Pro AI player upgrade before applying a second modifier: damage and production (training and income) multiply
  by 2/3, armour loses 50 points. The same Hard-only script sets a per-player flag so shared scripts pay money
  gifts only to lower difficulties. A stock opponent keeps its bonuses. Run `python3 -m unittest bench.test_fair`
  after extraction to check the multipliers and all 33 gift sites.

## 0.2.0: the general against EA's Hard AI (28 Dec 2026)

One against one, `bench/score` standard size, `--game-maths`: 58 games a faction, same maps, seats and seeds for both versions. 48 of them are
against EA's Hard AI with none, a third, two thirds and all of its bonus, 12 each. A win needs the end of the other side within 30 minutes.

| Hard AI | Won, 0.1.4 | Won, 0.2.0 | EA without its bonus | EA with all of it |
|---|---:|---:|---:|---:|
| Gondor | 7 | 31 | 12 of 12 | 0 of 12 |
| Rohan | 14 | 29 | 12 of 12 | 0 of 12 |
| Mordor | 21 | 27 | 12 of 12 | 0 of 12 |
| Isengard | 21 | not played by the general | | |

- Until 0.1.4 badly hurt trolls could not die. Mordor's 21 were won with that fault; with it the general won 35, without it 27.
- Gondor and Rohan were measured before the last two repairs (trolls die; an army leaves a shut gate at which nobody works). 16 of their games
  each, played again with them, came out about the same.
- Isengard: the general won 16 where the scripts won 21, so they keep it (`plays` in `general.cpp`).

## Historical Round 7 results (25 Dec 2026)

These games predate the removal of Hard’s economic bonuses. They do not measure the current default.

Anorien, same map, seed and seats as the stock control. The brain ran only on Pro AI's side. In mixed games a 2:1 lead
at two samples in a row can decide the result early; these are **not** all eliminations. Some pairs reuse stock controls.

| Pro AI settings | 2v2 format | Pairs | Won/lost/undecided | Stock in those seats | Share gained |
|---|---|---:|---:|---:|---:|
| Round 7, 150% production | Good vs Evil, 30 minutes | 40 | 24/0/16 | 5/5/30 | +0.333 |
| Round 7, 150% production | Mixed, early call | 32 | 21/7/4 | 7/7/18 | +0.116 |
| 125% production | Mixed, early call | 32 | 8/16/8 | 7/7/18 | −0.053 |

Good finished 6 of 20 and Evil 18 of 20 in the full games. With EA's combat bonuses and the previous opening scripts,
the same brain finished 38 of 40. In an earlier experiment without any of the three bonuses or money gifts, two builds
lost all 17 mixed games between them.

- Two 1v1 and three 2v2 checks with Round 7 on both sides: all five Mordor armies reached three drummers and
  ordered several Mumakil forward on the same tick. Two assigned Haradrim or Easterlings to siege. Neither Mordor
  reached Mumakil in a separate 4v4. These checks ran to elimination or 20 minutes, not to measure win rates.
- Rohan keeps its stable against Mordor. Elves with fire arrows need a range, which the new opening rarely leaves
  space for. Forcing a range instead of the third farm lowered Rohan's income in all four matched checks.
- In one solo skirmish, an allied Mordor answered a Ctrl+B attack ping at the enemy camp within six seconds. The
  attack lost most of its force on the way. The ally regrouped, then gave up after three minutes. A reply is not a win.
- A one-human network game on Amon Sul and its replay matched object IDs, types and positions on all 261 frames
  checked (175–435). This does not establish synchronisation between two human clients.
- A separate solo skirmish saved at 5:03 resumed after a full restart. All three AIs issued orders and the ally
  answered a Ctrl+B beacon after loading.

## Earlier script-only results against the stock Hard AI (25 Dec 2026)

Same map, seed and seats played twice, once with this AI on the tested side and once with stock. Share is the tested
side's army and buildings as a part of both sides'.

| Suite | Pairs | Share gained | t | Won/lost/undecided | Stock on the same side |
|---|---|---|---|---|---|
| No free power points: 2v2, mixed teams, called at a 2:1 lead | 32 | +0.194 | 5.5 | 27/0/5 | 7/7/18 |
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

## Earlier native brain against the same scripts without it (25 Dec 2026)

Same scripts on both sides, the brain on for one side only.

| Suite | Pairs | Share gained | t | Won/lost/undecided | Same side without the brain |
|---|---|---|---|---|---|
| 2v2, mixed teams, Anorien | 32 | +0.178 | 7.1 | 18/0/14 | 5/5/22 |
| 1v1, Fords of Isen | 24 | +0.064 | 1.9 | 15/7/2 | 12/9/3 |

Rohan showed no gain in that 1v1 test. Choosing targets for archers made them worse than the engine's own choice (`counter_fire`, off).

Against the original Hard AI, 2v2 on Anorien, Good against Evil, full 30 minutes, 40 pairs: share +0.360 (t 7.7), won 28,
lost 0, undecided 12; the original AI on the same side won 5, lost 5. Evil won 20 of 20, Good 8 of 20.
