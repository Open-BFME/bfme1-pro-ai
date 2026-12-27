# Script search against a frozen AI

For headless native settings and staged tournaments against a stock opponent, see `bench/learn/NATIVE.md`.

Run from the repository root, in a private checkout with the extracted `game/` used for `pro-ai.txt`.
The example varies two paid hero purchase timings against the **frozen, no-bonus** Isengard and Mordor
scripts. Both sides use the same brain. Nothing edits the AI, builds a new executable or publishes a winner.

```sh
python3 -m unittest discover -s bench/learn -v             # no queue or extracted game needed
python3 bench/learn/search.py bench/learn/heroes.json build/study --lane "$LANE"
# Only with an assigned queue lane and game budget:
python3 bench/learn/search.py bench/learn/heroes.json build/study --lane "$LANE" --run --wait 25
```

The first search command only prints the seeded draw and cost. `--run` enables local builds, challenger
registration and nx jobs. Without `--wait`, it does one pass, leaving at most four outstanding jobs.
With it, poll every N seconds to completion. Interrupt and run the identical command again: `state.json`
records the plan, mod hashes, nx keys, results and decision, atomically, under a directory lock. Existing
keys are polled, not resubmitted. An interrupted submission can be repeated safely because nx keys are
content-based. Build names have a random suffix to avoid overwriting a registration after a lost reply;
**specs and opponent bytes**, not these names, determine the game. Keep `build/`, the study directory and
the code unchanged until done. Use a fresh directory for a new study. A failed game stops the search;
inspect `bench/nx game KEY` rather than treating it as a loss or silently replacing its seed.

## Design a study

Copy `heroes.json`. Those seeds are already used; choose fresh ones for new evidence. Each row is
`[seed, tested faction, opponent faction, 1v1 map, tested seat]`. Balance opponents, maps and seats in
both stages. Use distinct seeds even across seats (one independent observation per seed); 9001–9099 are
reserved. `nx` multiplies each by 1000. Limits are increasing multiples of 250 frames; 300 frames = 1 min.
Use distinct factions because `build.py` chooses the script library by faction, not by seat.

* `baseline` must already be registered from this checkout's `pro-ai.txt` (All). It is rebuilt for hash
  verification, not uploaded. Pin the All archive in `baseline_sha256`. The example uses `r7plain46a9`
  (`861520fb5656…`) and `brain-m7`; the historical `f150` still had economic bonuses. `variant` is mandatory. Challengers use their complete spec versus the same
  frozen base spec. The driver checks the opponent libraries, global INIs and faction routing before push,
  then verifies each game's mod, executable, settings, key and actual seats. `base.txt`, `c1.txt`, etc. in
  the output directory are reusable `build.py` inputs. Do not change features or game data mid-search.
* `grid` maps existing numeric `feature.parameter` names to distinct meaningful values, not ranges.
  Check their units and bounds in the feature. Don't tune cheats, summons, power pacing or feeding.
  The seed selects distinct non-default combinations without replacement. No new policy is created.
* With T train and H confirmation rows, K challengers cost `(K+1)T + 2H` games. Draw as many as the
  grid and budget permit, reserving **all** controls and confirmation first. Each control is shared by all
  challengers on the same case. A cache hit consumes a planned cell, not another worker game or extra vote.

## Interpret the decision

Training selects the highest **mean paired change** (first drawn breaks ties). Ended games score +1 or −1
from the player-dead byte. Otherwise use the mean of three smoothed shares minus 0.5: kills vs losses,
building kills vs losses, and own vs opponent earnings. A share is `(x+1)/(x+y+2)`. These are cheap proxies,
not value-weighted trades or wins. `leave_one_out` shows which arm would have won without each training seed
and its delta on the omitted seed; the folds overlap and are diagnostic only.

The single finalist is locked before any holdout job, even if training was weak. Only real eliminations
change the outcome ordering win > open at the horizon > loss. No early headcount call. `sign_p` is the
one-sided exact sign test on non-tied paired outcomes under exchangeable signs; `positive` counts paired
score gains, **not** wins. A finalist merits review only at p ≤ 0.05 with more wins, no more losses and a
positive paired score change on confirmation. At eight pairs even four improvements and no setbacks aren't
enough. Retaining baseline means insufficient evidence, not equivalence. Don't tune on these confirmation
seeds or promote automatically; inspect behaviour and regressions and test on fresh games first.
