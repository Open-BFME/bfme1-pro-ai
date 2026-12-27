# Exact headless comparisons

These are **test runners**, not player executables. `SPEED_V3=1` opts into extra loading, script lookup and pathfinding hooks at build time. Without it `speedpatch.py` uses the existing speed layer. The exact frame limit is independent and off unless explicitly passed to a rebuilt runner.

## Score a build

`bench/score/score.py` plays a fixed set of 64, 256 or 640 games over all factions, maps and opponents, including EA's Hard AI with none, a third, two thirds and all of its bonus. It says at which bonus the build wins half, where it is weakest, how it differs from top players and what went wrong, and it compares two builds on the same seeds. See `bench/score/README.md`.

## Finite studies (Linux, Python 3.10+)

For a budgeted search, follow `bench/learn/NATIVE.md`: build one headless family, freeze its settings and cases, then let `tournament.py` run a screen and a disjoint holdout. Each stage uses `series.py` and the batched `bench/nx` client. The separate `bench/checkpoint/README.md` diagnostic checks one instrumented predicate **offline**; it cannot resume, skip or score a game and is not a tournament binding.

For a standalone series from the repository root:

```sh
python3 -B bench/series.py manifest.json build/series --lane "$LANE" --background
# With an assigned lane and budget only; repeat unchanged to resume:
python3 -B bench/series.py manifest.json build/series --lane "$LANE" --background --run --budget 8 --seconds 1800
```

Use a JSON array like a tournament's `screen.json`: one object per game with unique `id`, registered `build` (Gondor only), `variant`, lowercase `exe_sha256` and `mod_sha256`, unscaled integer `seed` (1..2147483), `seat` (0 or 1), `cap` (1..9000) and canonical `params` (empty string omits `BFME_TUNE`). Optional `watch` must list the matching checkout's default-enabled behaviours in order followed by `,watch`; this adds census and counters. The series checks transport syntax, not strategy-specific knob semantics. Use only trusted matching registrations.

Without `--run` there are no writes or queue calls. Use one driver per lane and a new directory per study. Foreground `--window` is 1..12 unfinished games (default 4). `--background` defaults to 1 (max 4), leaving `--reserve` workers free (default 1). Any pending work or running key not known to be its own background submission pauses admission. This check isn't atomic with foreground arrival: an admitted game may overlap and is never preempted. Sustained demand can exhaust the deadline without an admission. No daemon or queue configuration change.

`plan.json` freezes the study. `accepted.json` and `events.jsonl` track admissions, deferrals and cache hits. `report.txt` and `results.json` update as receipts arrive; both can be partial. Require **exit 0 and all IDs**. W/L require elimination; C means alive at the exact cap; X is a failure, never a loss. Keep raw receipts and traces intact. Expiry stops the client, not queued games; resume the same command to recheck evidence and collect by key. The budget covers all manifest rows, including cache hits.

## Build two arms

From a clean test checkout, set `OPEN_BFME` to Open-BFME-1 with its compiler, `RETAIL` to the offline reference executable and `WINEPREFIX` to a private compiler prefix. Use a fresh output directory and unique variant names. `nx` requires a configured bench server.

```bash
set -euo pipefail
unset WAYLAND_DISPLAY DISPLAY
export WINEPREFIX="${WINEPREFIX:?}" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml='
bash -o pipefail bench/mkexe.sh "$OPEN_BFME" "$RETAIL"
python3 native/build.py "$OPEN_BFME" "$RETAIL" --test build/fast2.exe build/runner.exe
python3 bench/speedpatch.py --open-bfme "$OPEN_BFME" build/runner.exe build/base.exe
python3 bench/speedpatch.py --open-bfme "$OPEN_BFME" --define SPEED_V3=1 build/runner.exe build/v3.exe
sha256sum build/{base,v3}.exe
bench/nx variant "$LANE-base-$ID" build/base.exe
bench/nx variant "$LANE-v3-$ID" build/v3.exe
```

## Run the same game

Use a registered `BUILD` whose Gondor subset leaves Isengard stock. `SEED` and `SEAT` are shared by both arms; seat 0 uses brain player 1 and seat 1 uses player 2. No `--all`, probes or early call.

```bash
cap=9000
for arm in base v3; do
  bench/nx run "$LANE" "$BUILD" 1v1 --pair Gondor,Isengard --map 'map mp fords of isen' \
    --seat "$SEAT" --seed "$SEED" --variant "$LANE-$arm-$ID" \
    --max-frame "$cap" --env "BFME_EXACT_CAP=$cap" --env "BFME_BRAINPLAYERS=$((SEAT+1))"
done
```

Use **one** decimal value (1..2147483647, no leading zeros) for both options, especially with older remote `match.py` versions that don't validate them. Never set the limit through the host environment. The explicit `--env` and `--max-frame` are both part of the cache key. For a scripted client, call `bench.match.check_exact_cap(env, max_frame)` before submission and require `True`. Don't reuse a legacy executable or alias cache keys.

The runner flushes the actual terminal hash and state, even between regular samples. Engine `end` takes priority up to and including the cap. It stops logic there, letting the parent reap it (30-second exit guard if unattended). A new parent rejects a missing/wrong `exact_cap` acknowledgement or overshoot. With **any** parent check `bench/nx game KEY` and `bench/nx fetch KEY`: verify the executable and mod hashes, both cap settings, `exact_cap` on every `s`/`end`, and the final line matching the receipt. An alive `s` at the limit is censored, not a win. Compare the full ordered logs including decisions and hashes; exclude `t` and only `brain_cost`'s `kcycles_a_frame` and `most`. Never clip an overshoot. Run `python3 -m unittest bench.test_match` for offline parent checks.
