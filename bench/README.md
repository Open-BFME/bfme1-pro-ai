# Exact headless comparisons

These are **test runners**, not player executables. `SPEED_V3=1` opts into extra loading, script lookup and pathfinding hooks at build time. Without it `speedpatch.py` uses the existing speed layer. The exact frame limit is independent and off unless explicitly passed to a rebuilt runner.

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
