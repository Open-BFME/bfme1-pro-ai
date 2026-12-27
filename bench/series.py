"""Finite exact Gondor vs stock Hard Isengard series. Dry run unless --run --budget N."""
import argparse
from collections import Counter, defaultdict
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import match, nxq

MAP = 'map mp fords of isen'
NAME = r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}'
FIELDS = set('id build variant exe_sha256 mod_sha256 seed seat cap params'.split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def watch_policy():
    source = Path('native/behaviours/list.h').read_text()
    table = source.split('static const Behaviour LIST[] = {')[1].split('};')[0]
    names = []
    for line in table.splitlines():
        text = line.partition('//')[0].strip()
        if text:
            m = re.fullmatch(r'\{\s*"(\w+)",\s*\w+,\s*\d+,\s*([01])\s*\},?', text)
            require(m, f'unknown behaviour definition: {text}')
            if m[2] == '1':
                names.append(m[1])
    require(names and 'watch' not in names and '"watch"' in table, 'expected defaults and optional watch')
    return ','.join(names + ['watch'])


def unique_fields(items):
    d = dict(items)
    require(len(d) == len(items), 'duplicate JSON field')
    return d


def plan(specs, lane):
    require(re.fullmatch(NAME, lane), 'invalid lane')
    require(isinstance(specs, list) and specs, 'expected non-empty manifest array')
    ids, games, jobs, registrations = set(), set(), [], {}
    for i, spec in enumerate(specs):
        require(isinstance(spec, dict) and FIELDS <= spec.keys() <= FIELDS | {'watch'}, f'job {i}: wrong fields')
        for field in ('id', 'build', 'variant'):
            require(re.fullmatch(NAME, spec[field]), f'job {i}: bad {field}')
        require(spec['build'] != 'stock', f'job {i}: expected a registered Gondor build')
        require(spec['id'] not in ids, f'duplicate id: {spec["id"]}')
        ids.add(spec['id'])
        exe, mod = spec['exe_sha256'], spec['mod_sha256']
        require(all(re.fullmatch('[a-f0-9]{64}', h) for h in (exe, mod)), f'job {i}: bad SHA-256')
        for field, digest in (('variant', exe), ('build', mod)):
            require(registrations.setdefault((field, spec[field]), digest) == digest,
                    f'job {i}: conflicting {field} hashes')
        seat, seed, cap = spec['seat'], spec['seed'], spec['cap']
        require(all(type(n) is int for n in (seat, seed, cap)) and seat in (0, 1) and
                1 <= cap <= 9000 and 0 < seed <= 2147483, f'job {i}: bad seat/seed/cap')
        params = spec['params']
        require(re.fullmatch(r'[A-Za-z0-9_,=:+.\-]{0,255}', params), f'job {i}: bad params')
        identity = (exe, mod, params, seed, seat)
        require(identity not in games, f'job {i}: duplicate logical game')
        games.add(identity)
        env = [f'BFME_BRAINPLAYERS={seat+1}', f'BFME_EXACT_CAP={cap}']
        if params:
            env.append('BFME_TUNE=' + params)
        watch = spec.get('watch', '')
        require(watch == '' or watch == watch_policy(), f'job {i}: watch must be defaults followed by watch')
        cmd = ['run', lane, spec['build'], '1v1', '--pair', 'Gondor,Isengard', '--map', MAP,
               '--seat', str(seat), '--seed', str(seed), '--max-frame', str(cap), '--variant', spec['variant']]
        if watch:
            cmd += ['--census', '--counters']
            env.append('BFME_BRAIN=' + watch)
        for pair in env:
            cmd += ['--env', pair]
        require(match.check_exact_cap(env, cap), 'missing exact cap')
        if watch:
            env += ['BFME_CENSUS=1', 'BFME_COUNTERS=1']
        expected = dict(exe=exe, mod=str(nxq.Q/'mods'/(mod+'.big')), variant=spec['variant'], map=MAP,
                        seed=seed*1000, slots=f'4,4,{seat},0;4,5,{1-seat},1', noobs=False,
                        max_frame=cap, every=250, stop=None, env=sorted(env))
        expected['key'] = nxq.key(expected)
        jobs.append(dict(spec=spec, cmd=cmd, expected=expected))
    return jobs


def validate(spec, receipt, rows):
    seat, frame, cap = spec['seat'], receipt['frame'], spec['cap']
    require(type(frame) is int and 0 < frame <= cap, 'bad terminal frame')
    events = defaultdict(list)
    states = []
    for r in rows:
        require(r.get('f', -1) <= frame, 'trace overshoot')
        events[r['ev']].append(r)
        if r['ev'] in ('s', 'end'):
            states.append(r)
    require(not events['fatal'], 'fatal runner event')
    require([r['sides'] for r in events['templates']] == [['Civilian', 'Neutral', 'Observer', 'Rohan',
            'Gondor', 'Isengard', 'Mordor']], 'wrong faction templates')
    require([(r['seed'], r['mapmask']) for r in events['launch']] == [(spec['seed']*1000, 899)], 'wrong launch')
    slots = [[5, 0, -1, -2, -1], [4, 1, seat, 4, 0], [4, 2, 1-seat, 5, 1]] + [[1, -1, -1, -1, -1]] * 5
    require([r['d'] for r in events['slots'] if r['when'] == 'post'] == [slots], 'wrong Hard slots')
    frames = list(range(250, frame, 250)) + [frame]
    require([s['f'] for s in states] == frames and rows[-1] is states[-1], 'missing or trailing state')
    require([r['f'] for r in events['h'] if r['f'] > 0] == frames and
            all(type(r['h']) is int for r in events['h']), 'incomplete hash stream')
    g, e = f'Player_{seat+1}', f'Player_{2-seat}'
    for state in states:
        require(state['exact_cap'] == cap, 'missing/wrong exact cap acknowledgement')
        require([(p['i'], p['n'], p['side']) for p in state['p'][4:6]] ==
                [(4, g, 'Gondor'), (5, e, 'Isengard')], 'wrong ownership')
    for event in ('brain', 'nx'):
        owners = {r['player'] for r in events[event]}
        require(owners <= {4} and (frame <= 250 or owners), f'wrong or missing {event} owner')
    require([r['f'] for r in events['brain_cost']] == frames[:-1], 'wrong brain cadence')
    prior = 0
    for r in events['brain_cost']:
        for field in ('orders', 'refused'):
            require(len(r[field]) > 5 and all(x == 0 for i, x in enumerate(r[field]) if i != 4), 'non-Gondor activity')
        require(0 <= r['orders'][4]-prior <= 150, 'order budget exceeded')
        prior = r['orders'][4]
    require(not events['brain_cost'] or prior, 'no native orders')
    if spec.get('watch'):
        for event in ('c', 'census'):
            require([r['f'] for r in events[event]] == frames, f'incomplete {event}')
        require({u['seen_by'] for u in events['unit']} <= {4} and (frame <= 101 or events['unit']), 'wrong watch owner')
        require(events['c'][0]['c'][g+'|nx_Brain'] == 1, 'Gondor brain off')
        require(not any(k.startswith(e+'|nx_') for r in events['c'] for k in r['c']), 'Isengard NX counters')
    else:
        require(not (events['c'] or events['census'] or events['unit']), 'unexpected probes')
    last = states[-1]
    dead = [p['dead'] & 255 for p in last['p'][4:6]]
    require(all(flag in (0, 1) for flag in dead), 'invalid death flag')
    if receipt['why'] == 'maxframe':
        require(not events['end'] and frame == cap and not last['vcend'] and not any(dead), 'not a live cap')
        outcome = 'C'
    else:
        require(receipt['why'] == last['ev'] == 'end' and len(events['end']) == 1 and
                0 < last['vcend'] <= frame and sum(dead) == 1, 'not a single elimination')
        outcome = 'L' if dead[0] else 'W'
    return outcome, events


def observations(events):
    # Exclude terminal cleanup, and never infer kills from disappearing unit IDs.
    states = [s for s in events['s'] if not s['vcend']]
    if not states:
        return {}
    through = states[-1]['f']
    g = states[-1]['p'][4]
    out = dict(through=through, money=g['money'], lost=g['lost'], blost=g['blost'], bkilled=g['bkilled'])
    for state in states:
        if state['f'] == 1500:
            opening = state['p'][4]
            out.update(money1500=opening['money'], lost1500=opening['lost'])
    censuses = [r for r in events['census'] if r['f'] <= through]
    if censuses:
        names = censuses[-1]['names']
        out.update(farms=names.count('4:GondorFarmMultiplayer'), mills=names.count('5:LumberMill'))
    units = [u for u in events['unit'] if u['f'] <= through]
    knights = [r['f'] for r in censuses if '4:GondorKnightHorde' in r['names']]
    knights += [u['f'] for u in units if u['player'] == 4 and u['name'] == 'GondorKnightHorde']
    if knights:
        out['first_knight'] = min(knights)
    foes = {(u['f'], u['id']): u['kind'] for u in units if u['player'] == 5}
    fights = [(u['f'], u['target']) for u in units if u['player'] == 4 and u['fighting'] and
              u['name'] in ('GondorKnightHorde', 'GondorFighterHorde') and (u['f'], u['target']) in foes]
    if fights:
        out['engagement'] = min(fights)[0]
    blows = sorted({f for f, target in fights if foes[f, target] & 64})
    if blows:
        out['contact'] = blows[0]
        for a, b in zip(blows, blows[1:]):
            if b-a > 200:
                out['second_contact'] = b
                break
    strikes = [r['f'] for r in events['brain'] if r['by'] == 'realm' and r['do'] == 'raze' and r['f'] <= through]
    if strikes:
        out['raze'] = strikes[0]
        before = [s['p'][4]['bkilled'] for s in states if s['f'] < strikes[0]]
        if before:
            out['since_raze'] = g['bkilled'] - before[-1]
    return out


def summary(jobs, results):
    def counts(rows):
        c = Counter(r['outcome'] for r in rows)
        return ' '.join(f'{k}:{c[k]}' for k in 'WLCX')
    lines = [f'Gondor vs stock Hard Isengard | {len(results)}/{len(jobs)} | {counts(results.values())}',
             'C = alive at exact cap; X = invalid/failed. Worker wall includes game startup and worker polling,',
             'excludes queue, client polling and download. Cache hits retain original wall; do not sum as throughput.',
             'Matched by seed/seat/cap/probes; no proxy wins. Unfinished cells: ...']
    arms, cases = {}, defaultdict(dict)
    for j in jobs:
        s = j['spec']
        arm = (s['exe_sha256'], s['mod_sha256'], s['params'])
        tag = arms.setdefault(arm, f'A{len(arms)+1}')
        cases[s['seed'], s['seat'], s['cap'], bool(s.get('watch'))][tag] = results.get(s['id'])
    matched = [case for case in cases.values() if len(case) == len(arms) and all(case.values())]
    for (exe, mod, params), tag in arms.items():
        lines.append(f'{tag} exe={exe[:12]} mod={mod[:12]} params={params!r} | complete blocks n={len(matched)} '
                     + counts(c[tag] for c in matched))
    for (seed, seat, cap, probes), case in cases.items():
        cells = [f"{tag}:{r['outcome']}@{r['frame']}" if r else f'{tag}:...' for tag, r in case.items()]
        lines.append(f'{seed}/{seat} f{cap} {"watch" if probes else "normal"} ' + ' '.join(cells))
    lines += ['', 'Observations through last live sample. Missing = not observed, not zero. money, units/buildings lost and',
              'buildings killed are global counters. External farms/mills: census (250f), not map control proof.',
              'First Knight: earliest census or watch (100f). Engagement: soldiers/Knights fighting a seen enemy;',
              'contact: same vs buildings; second after >200f gap, not necessarily new units.',
              'raze = first decision; since_raze = global building kills since previous sample, not strike attribution.']
    for r in results.values():
        details = r['error'] if 'error' in r else ' '.join(f'{k}={v}' for k, v in r['observed'].items())
        lines.append(f"{r['id']} {r['outcome']} f{r['frame']} {r['wall']}s {details}")
    return '\n'.join(lines) + '\n'


def atomic(path, data, *, immutable=False):
    tmp = path.with_suffix('.tmp')
    # A crash between chmod and link can leave a read-only temporary under the lock.
    tmp.unlink(missing_ok=True)
    tmp.write_text(data)
    if immutable:
        tmp.chmod(0o400)
        os.link(tmp, path)
        tmp.unlink()
    else:
        tmp.replace(path)


def verify(root, job):
    s, expected = job['spec'], job['expected']
    key = expected['key']
    receipt = root/f'{key}.json'
    trace = root/f'{key}.jsonl'
    row = dict(id=s['id'], key=key, frame=None, wall=None, job=receipt.name, trace=None, outcome='X')
    try:
        raw = receipt.read_bytes()
        row['job_sha256'] = hashlib.sha256(raw).hexdigest()
        j = json.loads(raw)
        row.update(frame=j['frame'], wall=j['wall'])
        for k, value in expected.items():
            require(j[k] == value and type(j[k]) is type(value), f'wrong receipt {k}: {j[k]}')
        require(j['why'] in ('end', 'maxframe'), f"worker failure: {j['why']}")
        require(type(j['wall']) in (float, int) and math.isfinite(j['wall']) and j['wall'] > 0, 'invalid wall')
        require(j['tele'] == str(nxq.Q/'tele'/trace.name), 'wrong trace path')
        raw = trace.read_bytes()
        row.update(trace=trace.name, trace_sha256=hashlib.sha256(raw).hexdigest())
        outcome, events = validate(s, j, [json.loads(line) for line in raw.splitlines()])
        row.update(observed=observations(events), outcome=outcome)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError) as exc:
        row['error'] = f'{type(exc).__name__}: {exc}'
    return row


def nx(deadline, *args):
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError('series deadline')
    return subprocess.check_output(['bench/nx', *args], text=True, timeout=min(150, left))


def fetch(root, keys, deadline):
    if not keys:
        return
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        nx(deadline, 'fetch-many', tmp, *keys)
        for key in keys:
            src = Path(tmp)/f'{key}.jsonl'
            dest = root/src.name
            src.chmod(0o400)
            try:
                os.link(src, dest)
            except FileExistsError:
                require(src.read_bytes() == dest.read_bytes(), f'conflicting trace {key}')


def run(options, jobs):
    deadline = time.monotonic() + options.seconds
    root = options.run_dir.resolve()
    frozen = root/'plan.json'
    plan_text = json.dumps(dict(lane=options.lane, background=options.background, window=options.window,
                                reserve=options.reserve, jobs=jobs), sort_keys=True, indent=2)
    if frozen.exists():
        require(frozen.read_text() == plan_text, 'study changed; resume exactly the frozen plan')
    else:
        tmp = frozen.with_suffix('.tmp')
        entries = set(root.iterdir())
        require(not entries or (entries == {tmp} and tmp.read_text() == plan_text), 'nonempty study directory without plan')
        atomic(frozen, plan_text, immutable=True)
    accepted_path = root/'accepted.json'
    accepted = json.loads(accepted_path.read_text()) if accepted_path.exists() else {}
    result_path = root/'results.json'
    prior = {r['id']: r for r in json.loads(result_path.read_text())} if result_path.exists() else {}
    results = {}

    def publish():
        ordered = {j['spec']['id']: results[j['spec']['id']] for j in jobs if j['spec']['id'] in results}
        atomic(result_path, json.dumps(list(ordered.values()), indent=2) + '\n')
        atomic(root/'report.txt', summary(jobs, ordered))

    def record(job):
        row = verify(root, job)
        name = row['id']
        if name in prior and any(row.get(k) != prior[name].get(k) for k in
                                 ('key', 'outcome', 'frame', 'wall', 'job_sha256', 'trace_sha256')):
            row.update(outcome='X', error='published evidence changed or missing')
        results[name] = row
        print(name, row['key'], row['outcome'], row.get('error', row['frame']), flush=True)

    for j in jobs:
        if j['spec']['id'] in prior or (root/(j['expected']['key']+'.json')).exists():
            record(j)
    publish()
    while len(results) < len(jobs):
        started = time.monotonic()
        batch = [j for j in jobs if j['spec']['id'] not in results][:options.window]
        requests = []
        background = [] if options.background else None
        for job in batch:
            key = job['expected']['key']
            s = job['spec']
            requests.append([key, None if key in accepted else job['cmd'], s['exe_sha256'], s['mod_sha256']])
            if options.background and accepted.get(key) == 'new':
                background.append(key)
        packet = dict(requests=requests, background=background, reserve=options.reserve)
        lines = nx(deadline, 'series', json.dumps(packet)).splitlines()
        ready, traces, changes = [], [], {}
        for job, line in zip(batch, lines, strict=True):
            key = job['expected']['key']
            state, raw = json.loads(line)
            if state == 'submitted':
                k, state = raw.split()[:2]
                require(k == key and state in ('new', 'cached', 'queued', 'failed'), f'bad submission: {raw}')
            elif state == 'deferred':
                require(options.background and key not in accepted, f'unexpected deferral {key}')
            else:
                require(state in ('pending', 'running', 'done', 'failed'), f'unexpected state {state}')
                receipt = json.loads(raw)
                require(receipt['key'] == key, f'unexpected key for {key}')
                if state in ('done', 'failed'):
                    ready.append((job, raw))
                    if state == 'done' and receipt.get('why') in ('end', 'maxframe'):
                        traces.append(key)
            changes[key] = state
            if state != 'deferred':
                accepted.setdefault(key, state)
        atomic(accepted_path, json.dumps(accepted))
        with (root/'events.jsonl').open('a') as log:
            print(json.dumps(dict(time=time.time(), states=changes)), file=log)
        fetch(root, traces, deadline)
        for job, raw in ready:
            atomic(root/(job['expected']['key']+'.json'), raw, immutable=True)
            record(job)
        if ready:
            publish()
        elif not set(changes.values()) & {'cached', 'failed'}:
            interval = 20 if set(changes.values()) == {'deferred'} else 8
            time.sleep(max(0, min(started+interval, deadline) - time.monotonic()))
    require(time.monotonic() < deadline, 'series deadline')
    failed = [name for name, r in results.items() if r['outcome'] == 'X']
    require(not failed, 'failed games: ' + ', '.join(failed))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('run_dir', type=Path)
    p.add_argument('--lane', required=True)
    p.add_argument('--run', action='store_true')
    p.add_argument('--budget', type=int, help='maximum games including cache hits; required with --run')
    p.add_argument('--window', type=int, help='foreground 1..12 (default 4), background 1..4 (default 1)')
    p.add_argument('--seconds', type=int, default=1800, help='wall deadline per invocation (default 1800)')
    p.add_argument('--background', action='store_true', help='admit only when no foreground work pending/running')
    p.add_argument('--reserve', type=int, default=1, help='idle workers left free in background mode (default 1)')
    args = p.parse_args(argv)
    if args.window is None:
        args.window = 1 if args.background else 4
    require(1 <= args.window <= (4 if args.background else 12), 'window out of range')
    require(args.seconds > 0 and args.reserve >= 1, 'expected positive seconds and reserve')
    require(args.background or args.reserve == 1, '--reserve requires --background')
    jobs = plan(json.loads(args.manifest.read_text(), object_pairs_hook=unique_fields), args.lane)
    if not args.run:
        print(json.dumps(jobs, indent=2))
        return
    require(args.budget is not None and len(jobs) <= args.budget, 'need --budget covering the entire study')
    args.run_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(args.run_dir, os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f'{args.run_dir}: series already running') from None
        run(args, jobs)
    finally:
        os.close(fd)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f'series: {exc}')
