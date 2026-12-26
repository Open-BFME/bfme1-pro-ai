# Predicting eliminations from completed nx games

Offline only. No queue access, live orders, external packages or changes to scoring. From the repository root, with Python 3.10+ and **private** copies of `done/KEY.json` and `tele/KEY.jsonl` (the original `s` and `end` lines suffice):

```sh
python3 -m bench.analysis.victory done tele \
  --variants 'brain-m7' --holdout 2000 3000 6000 9000 \
  --since 1798250040 --audit audit.csv > summary.json
python3 -m unittest discover -s bench/analysis -v
```

Choose reviewed **full variant names** (regex), held-out **raw** seeds (nx seed 2 is 2000) and a forward cutoff (`finished`, epoch seconds) *before* comparing scores. `later` includes all jobs from that time, `later_holdout` is its intersection with the withheld seeds. The other splits are disjoint by seed across maps, seat swaps and builds. Use `--exclude-source SOURCE ...` for known input, stress or handicap campaigns; inspect variant and environment even after the automatic exclusions. A variant is **not** a mod or a bonus setting. `--builds names.json` accepts an exact mod-digest to verified name mapping. Unknown digests remain visible. The no-bonus All build `r7plain46a9` starts with `861520fb5656`; `brain-m7` also ran older builds with economic bonuses. Verify the full mod hash in the audit before attributing results.

- `--audit` records each job's disposition, trace integrity, effective slots, build, source, environment and label. `winner` is +1 for team 0, −1 for team 1, blank if unobserved. `--players players.csv` exports the live snapshots used for analysis, keyed by job, frame, team and physical start position. Keep both files private. No trace path from a summary is followed.
- A scenario is the map, seed and both teams' physical seats and factions. A repeated series of the same sampled player fields in that scenario, including a shorter censored prefix, counts once. Prefer earlier splits, no-stop runs, then longer traces. This is not an engine state hash. Nonidentical variants of the same scenario are correlated; see `seeds`, `scenarios` and `equal_seed_delta` (mean of per-seed accuracy differences).
- Optional `--pairs trials.csv` compares **declared** trials. Columns: `study,base,test,team` with two job keys and a team number (0 or 1, **not** a seat). One row per study/scenario/team. This uses the named arms before automatic deduplication, validates matching setups and requires no-stop runs. Verify the opponent, side mask and builds yourself. Wins/losses require observed elimination by the earlier frame limit; the remainder are open. `*_leads` are alarms for the specified side before that deadline, not wins. If a change only helps finish an already won fight the two counts can disagree sharply.

## Reading the scores

Five frames/s. Only jobs without stopping enabled enter the comparisons. No player may already be defeated at a fixed checkpoint, and observations must extend at least 500 frames beyond it. Compare predictions with **later victory events** at which exactly one whole side has its defeated flag set. `correct` counts correct directions with ½ for equal signals, not a percentage; divide by `ends`. `gains` and `regressions` compare balance with head on the same games. Called and frame-limited games are never labeled by their last lead. Censored games may differ systematically from observed finishes, so this is not a calibrated win probability.

`head` uses the current units + 3 × (buildings built − lost). Each margin is (team 0 − team 1) / total, tied at zero if absent. `balance` adds half the standing building margin and subtracts half the cumulative loss margin, weighting Gondor and Rohan losses twice. This is a rough population adjustment, **not** a gold valuation. `pressure` sums each player's largest count within 900 of one enemy's structure centroid. It need not represent a joint attack. Neither pressure nor kills, income or buildings razed enter balance.

`head_call` replays `bench.match.called` on live samples. `balance_call` tests two consecutive same-direction margins of at least 0.4 in magnitude starting at frame 1500. Both exclude alarms at or beyond the cap. `frames_saved` is hypothetical, including censored runs, not wall time. A low error rate on completed eliminations does not validate replacing the stop rule. `finishing` instead asks whether a lead turns into an **observed win within ten more minutes**, using the first current alarm by frame 6000 on 9000-frame jobs with all players alive. Split by whether the trailing side's net standing building count fell by at least three over the preceding 750 frames. This window can be scored even if a match remains open at 30 minutes.
