# Native strategy tournaments (headless tests only)

This is separate from `search.py`. Keep the Gondor-only mod, stock Hard Isengard, map (Fords of Isen), brain seat, executable and exact cap fixed within each comparison. Only the **tested** side gets a brain. Requires `bench/series.py` and its matching `bench/nx` for live execution. Dry planning and tests are local; the native parser test uses a C++98 compiler.

## Build one family

In the isolated compiler environment from `bench/README.md`, build `build/fast2.exe` with `bench/mkexe.sh` as usual, then:

```sh
python3 -B bench/learn/adapter.py "$OPEN_BFME" "$RETAIL" build/learn.exe
python3 -B bench/speedpatch.py --open-bfme "$OPEN_BFME" --define SPEED_V3=1 build/learn.exe build/learn-v3.exe
sha256sum build/learn-v3.exe
# Only with an assigned lane, using a new, unused variant name:
bench/nx variant "$VARIANT" build/learn-v3.exe
```

The adapter stages a private copy of `native/`, binds exact source anchors and calls only `native/build.py --test`. Neither the original sources nor `payload.bin` change. `bindings.py` is reviewed **source**, not study input. This public example exposes cavalry farm-raiding idle and trip times, in frames. For another family, replace that one module, compile again and establish no-setting parity against the original test executable before searching. Check the ordered logs as in `bench/README.md`; absence of a difference in the final score alone is insufficient.

`BOUNDS` supplies the allowed names and inclusive (low, default, high) integer triples to both Python and C++. The binding must preserve the original defaults. Keep choices tactical, never bonuses, visibility, legality checks or order limits. Non-default values are sent once per game in lexical order, e.g. `BFME_TUNE=idle=20,trip=225`. The empty vector omits the variable. The native parser rejects aliases, explicit defaults, malformed numbers, unknown, repeated, out-of-range and out-of-order fields; it emits a `tune` acknowledgement for a supplied vector. The queue key includes the exact environment and executable bytes.

## Freeze and run

Use a new directory, pinned bytes and fresh, authorized seeds. Save this shape as `study.json` (replace pins, registration names and **all** example seeds):

```json
{
  "build":"your-gondor-build",
  "mod_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "variant":"your-lane-native",
  "exe_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "arms":{"earlier":{"idle":20},"shorter":{"trip":225}},
  "screen_cap":6500,
  "screen":[1,2,3,4],
  "holdout":[5,6,7,8,9,10]
}
```

```sh
python3 -B -m unittest discover -s bench/learn -v
python3 -B bench/learn/tournament.py study.json build/trial --lane "$LANE" --background --reserve 2
# Finite unattended search: at most 30 games, one unfinished at a time. Repeat unchanged to resume.
python3 -B bench/learn/tournament.py study.json build/trial --lane "$LANE" --background --reserve 2 --run --budget 30 --seconds 7200
```

Dry-run only prints the plan. The command runs synchronously, not as a service. Background admission, reserve and window apply to both stages (see `bench/README.md`); omit `--background --reserve 2` for normal foreground priority. Budget must cover **all** cells, `(1 + arms) × (screen + holdout)`, including cached games. Each seed is used in one stage at one seat (alternating 0,1); every active arm faces that same case. `base` is always included. Use an even count ≥4 per stage. Choose a screening horizon **after** the tactic normally acts. A low `changed_decision_logs` count (number of paired `brain` streams with different ordered contents) indicates weak exposure, not equivalence. Inspect actual orders; shorter logs alone can differ.

Only a severe regression stops an arm: at least four additional actual losses vs non-lost controls across **both** seats with different decision streams, no wins and no avoided control loss. This is a cost heuristic, not a significance test. Ties and mixed evidence advance together. If none survive, stop without opening holdout. The final stage always uses fresh 9000-frame cases and cannot select a new pool. `control_then_arm` reports paired outcomes, e.g. `CL` means control alive at cap, challenger eliminated. W/L require actual elimination; C never means a win. No strength ranking, proxy score, winner selection or automatic adoption. Small holdouts and multiple arms need independent follow-up; never retune on them.

`plan.json` pins settings, scheduling and tools under a study lock. Each stage writes a frozen manifest, a resumable series directory (raw receipts, traces, results and a running `report.txt`) and an atomic `*-report.json` with paired comparisons; screening survivors freeze before holdout. `--seconds` bounds each series invocation. Leave all files intact. A nonzero series exit, X, incomplete or duplicate results, missing decisions or mismatched native acknowledgement blocks advancement. Fix the cause before resuming unchanged; never swap seeds or count a launch error as a loss.
