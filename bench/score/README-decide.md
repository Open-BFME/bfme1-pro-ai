# The decision score

`score.py` says whether a build wins. `decide.py` says how it decides, beside top players. **It is not a score to climb:** it stands beside the wins and never replaces them. A build that looks more like a player and wins less is worse.

```sh
python3 bench/score/decide.py build/score/NAME/quick.json [OTHER/quick.json ...] [--json OUT.json]
```

Instead of a result of `score.py`, any folder with traces (`*.jsonl.gz`) will do. Only 1v1 games count; our side is player 4. It takes seconds and plays nothing.

## Where the players' numbers come from

159 ranked games of Patch 2.22 (7.0.23 to 7.0.27) were played back in the engine itself and agree with the checksums that the players' machines recorded every 100 frames. What stood where was then written down like a trace of `watch`: every 20 seconds, and only what that player could see. **The same code measures both sides.** `pros.json` holds quartiles for each faction from 1v1 games, no game, name or price. Prices come from your own ini files.

## Signs

- `*` outside the middle half of the players. Not set when the build is further out on the side of those who won.
- `<` players who won and players who lost differ clearly (all factions together, p < 0.05 by shuffling, and this faction does not point the other way).
- `$` pays: in the first 8 minutes of games that last 10 or more, it separates later winners from losers, among the players (186) **and** among 446 games of our own builds with the same faction and opponent, in the same direction. Of all differences, close these first.

## The decisions

| Line | Exactly |
|---|---|
| his 40% | further than 0.6 of the way between the two keeps |
| army | battalions, heroes, monsters, engines. Value = list price x men left x health |
| big visit | 3 or more units and 40% of the army's value in his 40%; a gap of 40 s ends it |
| fight of a battalion | it strikes at a unit of his army, or one within 350 strikes at it. Ends with death if it is gone at the next look. Combined battalions have not died |
| odds | value of both sides within 350 of each fighting battalion |
| all but the cheapest | list price over 120: no Orcs, no Peasants |
| value that still lives | value alive / list price of everything trained so far; called troops left out |
| lost outer farm | gone and further than 700 from the keep, also when its owner sold or tore it down |
| houses felled | the engine's own counter |
| healed | came to a Well under 85%, left at least 10 points better |

## Read it with care

- Players meet players, a build meets EA's AI or older builds. Large gaps mean something, small ones do not.
- Every 20 seconds is coarse: a raid of 15 seconds can be missed, on both sides alike.
- 80% of the players' games are on Fords of Isen, all on castle maps.
- `$` is no proof of cause. The 446 games are repeats of fewer situations by similar builds.

Checks: `python3 -m unittest bench.test_decide`.
