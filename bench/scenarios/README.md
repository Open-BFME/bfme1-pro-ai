# Small battles on Patch 2.22

A fixture for the **headless runner only**. Answer “what does this behaviour do in contact?” without waiting for two economies to buy the units. Not a strength test. Run from the repository root; Python uses only the standard library. The build also needs the usual Open-BFME-1 toolchain, private Wine build prefix and plain headless runner (before adding the brain and speed layer).

```sh
python3 bench/scenarios/build.py "$OPEN_BFME" "$RETAIL" "$RUNNER" arena.exe
python3 bench/speedpatch.py --open-bfme "$OPEN_BFME" arena.exe fast-arena.exe
bench/nx variant "$VARIANT" fast-arena.exe
python3 -B -m unittest discover -s bench/scenarios
```

Give `VARIANT` a new name prefixed by your queue lane. `build.py` hooks **a temporary copy** of `native/brain.cpp` and invokes only `native/build.py --test`. No behaviour registration or player payload changes. Use a registered All build with normal combat modifiers on both sides. The examples use the no-bonus `r7plain46a9` (`861520fb5656…`); the arena needs its own instrumented variant, not `brain-m7`. Never install the arena exe for play.

## Run

```sh
arena() { python3 bench/scenarios/arena.py "$@"; }
arena run "$LANE" "$VARIANT" r7plain46a9 cavalry --seeds 101 102 103  # preview only
# Only with an assigned lane and budget:
arena run --submit "$LANE" "$VARIANT" r7plain46a9 cavalry --seeds 101 102 103 > riders.jsonl
# Once both arms of all three pairs finish:
arena score riders.jsonl
```

`run` prints the proposed nx commands by default. Only `--submit` queues games and prints one manifest row per job. At most three seeds (six jobs) per submission. `--dry-run` prints the exact nx commands instead. Resubmitting the same command reuses nx's content cache. `score` fetches by key, caches metadata and telemetry under `tele/`, and accepts multiple manifests of **the same comparison**. It rejects unfinished, failed, missing, mismatched or duplicate pairs rather than dropping observations. Inspect any failure with `bench/nx game KEY`. If a local trace was damaged, remove its local cached copy before fetching again.

| Preset | Player_1 (A) | Player_2 (B) | A test policy | B policy in both runs |
|---|---|---|---|---|
| `cavalry` | `rider:3` | `uruk,pike,uruk/bow:2` | `cavalry` | `pikes,shields` |
| `trolls` | `troll:4/drum:2` | `fire:4` | `drummers,trolls` | `0` |
| `siege` | `easterling,haradrim/catapult:2` | `knight:3` | `pikes,shields` | `cavalry` |

Each row of a force takes up to four units separated by commas; `:N` repeats a unit and `/` begins a second row behind the first. A rider is a Rohirrim battalion, a bow is a crossbow battalion, `fire` is an Elven Warrior battalion with fire arrows and heavy armour, `elf` is the same battalion without either. `UNITS` in `arena.py` defines the roster, costs and expected starting strength. The factions follow the forces. One faction per side.

```sh
# Change forces only; keep the preset policies. Both arms get the new forces.
arena run --submit "$LANE" "$VARIANT" r7plain46a9 cavalry --force-a knight:2 --force-b pike,uruk/bow --seeds 104
# Isolate trolls.cpp on top of drummer control. No other native behaviours enabled.
arena run --submit "$LANE" "$VARIANT" r7plain46a9 trolls --control drummers --test drummers,trolls --seeds 105
# Independent opponent policy and cheap screening: eight successive encounters per seed.
arena run --submit "$LANE" "$VARIANT" r7plain46a9 siege --opponent 0 --rounds 8 --seeds 106 107 > screen.jsonl
# Repeat the test arm in two distinct jobs. Score fails on any trajectory, brain-event or state hash mismatch.
arena run --submit "$LANE" "$VARIANT" r7plain46a9 trolls --repeat --seeds 108 > repeat.jsonl
```

Policies are comma-separated names in `native/behaviours/list.h`, evaluated in native priority order. `0` (default control) means only the common attack-move driver. Every eight seconds an unclaimed, non-fighting battalion attack-moves to a visible enemy, or on first deployment to a fixed waypoint if no enemy is visible. This uses normal fog, claims and the native order budget on both sides. The driver logs as `brain`. Choose field behaviours: a policy requiring a scripted team, tech, an ally, a particular building or time of game may do nothing here. Check `events` and `no_damage`.

## What is measured

* Fords of Isen, fixed seats. After startup the harness clears `AI_On` on both Hard AIs so scripts do not recruit, combine or redirect the fixtures. The keeps, terrain and engine remain. It removes outside troops, workers and creep lairs, spawns the requested armies on default teams at frame 35 and applies the two elf upgrades through the horde at 40. The seed also shifts the two lines laterally. Units can auto-acquire before orders start.
* Frames 45 through 245: 41 snapshots over 40 seconds. Scores require full rosters, HP and upgrade checks at the start, consistent ownership and IDs, all snapshot counts, zero nearby uninvited combatants, correct policies and a fresh order budget. Unselectable construction workers are removed but not counted as intruders. A retreat may reach a keep: this is not an empty flat map. The nx poll may overshoot; only the requested frames and 250-frame hashes count.
* `lost` = sum of list price × fraction of initial HP missing per unit, clamped at zero for promotions/healing. `inflicted` uses enemy losses. These are damage-equivalent gold, not refunds, actual spending, or permanent kills. No discounts or shared research cost. `net = inflicted - lost`; `delta = test net - control net` from A's view. `men`, `orders` and `destroyed_cost` are [A,B]. `destroyed_cost` counts **only completely gone** hordes or single entities at list price, to distinguish a costly retreat from a wipeout. `win`/`loss` only on force elimination, `draw` on mutual elimination, `open` if both survive. `first_hit_s` is the first sampled HP loss. `seconds_per_pair` sums both jobs' worker wall time (including startup, excluding queue wait) divided by encounters.
* **Confirm with fresh seeds and one round** (default): a new game per arm. First snapshots, including positions and IDs, must match across arms. `--repeat` adds an ignored environment tag for a distinct nx key; do not count repeats as independent samples.
* **Screen only** with `--rounds 2..12`. Each 250-frame cycle clears the previous units, resets the native brain and deploys a new line after an eight-second gap. The engine clock, RNG, players and terrain do **not** reset. Later paired starts need not be identical; `max_start_drift` reports maximum paired displacement in map units. The summary averages within each seed before computing the standard error across seeds. Never use the number of rounds as the independent sample count or infer match wins from this test.
