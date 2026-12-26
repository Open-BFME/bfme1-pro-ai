"""Seeded script duels. Plan locally; --run fills at most four nx slots, --wait polls them."""
import argparse
import fcntl
import itertools
import json
import math
from pathlib import Path
import random
import re
import statistics
import time

import games


def design(config, defaults):
    if not all(type(config[k]) is int for k in ('seed', 'budget', 'train_frames', 'confirm_frames')):
        raise ValueError('seed, budget and frame limits must be integers')
    if not all(config[k] and isinstance(config[k], str) for k in ('baseline', 'variant')):
        raise ValueError('name the registered control and executable variant')
    if not re.fullmatch('[0-9a-f]{64}', config['baseline_sha256']):
        raise ValueError('pin the baseline All archive SHA-256')
    train, confirm = config['train'], config['confirm']
    if len(train) < 2 or len(confirm) < 5:
        raise ValueError('need at least two training and five independent confirmation cases')
    seen = set()
    for seed, side, enemy, mp, seat in train + confirm:
        if type(seed) != int or not 1 <= seed <= 2147483 or 9001 <= seed <= 9099 or seed in seen:
            raise ValueError(f'duplicate, reserved or unsafe seed {seed}')
        seen.add(seed)
        if (side == enemy or {side, enemy} - games.FACTIONS or type(seat) is not int or seat not in (0, 1)
                or mp not in games.MAPS):
            raise ValueError(f'invalid 1v1 case at seed {seed}')
    short, long = config['train_frames'], config['confirm_frames']
    if not 0 < short < long or short % 250 or long % 250:
        raise ValueError('need increasing frame limits in steps of 250')

    grid = config['grid']
    names = sorted(grid)
    if not names or math.prod(len(grid[k]) for k in names) > 10000:
        raise ValueError('choose a small, nonempty grid (at most 10000 combinations)')
    for k, values in grid.items():
        if len(set(values)) != len(values) or not all(type(x) in (int, float) and math.isfinite(x) for x in values):
            raise ValueError(f'{k}: need distinct numeric values')
    options = [dict(zip(names, v)) for v in itertools.product(*(grid[k] for k in names))]
    options = [p for p in options if p != defaults]
    # Pay for every control and the entire holdout before drawing any challengers.
    n = min(len(options), (config['budget'] - 2*len(confirm)) // len(train) - 1)
    if n < 1:
        raise ValueError('no challenger fits: check non-default grid and budget')
    drawn = random.Random(config['seed']).sample(options, n)
    return {'base': defaults, **{f'c{i}': p for i, p in enumerate(drawn, 1)}}


def compare(pairs):
    differences = [a['score'] - b['score'] for a, b in pairs]
    signs = [a['outcome'] - b['outcome'] for a, b in pairs]
    better = sum(d > 0 for d in signs)
    worse = sum(d < 0 for d in signs)
    # One observation per seed, not per sample. Ties (including two timeouts) give no evidence.
    n = better + worse
    p = sum(math.comb(n, i) for i in range(better, n+1)) / 2**n
    def counts(g):
        return {label: g.count(x) for x, label in [(1, 'won'), (-1, 'lost'), (0, 'open')]}
    return dict(pairs=len(pairs), delta=statistics.mean(differences), sd=statistics.stdev(differences),
                positive=sum(d > 0 for d in differences), better=better, worse=worse, sign_p=p,
                tested=counts([a['outcome'] for a, b in pairs]), base=counts([b['outcome'] for a, b in pairs]))


def leave_one_out(pairs, cases):
    # A one-seed fluke can win a tiny grid. Score the choice made without that seed, for diagnosis only.
    deltas = {arm: [a['score'] - b['score'] for a, b in rows] for arm, rows in pairs.items()}
    omitted = {}
    for i, case in enumerate(cases):
        best = max(deltas, key=lambda a: statistics.mean(deltas[a][:i] + deltas[a][i+1:]))
        omitted[str(case[0])] = dict(selected=best, delta=deltas[best][i])
    return omitted


def advance(state, play, save):
    config, jobs = state['plan']['config'], state['jobs']
    for stage in ('train', 'confirm'):
        arms = list(state['plan']['arms']) if stage == 'train' else ['base', state['finalist']]
        pending = 0
        for arm in arms:
            for case in config[stage]:
                tag = f'{arm}:{case[0]}'
                if tag in jobs and 'result' in jobs[tag]:
                    continue
                if pending == 4:
                    return False
                play(arm, case, config[stage + '_frames'], jobs.setdefault(tag, {}))
                save()
                pending += 'result' not in jobs[tag]
        if pending:
            return False
        def results(arm):
            return [state['jobs'][f'{arm}:{case[0]}']['result'] for case in config[stage]]
        controls = results('base')
        pairs = {arm: list(zip(results(arm), controls)) for arm in arms[1:]}
        stats = {arm: compare(rows) for arm, rows in pairs.items()}
        if stage == 'train':
            if 'finalist' not in state:
                state['training'] = stats
                state['leave_one_out'] = leave_one_out(pairs, config['train'])
                state['finalist'] = max(stats, key=lambda a: stats[a]['delta'])
                save()  # Freeze the sole challenger before even the first holdout control runs.
                print('training', json.dumps(stats), 'confirming only', state['finalist'], flush=True)
        else:
            r = state['confirmation'] = stats[state['finalist']]
            passed = (r['sign_p'] <= 0.05 and r['tested']['won'] > r['base']['won']
                      and r['tested']['lost'] <= r['base']['lost'] and r['delta'] > 0)
            state['decision'] = 'review finalist' if passed else 'retain baseline'
            save()
            print('confirmation', state['finalist'], json.dumps(r), state['decision'])
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--lane', required=True)
    parser.add_argument('--run', action='store_true', help='actually build, push and queue games')
    parser.add_argument('--wait', type=int, default=0, help='poll interval (seconds, min 10); default: one pass')
    args = parser.parse_args()
    if args.wait and (not args.run or args.wait < 10):
        parser.error('--wait needs --run and at least 10 seconds')
    config = json.loads(args.study.read_text())
    base, defaults = games.reference(config)
    arms = design(config, defaults)
    plan = dict(config=config, lane=args.lane, base=base, arms=arms, inputs=games.fingerprint())
    total = len(arms)*len(config['train']) + 2*len(config['confirm'])
    print(json.dumps(arms), total, 'games including controls and confirmation', flush=True)
    if not args.run:
        return
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/'state.json'
    with (directory/'lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = dict(plan=plan, builds={}, jobs={})
        if path.exists():
            state = json.loads(path.read_text())
            if state['plan'] != plan:
                raise ValueError('lane, plan or build inputs changed; refusing to mix experiments')
        def save():
            temp = directory/'state.tmp'
            temp.write_text(json.dumps(state, indent=2, allow_nan=False) + '\n')
            temp.replace(path)
        save()
        play = games.Runner(state, directory, save)
        while not advance(state, play, save):
            print(sum('result' in j for j in state['jobs'].values()), '/', total, 'done', flush=True)
            if not args.wait:
                return
            time.sleep(args.wait)


if __name__ == '__main__':
    main()
