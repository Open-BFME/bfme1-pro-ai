# One integer decision, offline only

This is **not** a save loader. It identifies redundant settings for one completed,
deterministic headless game. Nothing is submitted, resumed or scored. A different
answer, even at the last decision, requires a real game **from the start**.

## Binding contract

Use only a trusted, audited, single-knob headless build (`native/build.py --test`
in a disposable source copy, never a player payload). Include `threshold.h` in
`native/brain.cpp` before `behaviours/list.h` and declare one static `Threshold`.
Call `configure(original)` on brain configuration. `original` and the optional
`BFME_TUNE=threshold=N` use one decimal digit, 0–9. No variable means the
original policy. The only permitted use of that environment input anywhere in
the build is this class.

Replace one `count >= original` by `probe.at_least(count)` with the exact same
nonnegative integer input. Reuse its answer, **not the parameter**, everywhere
including decision logging. Call `probe.finish_turn()` after `think(player)`;
at most one evaluation per turn. A `gate` row precedes the action. If unreachable,
`finish_turn` writes `value=yes=-1`; on an evaluated turn `yes` is 0 or 1. Both
are flushed because the runner and brain use separate FILE streams and an exact
cap can stop before the next native report. Confirm the instrumented default
against the uninstrumented test build before using certificates.

If the first k answers agree, the same deterministic simulation and brain take
the same path to query k+1 or termination. So long as the knob is *only* read
by this predicate, its recorded input is also the candidate's next input. Induct
over all queries, never over sampled position hashes. This argument does **not**
cover other consumers of the setting, another executable, additional knobs,
missing turns, nondeterministic simulation or untrusted receipts. It does not
infer bit-identical hidden state from telemetry.

## Read frozen diagnostic study results

From the test checkout, supply the original JSON manifest array and the matching
run directory with `results.json`. Each case must pin `id, build, variant,
exe_sha256, mod_sha256, seed, seat, cap, params, watch`; `params` is `""` or
`"threshold=N"`. Use `watch` with the enabled policies plus `watch` and census
and counter probes. Each result needs `id, key, outcome, frame` and run-relative
`job` (raw NX receipt) and `trace` (JSONL). Keep trusted raw files immutable;
job keys bind the requested inputs, not the contents of a trace.

```sh
python3 -B -m bench.checkpoint.guard MANIFEST.json RUN_DIR BASE_ID --original 6
python3 -B -m bench.checkpoint.guard MANIFEST.json RUN_DIR BASE_ID --original 6 --check OTHER_ID
```

Scope: Gondor alone vs stock Hard Isengard on Fords of Isen, diagnostic exact
cap 251–9000, sole Gondor decision cadence f6,11,… before termination. `no_op`
lists other digits that agree **only through this terminal frame**. `replay`
maps each remaining digit to its first different answer, not to the first
changed order. Don't expand one result into independent trials. Never reuse a
short-cap certificate for a longer match, another seed, seat or policy. A
complete match with no query can only establish that the branch was unreachable.

`--check` requires identical conditions except ID and setting. For a predicted
no-op it compares every ordered event through the terminal state; otherwise it
checks the entire prefix and the first flipped answer. Only `t` and the two
`brain_cost` timing fields are excluded. No result is written on a mismatch.

```sh
python3 -B -m unittest bench.checkpoint.test_guard bench.test_match
mkdir -p build
g++ -std=c++98 -Wall -Wextra -Werror bench/checkpoint/test_threshold.cpp -o build/test_threshold
build/test_threshold
```
