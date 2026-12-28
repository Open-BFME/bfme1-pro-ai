# The scorecard

One command scores any build of the AI: all four factions against all four, both seats, eight maps, eight opponents, then team games. The main number is **how much of EA's Hard bonus the AI can give away and still win half its games**. Beside it stand the weakest cells, how the play differs from top players, and every fault with its game key.

## Run it

You need a bench server (`bench/nx`), a checkout with `game/` (`extract.py`), and a test exe with the exact frame limit, registered as in `bench/README.md`.

```sh
python3 bench/score/maps.py "$GAME_DIR" > build/maps.json          # once; made from EA's files, keep it private
python3 bench/score/score.py play build/score/NAME --tree . --spec @pro-ai.txt \
  --variant "$VARIANT" --exe-sha256 "$SHA256" --lane "$LANE" --maps build/maps.json \
  --pro ../released:@pro-ai.txt --pro-brain second --size quick --run
```

`--game-maths` loads the game's own `msvcr71.dll`, as on Windows, instead of Wine's, whose sine differs in the last digit; such games are never compared with the others.

The same command goes on where it stopped. It writes `NAME/quick.txt` to read and `NAME/quick.json` for machines. `--size standard` keeps the quick games and adds to them. `report` writes the two files again from the games that are there. Compare two candidates, which must have had the same opponents, seeds and limit:

```sh
python3 bench/score/score.py compare build/score/OLD/standard.json build/score/NEW/standard.json
```

| Size | Games | Nine at once | The overall number moves by luck | Two candidates are told apart from |
|---|---:|---:|---:|---|
| quick | 64 | 10 to 13 min | 5 points | 20 points, or 0.10 in points a game on the same seeds |
| standard | 256 | 45 to 60 min | about 3 | 12 points, or 0.05 |
| full | 640 | about 2 h | about 2 | 7 points, or 0.03 |

The luck of quick was measured on three blocks of the same AI; the others follow from the number of games. For one faction take twice these numbers. "Told apart" means eight times in ten, with one false alarm in twenty.

Each size contains every faction, matchup, opponent and map kind. A new candidate first registers 54 small archives, about six minutes. Names end in the hash of their content, so a registration never changes its meaning.

## The opponents

- **ea-0, ea-33, ea-67, ea-100:** EA's Hard AI with none, a third, two thirds or all of its bonus. `rivals.py` scales it, using `features/fair.py`, which knows all its places.

| Part of EA's bonus | All of it | Scaled |
|---|---|---|
| Damage | 150% | in proportion |
| Armour | +50% | in proportion |
| Training speed and farm income (one number in the engine) | 150% | in proportion |
| Money from scripts, 33 places | 200 to 5,000 each | in proportion |
| Castle towers, wall trebuchets, posterns | free, list price 75 to 1,600 | pays the rest of the price, once it can spare that part of 1,000 more |

Only on or off, and left on at every level: the scripts count enemy units through the fog of war. There are no early powers: EA's scripts that hand out power points belong to the campaign and are switched off in skirmish. The command point limit is the same for everybody.

- **rush, boom, turtle:** the same AI at 33%, with other numbers in its scripts. *rush* attacks from the first minute and every 45 seconds, with two farms in the base. *boom* builds up to eight farms and stays at home until minute 9. *turtle* never attacks. Seen in 56 games: Gondor, Rohan and Isengard do this; Mordor's rush comes late and its boom sends out orcs early, so those are little more than ea-33.
- **pro:** any other checkout, given with `--pro`: the released AI or an earlier version of the new one. If it needs another native brain than the tested one, build an exe with both (`brains.py`) and say `--pro-brain second`; `same` if both use the one in the exe, `none` for scripts only.

**Mirrors.** The engine picks an AI's scripts by the text of its faction's `Side`, so two Gondors would get the same ones. `mods.py` therefore turns a faction that is not in the match into a second Gondor whose `Side` is `gondor`. A twin plays the same game but not step by step. Native code or scripts that compare a side must ignore capitals or they will misjudge a mirror here; the unit names are the usual ones. Team games stay within one pair of factions a side.

## How to read it

- **Result:** a win needs the elimination of the other side within 30 minutes. **Alive at the limit is never a win.** "Holds even" is a second, softer number in which alive counts half; use it to see progress while wins are rare.
- **Wins half at x%:** a logistic curve through won and not won at the four levels, from 1v1 games only. All factions share its steepness. The range holds 90%. "Below 0%" means it does not win half even against an opponent without any bonus.
- **Crashes** count as not won, and are listed. **A launch that stalls** (frame -1) is a fault of the machine: it is tried three times and is never a loss.
- **Compare:** the change in points with its 90% range, wins that only one of the two has, and better/worse for each pair of games (won sooner, alive, lost later).
- `--block 1`, `2`, ... plays the same games with other seeds. `score.py noise A.json B.json` shows how far the score moves by luck alone.
- `--other-maps FILE` replaces the maps, for a check on ground nobody has worked on: `{"duel": {"map mp x": ["kind", [0], [1]]}, "teams": {"2": {...}, "3": {...}}}` with the start places of both sides, counted from 0.
- **No game is stopped early.** On 384 games of the released AI the 2:1 rule of `match.py --stop` would have saved 44% of the frames, but of the 116 games it calls won, 28 were never finished, and it calls 13 later wins lost.

## Play beside top players

`human.json` holds the ranges of 486 player-games from 243 ranked 1v1 replays: 10%, 25%, median, 75%, 90%, number of player-games. A star marks a value outside the middle half. **A replay holds commands, a trace holds what happened.** They do not always measure the same thing:

| Measure | From our trace | From replays |
|---|---|---|
| Gold into soldiers, heroes, buildings | list price of what appeared, soldiers up to 20 and heroes up to 40 seconds after the mark | list price of what was ordered, less cancels; refused orders count too |
| Upgrades and research | what is left of the gold spent, so all errors end up here: read it to about 5 points | list price of what was ordered |
| Army | share of the gold in soldiers so far, by kind | the same, from orders |
| Farms held | farms standing at that minute, in the base and outside | placed so far, lost ones not subtracted, so too high; Fords of Isen only |
| Attacks | two or more battalions stand in the enemy's 40% of the way between the bases; a gap of 40 seconds ends an attack | orders to two or more units into the same 40%, a gap of 30 seconds ends it; heroes count |
| First blow at a building | a battalion is seen fighting an enemy building | first attack order on a building whose type is known |
| Orders a minute | the native brain's own orders. Those of the scripts are not in a trace | every order to a unit |
| Idle battalions, gold unspent | yes | not in a replay, so there is no range |

Merged battalions count as the two they were made of. Called units cost nothing, and neither do Mordor's orcs, on both sides of the table; in "army" orcs count with their list price of 100. Units come from the behaviour `watch`, every 20 seconds, so what lived shorter is missed.

## Faults it looks for

Crash; never started; five or more battalions that neither fight nor get further than 600 from one spot for four minutes; fewer than three buildings in five minutes; 5,000 gold unspent for five minutes; more than 150 orders in 50 seconds; over a quarter as many orders refused as given; units called within 650 of a base or outpost.

## Files

`score.py` the command, `cells.py` the games, `rivals.py` and `mods.py` the opponents, `brains.py` two brains in one exe, `games.py` the queue, `trace.py` one game, `stats.py` the arithmetic, `maps.py` the map list. Checks: `python3 -m unittest bench.test_score`.
