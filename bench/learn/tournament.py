"""Freeze matched native arms; screen large elimination regressions, then test survivors once."""
import argparse
import collections
import fcntl
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import adapter
from bindings import BOUNDS

ROOT = adapter.ROOT
NAME = r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}'
PIN = {'build', 'variant', 'exe_sha256', 'mod_sha256'}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError(f'duplicate JSON key in {pairs}')
    return obj


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def design(config, lane, *, background=False, window=None, reserve=1):
    if window is None:
        window = 1 if background else 4
    if not 1 <= window <= (4 if background else 12) or reserve < 1:
        raise ValueError('expected foreground window 1..12 or background window 1..4 and positive reserve')
    if not background and reserve != 1:
        raise ValueError('--reserve requires --background')
    if set(config) != PIN | {'arms', 'screen_cap', 'screen', 'holdout'}:
        raise ValueError('expected pins, arms, screen_cap, screen and holdout')
    for name in [lane, config['build'], config['variant']]:
        if not re.fullmatch(NAME, name):
            raise ValueError(f'invalid registration or lane: {name}')
    for key in ('exe_sha256', 'mod_sha256'):
        if not re.fullmatch('[0-9a-f]{64}', config[key]):
            raise ValueError(f'must pin {key}')
    if config['build'] == 'stock' or not isinstance(config['arms'], dict):
        raise ValueError('expected a registered Gondor build and named arms')
    cap = config['screen_cap']
    if type(cap) is not int or not 1 <= cap < 9000:
        raise ValueError('screen_cap must be shorter than the 9000-frame holdout')
    seen = set()
    for stage in ('screen', 'holdout'):
        seeds = config[stage]
        if not isinstance(seeds, list) or len(seeds) < 4 or len(seeds) % 2:
            raise ValueError(f'{stage}: use an even number of seeds (at least four)')
        for seed in seeds:
            if (type(seed) is not int or not 1 <= seed <= 2147483 or 9001 <= seed <= 9099
                    or seed in seen):
                raise ValueError(f'duplicate, reserved or unsafe seed {seed}')
            seen.add(seed)
    arms = {'base': ''}
    for arm, params in sorted(config['arms'].items()):
        if not re.fullmatch('[a-z][a-z0-9_]{0,31}', arm) or arm in arms:
            raise ValueError(f'invalid or reserved arm name: {arm}')
        text = adapter.canonical(params)
        if text in arms.values():
            raise ValueError(f'{arm}: duplicate strategy (including defaults)')
        arms[arm] = text
    if len(arms) < 2:
        raise ValueError('no challengers')
    return dict(lane=lane, background=background, window=window, reserve=reserve,
                pins={k: config[k] for k in sorted(PIN)}, bounds=BOUNDS, arms=arms,
                screen=config['screen'], screen_cap=cap, holdout=config['holdout'], holdout_cap=9000,
                maximum_games=len(seen)*len(arms))


def manifest(plan, stage, arms):
    return [dict(plan['pins'], id=f'{arm}-{seed}-{i%2}', seed=seed, seat=i%2,
                 cap=plan[stage + '_cap'], params=plan['arms'][arm])
            for i, seed in enumerate(plan[stage]) for arm in arms]


def freeze(path, obj):
    text = json.dumps(obj, indent=2, allow_nan=False) + '\n'
    if path.exists():
        if path.read_text() != text:
            raise ValueError(f'{path}: frozen study changed')
    else:
        tmp = path.with_suffix('.tmp')
        tmp.write_text(text)
        tmp.replace(path)


def decisions(trace, params):
    digest = hashlib.sha256()
    ack = []
    count = 0
    with trace.open() as lines:
        for line in lines:
            event = json.loads(line)
            if event['ev'] == 'tune':
                ack.append(event['params'])
            if event['ev'] == 'brain':
                digest.update(line.encode())
                count += 1
    if not count or ack != ([params] if params else []):
        raise ValueError(f'{trace}: missing decisions or incorrect BFME_TUNE acknowledgement {ack}')
    return digest.hexdigest()


def evaluate(jobs, run, screen):
    rows = read(run/'results.json')
    if ([r['id'] for r in rows] != [j['id'] for j in jobs]
            or len({r['key'] for r in rows}) != len(jobs)):
        raise ValueError(f'{run}: incomplete, duplicate or misordered results')
    groups = collections.defaultdict(list)
    for job, row in zip(jobs, rows):
        if row['outcome'] not in ('W', 'L', 'C'):
            raise ValueError(f'{run}: failed job {row}')
        digest = decisions(run/row['trace'], job['params'])
        groups[job['id'].split('-')[0]].append((row['outcome'], digest))
    reports, advance = {}, ['base']
    for arm, games in groups.items():
        pairs = collections.Counter()
        extra_losses, changed = [], []
        for i, ((control, base_hash), (candidate, digest)) in enumerate(zip(groups['base'], games, strict=True)):
            pairs[control + candidate] += 1
            if digest != base_hash:
                changed.append(i)
            if candidate == 'L' and control != 'L':
                extra_losses.append(i)
        # A cap is not a victory. Never prune a tie, a win, one-seat-only harm or a mixed signal.
        prune = (screen and len(extra_losses) >= 4 and len({i % 2 for i in extra_losses}) == 2
                 and set(extra_losses) <= set(changed) and not pairs['LC']
                 and not any(outcome == 'W' for outcome, _ in games))
        reports[arm] = dict(control_then_arm=pairs, changed_decision_logs=len(changed), pruned=prune)
        if arm != 'base' and not prune:
            advance.append(arm)
    return dict(results_sha256=hashlib.sha256((run/'results.json').read_bytes()).hexdigest(),
                comparisons=reports, **({'advance': advance} if screen else {}))


def run_study(plan, directory, budget, seconds):
    if budget < plan['maximum_games'] or seconds < 1:
        raise ValueError('reserve the full plan including all ties; use positive seconds')
    files = ['bench/learn/' + f for f in ('tournament.py', 'adapter.py', 'bindings.py', 'tune.h')]
    hashes = {f: hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
              for f in files + ['bench/series.py', 'bench/nx', 'bench/nxq.py', 'bench/match.py']}
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f'{directory}: tournament already running') from None
        freeze(directory/'plan.json', dict(plan, inputs=hashes))
        arms = list(plan['arms'])
        for stage in ('screen', 'holdout'):
            if len(arms) == 1:
                print('All challengers eliminated; holdout unused.')
                break
            jobs = manifest(plan, stage, arms)
            path, run = directory/f'{stage}.json', directory/stage
            freeze(path, jobs)
            cmd = [sys.executable, '-B', 'bench/series.py', path, run, '--lane', plan['lane'],
                   '--run', '--budget', str(len(jobs)), '--window', str(plan['window']),
                   '--seconds', str(seconds)]
            if plan['background']:
                cmd += ['--background', '--reserve', str(plan['reserve'])]
            subprocess.run(cmd, cwd=ROOT, check=True, timeout=seconds + 60)
            summary = evaluate(jobs, run, stage == 'screen')
            freeze(directory/f'{stage}-report.json', summary)
            print(stage, json.dumps(summary), flush=True)
            if stage == 'screen':
                arms = summary['advance']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--lane', required=True)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--budget', type=int, default=0)
    parser.add_argument('--background', action='store_true', help='admit only on an idle queue')
    parser.add_argument('--reserve', type=int, default=1, help='idle workers to leave free in background mode')
    parser.add_argument('--window', type=int, help='foreground 1..12 (default 4), background 1..4 (default 1)')
    parser.add_argument('--seconds', type=int, default=1800, help='per stage')
    args = parser.parse_args()
    plan = design(read(args.config), args.lane, background=args.background, window=args.window, reserve=args.reserve)
    print(json.dumps(plan, indent=2), flush=True)
    if args.run:
        run_study(plan, args.directory.resolve(), args.budget, args.seconds)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f'tournament: {exc}')
