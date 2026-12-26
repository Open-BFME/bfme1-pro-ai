"""Offline, side-symmetric forecasts of later eliminations from nx telemetry."""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

from bench.analysis.history import environment, read, save_audit, save_players, unique


def margin(state, value):
    a, b = (sum(map(value, side)) for side in state)
    return (a-b)/(a+b) if a+b else 0


def signals(state):
    head = margin(state, lambda p: p.units + 3*p.buildings)
    buildings = margin(state, lambda p: p.buildings)
    # Good has roughly half Evil's command cap. This is a coarse loss proxy, not a price list.
    losses = margin(state, lambda p: p.lost * (2 if p.faction in ('Rohan', 'Gondor') else 1))
    return dict(head=head, buildings=buildings, attrition=-losses, earned=margin(state, lambda p: p.earned),
                kills=margin(state, lambda p: p.killed), razed=margin(state, lambda p: p.razed),
                pressure=margin(state, lambda p: p.pressure), balance=head + (buildings-losses)/2)


def balance_call(live):
    last = 0
    for frame, state in live.items():
        if frame < 1500:
            continue
        score = signals(state)['balance']
        side = 1 if score >= .4 else -1 if score <= -.4 else 0
        if side and side == last:
            return frame, side
        last = side
    return None


def credit(score):
    return 1 if score > 0 else 0 if score < 0 else .5


def at_frame(games, frame):
    eligible = [g for g in games if g.eligible(frame)]
    labeled = [g for g in eligible if g.winner]
    result = dict(eligible=len(eligible), ends=len(labeled), censored=len(eligible)-len(labeled))
    if not labeled:
        return result
    rows = [{k: credit(g.winner * x) for k, x in signals(g.live[frame]).items()} for g in labeled]
    by_seed = defaultdict(list)
    for g, r in zip(labeled, rows):
        by_seed[g.seed].append(r['balance'] - r['head'])
    result.update(correct={k: sum(r[k] for r in rows) for k in rows[0]},
                  ties={k: sum(r[k] == .5 for r in rows) for k in rows[0]},
                  gains=sum(r['balance'] > r['head'] for r in rows),
                  regressions=sum(r['balance'] < r['head'] for r in rows),
                  seeds=len(by_seed), scenarios=len({g.scenario for g in labeled}),
                  equal_seed_delta=mean(map(mean, by_seed.values())))
    return result


def stopping(games, current):
    calls, remaining, errors = [], [], []
    unknown = saved = 0
    for g in games:
        call = g.call if current else balance_call(g.live)
        # match.py checks max_frame before the stop rule.
        if not call or call[0] >= g.job['max_frame']:
            continue
        f, side = call
        saved += g.job['frame'] - f
        if not g.winner:
            unknown += 1
            continue
        calls.append(f)
        remaining.append(g.job['frame'] - f)
        if side != g.winner:
            errors.append(g.key)
    return dict(labeled_calls=len(calls), wrong=errors, censored_calls=unknown, frames_saved=saved,
                median_call_on_ends=median(calls) if calls else None,
                median_lead_on_ends=median(remaining) if calls else None)


def finishing(games):
    """Can a live lead be converted within ten minutes? Require an observed full window."""
    groups = defaultdict(Counter)
    for g in games:
        if g.job['stop'] or g.job['max_frame'] != 9000 or not g.call:
            continue
        f, side = g.call
        if f > 6000 or not g.eligible(f, gap=0) or (not g.winner and g.job['frame'] < 9000):
            continue
        defender = int(side > 0)
        net = sum(a.buildings-b.buildings for a, b in zip(g.live[f-750][defender], g.live[f][defender]))
        group = groups['down_3_or_more' if net >= 3 else 'other']
        group['calls'] += 1
        group['won_in_10m'] += int(g.winner == side and g.job['frame'] <= f+3000)
        group['won_by_30m'] += int(g.winner == side and g.job['frame'] <= 9000)
    return groups


def evaluate(games):
    full = [g for g in games if not g.job['stop']]
    return dict(counts=Counter(g.job['why'] for g in games), no_stop=len(full),
                no_stop_ends=sum(bool(g.winner) for g in full), frames=sum(g.job['frame'] for g in full),
                head_call=stopping(full, True), balance_call=stopping(full, False), finishing=finishing(full),
                checkpoints={f: at_frame(full, f) for f in (1500, 2250, 3000, 3750)})


def paired(games, rows):
    """Count actual finishes by the common deadline versus leads on the same side."""
    def setup(g):
        env = environment(g.job)
        return g.scenario, env.get('BFME_SLOTS', g.job['slots']), g.job['noobs'] or 'BFME_NOOBS' in env

    index = {g.key: g for g in games}
    results, seen = defaultdict(Counter), set()
    for row in rows:
        study, team = row['study'], int(row['team'])
        a, b = (index[row[k]] for k in ('base', 'test'))
        key = (study, a.scenario, team)
        if (setup(a) != setup(b) or team not in (0, 1) or a.key == b.key or key in seen
                or a.job['stop'] or b.job['stop']):
            raise ValueError(f'not a unique, same-scenario, no-stop pair: {row}')
        seen.add(key)
        cap = min(g.job['max_frame'] for g in (a, b))
        result = results[study]
        result['pairs'] += 1
        sign = 1 if team == 0 else -1
        for label, g in (('base', a), ('test', b)):
            if not g.winner and g.job['frame'] < cap:
                raise ValueError(f'incomplete observation: {g.key}')
            result[label+'_wins'] += int(g.winner == sign and g.job['frame'] <= cap)
            result[label+'_losses'] += int(g.winner == -sign and g.job['frame'] <= cap)
            for metric, alarm in [('head', g.call), ('balance', balance_call(g.live))]:
                result[label+'_'+metric+'_leads'] += int(bool(alarm and alarm[0] < cap and alarm[1] == sign))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('done', type=Path)
    parser.add_argument('tele', type=Path)
    parser.add_argument('--variants', type=re.compile, required=True, help='full-match regex of reviewed variants')
    parser.add_argument('--exclude-source', nargs='+', default=[])
    parser.add_argument('--holdout', type=int, nargs='+', required=True, help='raw seeds (not divided by 1000)')
    parser.add_argument('--since', type=float, required=True, help='first finished epoch in forward check')
    parser.add_argument('--builds', type=Path, help='JSON mapping exact mod digests to build names')
    parser.add_argument('--audit', type=Path, help='private job-level CSV')
    parser.add_argument('--players', type=Path, help='private per-player CSV of live snapshots')
    parser.add_argument('--pairs', type=Path, help='matched no-stop CSV: study,base,test,team')
    args = parser.parse_args()
    builds = json.loads(args.builds.read_text()) if args.builds else {}
    raw, audit = read(args.done, args.tele, args.variants, set(args.holdout), args.since, builds, args.exclude_source)
    games = list(unique(raw, audit))
    if args.players:
        save_players(args.players, games)
    if args.audit:
        save_audit(args.audit, audit)
    result = dict(jobs=len(audit), traces=Counter(r['trace'] for r in audit.values()),
                  disposition=Counter(r['result'].split(' of ')[0] for r in audit.values()))
    if not games:
        parser.error(f'no usable matches: {result}')
    for split in ('dev', 'holdout', 'later'):
        group = [g for g in games if g.split == split]
        result[split] = evaluate(group)
        result[split]['by_size_at_3000'] = {n: at_frame([g for g in group if len(g.teams[0]) == n], 3000)
                                             for n in (1, 2, 4)}
    result['later_holdout'] = evaluate([g for g in games if g.split == 'later' and g.seed in args.holdout])
    if args.pairs:
        # Keep named trial arms even when another job replayed one of them exactly.
        with args.pairs.open(newline='') as f:
            result['paired'] = paired(raw, csv.DictReader(f))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
