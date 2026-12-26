"""Build one-sided challengers and collect exact-horizon 1v1 samples from nx."""
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import secrets
from statistics import mean
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'bench')]
import big
import nxq

FACTIONS = set(nxq.FACT)
MAPS = {g['map'] for name, suite in nxq.SUITES.items() if name.startswith('1v1-') for g in suite()}


def fingerprint():
    h = hashlib.sha256()
    for pat in ('*.py', 'bench/learn/*.py', 'bench/nxq.py', 'features/*.py', 'game/libraries/*/*.map', 'game/data/ini/**/*.ini'):
        for path in sorted(ROOT.glob(pat)):
            h.update(str(path.relative_to(ROOT)).encode())
            h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def reference(config):
    import build
    base = build.parse(['@' + str(ROOT/'pro-ai.txt')])
    defaults = {}
    for name in config['grid']:
        feature, key = name.split('.')
        if feature not in base or feature in {'fair', 'points', 'power_pace', 'summon', 'spend_late'}:
            raise ValueError(f'{feature}: cannot tune absent features, bonuses, summons or feeding')
        params = inspect.signature(build.feature(feature).apply).parameters
        if key not in params or type(params[key].default) not in (int, float):
            raise ValueError(f'{name}: not a numeric parameter')
        defaults[name] = base[feature].get(key, params[key].default)
    return base, defaults


def render(base, params):
    # build.parse replaces the whole line on override; never drop the other settings.
    spec = {f: p.copy() for f, p in base.items()}
    for name, value in params.items():
        feature, key = name.split('.')
        spec[feature][key] = value
    return ''.join(f + (':' if p else '') + ','.join(f'{k}={v}' for k, v in p.items()) + '\n'
                   for f, p in spec.items())


def check_opponent(reference, duel, side):
    # NY is the frozen AI. Global INIs must also be byte-identical except for slot routing.
    actual = dict(big.entries(duel))
    changed = False
    for path, data in big.entries(reference):
        if path.startswith('libraries/'):
            changed |= actual.pop(path) != data
            path = path.replace('/nx_', '/ny_')
            got = actual.pop(path).replace(b'NY_', b'NX_').replace(b'NY ', b'NX ')
        else:
            if path == 'data/ini/playeraitypes.ini':
                for faction in FACTIONS - {side}:
                    suffix = f'_AI_{faction}Skirmish'.encode()
                    data = data.replace(b'NX' + suffix, b'NY' + suffix)
            got = actual.pop(path)
        if got != data:
            raise ValueError(f'{duel}: changed opponent or routing: {path}')
    if actual or not changed:
        raise ValueError(f'{duel}: expected only changes to NX libraries; changed={changed}, extra={list(actual)}')


def summarize(lines, case, limit):
    seed, side, enemy, mp, seat = case
    heroes = []
    for line in lines:
        if not line.startswith(('{"ev":"s"', '{"ev":"end"')):
            continue
        event = json.loads(line)
        players = {p['n']: p for p in event['p']}
        a, b = players[f'Player_{seat+1}'], players[f'Player_{2-seat}']
        if (a['side'], b['side']) != (side, enemy):
            raise ValueError(f'wrong seats for {case}')
        frame = event['f']
        if frame > limit:
            break
        heroes.append(a['heroes'])
        outcome = 0
        if event['ev'] == 'end':
            # automatch reads a word at the isPlayerDead byte; 256 is alive, 257 dead.
            outcome = (b['dead'] & 255) - (a['dead'] & 255)
            if abs(outcome) != 1:
                raise ValueError(f'ambiguous elimination at f{frame}: {case}')
        elif frame < limit:
            continue
        # An open game is not a win. Smooth sparse trades and keep every proxy below an elimination.
        def share(x, y):
            return (x+1)/(x+y+2)
        proxy = mean([share(a['killed'], a['lost']), share(a['bkilled'], a['blost']),
                      share(a['earned'], b['earned'])]) - 0.5
        stats = {k: a[k] for k in ('killed', 'lost', 'bkilled', 'blost', 'earned', 'units')}
        return dict(frame=frame, outcome=outcome, score=outcome if outcome else proxy,
                    mean_heroes=mean(heroes), enemy_earned=b['earned'], **stats)
    raise ValueError(f'missing sample at f{limit} or earlier elimination: {case}')


def nx(*args):
    return subprocess.check_output(['bench/nx', *map(str, args)], cwd=ROOT, text=True, timeout=240).strip()


class Runner:
    def __init__(self, state, directory, save):
        self.state, self.directory, self.save = state, directory, save
        self.plan = state['plan']
        self.config, self.lane = self.plan['config'], self.plan['lane']
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', self.lane):
            raise ValueError('invalid lane name')
        for arm, params in self.plan['arms'].items():
            (directory/f'{arm}.txt').write_text(render(self.plan['base'], {} if arm == 'base' else params))

    def build(self, arm):
        # A lost push acknowledgement must never cause a registration to be overwritten.
        name = f'{self.lane}-{secrets.token_hex(6)}-{arm}'
        cmd = [sys.executable, 'build.py', name, '@' + str(self.directory/f'{arm}.txt')]
        if arm != 'base':
            cmd.extend(['--vs', '@' + str(self.directory/'base.txt')])
        print('building', name, flush=True)
        with (self.directory/f'{arm}.log').open('w') as log:
            subprocess.run(cmd, cwd=ROOT, stdout=log, timeout=600, check=True,
                           env=dict(os.environ, PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1'))
        groups = {c[1] for c in self.config['train'] + self.config['confirm']} if arm != 'base' else {'All'}
        mods = {}
        for group in groups:
            mod = ROOT/'build'/f'{name}.{group}.big'
            if arm != 'base':
                base = self.state['builds']['base']['local']
                check_opponent(ROOT/'build'/f'{base}.All.big', mod, group)
            mods[group] = nxq.sha(mod)
        if arm == 'base' and mods['All'] != self.config['baseline_sha256']:
            raise ValueError(f"rebuilt baseline differs from the study: {mods['All']}")
        remote = self.config['baseline'] if arm == 'base' else name
        if arm != 'base':
            print(nx('push', name), flush=True)
        self.state['builds'][arm] = dict(remote=remote, local=name, mods=mods)
        self.save()

    def __call__(self, arm, case, limit, job):
        if arm not in self.state['builds']:
            self.build(arm)
        build = self.state['builds'][arm]
        seed, side, enemy, mp, seat = case
        if 'key' not in job:
            reply = nx('run', self.lane, build['remote'], '1v1', '--pair', f'{side},{enemy}',
                       '--map', mp, '--seat', seat, '--seed', seed, '--max-frame', limit,
                       '--variant', self.config['variant'], *(['--all'] if arm == 'base' else []))
            key, status, *_ = reply.split()
            if not re.fullmatch('[0-9a-f]{20}', key):
                raise ValueError(f'unexpected nx response: {reply}')
            job.update(key=key, submitted=status)
            self.save()
            print(arm, reply, flush=True)
        key = job['key']
        status, raw = nx('game', key).split(maxsplit=1)
        meta = json.loads(raw)
        if status == 'failed':
            raise RuntimeError(f"{key} {build['remote']} failed: {meta['why']}")
        g = nxq.one_v_one(mp, [(side, enemy)], [seed], max_frame=limit)[seat]
        expected = {k: g[k] for k in ('map', 'seed', 'slots', 'noobs', 'max_frame')}
        expected.update(stop=None, every=250, env=[], variant=self.config['variant'],
                        exe=self.state.setdefault('exe', meta['exe']))
        mod = build['mods']['All' if arm == 'base' else side]
        if (any(meta[k] != v for k, v in expected.items()) or Path(meta['mod']).stem != mod
                or nxq.key(meta) != key):
            raise ValueError(f'{key} inconsistent slot, build or executable: {meta}')
        if status in ('running', 'pending'):
            return
        if status != 'done' or meta['why'] not in ('maxframe', 'end'):
            raise ValueError(f'{key} unexpected status: {status} {raw}')
        nx('fetch', key)
        with (ROOT/'tele'/f'{key}.jsonl').open(errors='replace') as lines:
            job['result'] = summarize(lines, case, limit)
        job.update(wall=meta['wall'], why=meta['why'])
        print(key, job['result'], flush=True)
