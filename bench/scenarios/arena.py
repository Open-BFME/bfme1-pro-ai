"""Run paired, isolated combat trials via nx; no changes to player builds."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import statistics
import subprocess
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
PERIOD = 250


class Unit(NamedTuple):
    name: str
    price: int
    men: int
    hp: int
    upgraded: int = 0


# Patch 2.22 list prices per battalion, before discounts. Fire arrows and heavy armour are per-battalion costs.
UNITS = {
    'rider': Unit('RohanRohirrimHorde', 600, 5, 1000),
    'knight': Unit('GondorKnightHorde', 800, 5, 1075),
    'pike': Unit('IsengardPikemanHorde', 300, 10, 800),
    'uruk': Unit('IsengardFighterHorde', 200, 10, 800),
    'bow': Unit('IsengardUrukCrossbowHorde', 400, 10, 800),
    'troll': Unit('MordorMountainTroll', 1200, 1, 2000),
    'drum': Unit('MordorDrummerTroll', 1300, 1, 1800),
    'elf': Unit('RohanElvenWarriorHorde', 600, 5, 800),
    'fire': Unit('RohanElvenWarriorHorde', 600 + 400 + 300, 5, 800, 1),
    'catapult': Unit('MordorCatapult', 900, 1, 300),
    'easterling': Unit('MordorEasterlingHorde', 350, 5, 760),
    'haradrim': Unit('MordorHaradrimHorde', 240, 5, 300),
}
# Front row first. Player_1 changes policy, Player_2 stays fixed.
PRESETS = {
    'cavalry': ('rider:3', 'uruk,pike,uruk/bow:2', 'cavalry', 'pikes,shields'),
    'trolls': ('troll:4/drum:2', 'fire:4', 'drummers,trolls', '0'),
    'siege': ('easterling,haradrim/catapult:2', 'knight:3', 'pikes,shields', 'cavalry'),
}


def deploy(force, side, seed):
    rows = force.split('/')
    if len(rows) > 2:
        raise ValueError('at most two rows')
    units = []
    # Independent of policy, engine RNG and Python hash randomisation.
    shift = hashlib.sha256(str(seed).encode()).digest()[side] % 101 - 50
    for r, row in enumerate(rows):
        line = []
        for token in row.split(','):
            match = re.fullmatch(r'([a-z]+)(?::([1-4]))?', token)
            if not match or match[1] not in UNITS:
                raise ValueError(f'bad force {token!r}; choose from {", ".join(UNITS)}')
            line += [UNITS[match[1]]] * int(match[2] or '1')
        if len(line) > 4:
            raise ValueError('at most four battalions per row')
        for i, unit in enumerate(line):
            x = 2000 + (1 - 2 * side) * (220 + r * 110)
            y = 1700 + shift + 50 * (2 * i - len(line) + 1)
            units.append((unit, x, y))
    return units


def faction(units):
    for name in ('Rohan', 'Gondor', 'Mordor', 'Isengard'):
        if all(u.name.startswith(name) for u, x, y in units):
            return name
    raise ValueError('choose a single faction for each side')


def environment(rosters, rounds, policy, enemy, repeat):
    settings = [f'BFME_ARENA_ROUNDS={rounds}', f'BFME_POLICY_A={policy}', f'BFME_POLICY_B={enemy}']
    for letter, units in zip('AB', rosters):
        settings.append(f'BFME_ARENA_{letter}=' + ''.join(f'{u.name},{x},{y},{u.upgraded};' for u, x, y in units))
    if repeat:
        settings.append('BFME_ARENA_REPEAT=1')  # nx keys include the environment. No game code reads this variable.
    return sorted(settings)


def policy(names):
    known = re.findall(r'\{"(\w+)",', (ROOT / 'native/behaviours/list.h').read_text())
    chosen = names.split(',')
    if names != '0' and (set(chosen) - set(known) or len(set(chosen)) != len(chosen)):
        raise ValueError(f'unknown or duplicate policy: {names}')
    return names


def nx(*args):
    return subprocess.check_output([ROOT / 'bench/nx', *args], text=True, timeout=210).strip()


def run(a):
    force_a, force_b, test, opponent = PRESETS[a.scenario]
    forces = [force_a if a.force_a is None else a.force_a, force_b if a.force_b is None else a.force_b]
    selected = policy(test if a.test is None else a.test)
    enemy = policy(opponent if a.opponent is None else a.opponent)
    if not 1 <= a.rounds <= 12:
        raise ValueError('choose 1–12 rounds per process')
    if len(a.seeds) != len(set(a.seeds)) or len(a.seeds) > 3:
        raise ValueError('choose 1–3 distinct seeds per batch')
    if not all(0 < seed < 2147484 for seed in a.seeds):
        raise ValueError('invalid nx seed')
    control = selected if a.repeat else policy(a.control)
    if control == selected and not a.repeat:
        raise ValueError('same policy: pass --repeat to force an independent run')
    for seed in a.seeds:
        units = [deploy(force, i, seed) for i, force in enumerate(forces)]
        pair = ','.join(map(faction, units))
        for arm, names in enumerate((control, selected)):
            settings = environment(units, a.rounds, names, enemy, arm and a.repeat)
            args = ['run', a.lane, a.build, '1v1', '--variant', a.variant, '--all', '--pair', pair,
                    '--seed', str(seed), '--max-frame', str(a.rounds * PERIOD),
                    *[s for kv in settings for s in ('--env', kv)]]
            if a.dry_run:
                print(shlex.join(['bench/nx', *args]))
                continue
            key, state, *_ = nx(*args).split()
            print(json.dumps(dict(key=key, state=state, seed=seed, arm=arm, build=a.build, variant=a.variant, forces=forces,
                                  rounds=a.rounds, policy=names, enemy=enemy)), flush=True)
            if state == 'failed':
                raise ValueError(f'{key} failed; inspect nx game {key}')


def fetch(key):
    if not re.fullmatch('[0-9a-f]{20}', key):
        raise ValueError(f'invalid nx key: {key}')
    path = ROOT / 'tele' / f'{key}.jsonl'
    metadata = path.with_suffix('.json')
    if not metadata.exists() or not path.exists():
        status, info = nx('game', key).split(' ', 1)
        if status != 'done':
            raise ValueError(f'{key}: {status} {json.loads(info).get("why", "")}')
        nx('fetch', key)
        metadata.write_text(info)
    return json.loads(metadata.read_text()), [json.loads(line) for line in path.read_text().splitlines()]


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def fight(rosters, policies, events, offset):
    samples = {offset + f: {} for f in range(45, 246, 5)}
    checkpoints, players, actions = [], {}, Counter()
    for e in events:
        if e['ev'] == 'force':
            side = e['side']
            check(side not in players and e['policy'] == policies[side], 'duplicate or wrong policy')
            players[side] = e['player']
        if e['ev'] == 'arena':
            check(e['outsiders'] == 0, f'outsider at f{e["f"]}')
            check(e['alive'] == len(samples[e['f']]), f'incomplete snapshot at f{e["f"]}')
            checkpoints.append(e['f'])
            orders = e['orders']
            if e['f'] == offset + 45:
                check(orders == [0, 0], 'order budget not reset')
        if e['ev'] == 'fighter':
            slot = e['side'], e['slot']
            at = samples[e['f']]
            check(slot not in at and e['player'] == players[slot[0]], 'duplicate or wrong owner')
            at[slot] = e
        if e['ev'] == 'brain':
            check(e['player'] in players.values(), 'unexpected player took action')
            names = policies[0 if e['player'] == players[0] else 1]
            check(e['by'] == 'brain' or e['by'] in names.split(','), f'unexpected behaviour {e["by"]}')
            actions[e['by']] += 1
    check(checkpoints == list(samples), 'missing or duplicate combat seconds')
    check(len(set(players.values())) == 2, 'missing player')
    start, end = samples[offset + 45], samples[offset + 245]
    lost, cost, men, destroyed = [0., 0.], [0, 0], [0, 0], [0, 0]
    for side, units in enumerate(rosters):
        check(sum(s == side for s, _ in start) == len(units), f'wrong starting roster for side {side}')
        for i, (u, x, y) in enumerate(units):
            slot = side, i
            first = start[slot]
            check(first['name'] == u.name and first['men'] == u.men and first['hp'] == u.hp
                  and first['upgrades'] == 2 * u.upgraded * u.men, f'bad spawn or missing upgrades at {slot}')
            last = end.get(slot)
            cost[side] += u.price
            if last:
                men[side] += last['men']
                # Promotion, banners and healing can take a horde above its starting HP.
                lost[side] += u.price * max(0., 1 - last['hp'] / u.hp)
            else:
                lost[side] += u.price
                destroyed[side] += u.price
    first_hit = None
    for f, at in samples.items():
        check(all(slot in start and u['id'] == start[slot]['id'] for slot, u in at.items()), 'roster changed')
        if first_hit is None and (len(at) < len(start) or any(u['hp'] < start[k]['hp'] for k, u in at.items())):
            first_hit = (f - offset - 45) // 5
    outcome = 'draw' if not any(men) else 'win' if not men[1] else 'loss' if not men[0] else 'open'
    return start, dict(men=men, cost=cost, destroyed_cost=destroyed, outcome=outcome,
                       orders=orders, events=actions, first_hit_s=first_hit,
                       lost=lost[0], inflicted=lost[1], net=lost[1] - lost[0])


def measure(row, job, trace, repeat):
    if row['build'] == 'r7plain46a9':
        check(Path(job['mod']).stem == '861520fb5656c358b34fa006ecee658620ed1e200d3c41ae88c07f9cbe861b6b',
              'wrong no-bonus baseline')
    rounds = row['rounds']
    rosters = [deploy(force, i, row['seed']) for i, force in enumerate(row['forces'])]
    policies = row['policy'], row['enemy']
    check(job['key'] == row['key'] and job['seed'] == 1000 * row['seed'] and job['variant'] == row['variant']
          and job['env'] == environment(rosters, rounds, *policies, repeat), 'queue job does not match manifest')
    check(job['why'] == 'maxframe' and job['max_frame'] == rounds * PERIOD <= job['frame'], 'incomplete game')
    check([e['seed'] for e in trace if e['ev'] == 'launch'] == [job['seed']], 'wrong launch seed')
    seats = [e['p'] for e in trace if e['ev'] == 's' and e['f'] == PERIOD]
    check(len(seats) == 1, 'missing player census')
    players = {p['n']: (p['i'], p['side']) for p in seats[0]}
    for e in trace:
        if e['ev'] == 'force':
            side = e['side']
            check(players[f'Player_{side + 1}'] == (e['player'], faction(rosters[side])), 'wrong side or faction')
    samples = [e for e in trace if e['ev'] in ('force', 'fighter', 'arena', 'brain')]
    hashes = [e for e in trace if e['ev'] == 'h' and 0 < e['f'] <= rounds * PERIOD]
    check([e['f'] for e in hashes] == list(range(PERIOD, rounds * PERIOD + 1, PERIOD)), 'missing state hash')
    digest = hashlib.sha256(json.dumps(samples + hashes).encode()).hexdigest()
    starts, fights, seen = [], [], set()
    for offset in range(0, rounds * PERIOD, PERIOD):
        start, result = fight(rosters, policies, [e for e in samples if offset < e['f'] <= offset + PERIOD], offset)
        ids = {e['id'] for e in start.values()}
        check(len(ids) == len(start) and seen.isdisjoint(ids), 'reused entrant IDs')
        seen.update(ids)
        starts.append(start)
        fights.append(result)
    return starts, dict(key=row['key'], fingerprint=digest, wall=job['wall'], fights=fights)


def score(files):
    rows = [json.loads(line) for p in files for line in p.read_text().splitlines()]
    check(rows and len(rows) % 2 == 0, 'expected complete pairs')
    pairs, seen = [], set()
    for a, b in zip(rows[::2], rows[1::2]):
        check((a['arm'], b['arm']) == (0, 1) and a['seed'] == b['seed'] and a['seed'] not in seen
              and a['key'] != b['key'], 'unmatched or duplicate pair')
        seen.add(a['seed'])
        for field in ('build', 'variant', 'forces', 'enemy', 'policy', 'rounds'):
            check(a[field] == rows[0][field] and b[field] == rows[1][field]
                  and (field == 'policy' or a[field] == b[field]), f'inconsistent {field}')
        repeat = a['policy'] == b['policy']
        starts, results = [], []
        for row in (a, b):
            job, trace = fetch(row['key'])
            settings = [job[k] for k in ('mod', 'exe', 'map', 'slots')]
            if not pairs and not results:
                expected = settings
            check(settings == expected, 'different binaries, mods or seats')
            try:
                start, result = measure(row, job, trace, repeat and row['arm'])
            except (KeyError, ValueError) as error:
                raise ValueError(f'{row["key"]}: {error}') from error
            starts.append(start)
            results.append(result)
        check(starts[0][0] == starts[1][0], f'{a["seed"]}: fresh start states differ')
        x, y = results
        check(not repeat or x['fingerprint'] == y['fingerprint'], f'{a["seed"]}: repeat diverged')
        deltas = [v['net'] - u['net'] for u, v in zip(x['fights'], y['fights'])]
        drift = max(math.dist(u[k]['at'], v[k]['at']) for u, v in zip(*starts) for k in u)
        pairs.append(dict(seed=a['seed'], control=x, test=y, max_start_drift=drift, delta=statistics.mean(deltas)))
    # Screening rounds in a process share history. The replicate for uncertainty is always a fresh seed.
    deltas = [p['delta'] for p in pairs]
    print(*(json.dumps(p) for p in pairs), sep='\n')
    summary = dict(seeds=len(pairs), rounds_per_seed=a['rounds'], delta=statistics.mean(deltas),
                   se=statistics.stdev(deltas) / len(pairs)**.5 if len(pairs) > 1 else None,
                   seconds_per_pair=statistics.mean(p['control']['wall'] + p['test']['wall'] for p in pairs) / a['rounds'])
    for arm, row in zip(('control', 'test'), (a, b)):
        battles = [f for p in pairs for f in p[arm]['fights']]
        summary[arm] = dict(policy=row['policy'], outcomes=Counter(f['outcome'] for f in battles),
                            destroyed_cost=[statistics.mean(f['destroyed_cost'][s] for f in battles) for s in (0, 1)],
                            no_damage=sum(f['first_hit_s'] is None for f in battles),
                            lost=statistics.mean(f['lost'] for f in battles),
                            inflicted=statistics.mean(f['inflicted'] for f in battles))
    print(json.dumps(summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser('run')
    for arg in ('lane', 'variant', 'build'):
        p.add_argument(arg)
    p.add_argument('scenario', choices=PRESETS)
    p.add_argument('--seeds', type=int, nargs='+', required=True)
    execution = p.add_mutually_exclusive_group()
    execution.add_argument('--dry-run', action='store_true', help='print nx commands only (default)')
    execution.add_argument('--submit', dest='dry_run', action='store_false', help='submit games to nx')
    p.set_defaults(dry_run=True)
    p.add_argument('--rounds', type=int, default=1, help='1: fresh process; 2–12: correlated screening only')
    p.add_argument('--force-a')
    p.add_argument('--force-b')
    group = p.add_mutually_exclusive_group()
    group.add_argument('--control', default='0')
    group.add_argument('--repeat', action='store_true', help='same test policy twice with distinct nx keys')
    p.add_argument('--test')
    p.add_argument('--opponent')
    p.set_defaults(func=run)
    q = commands.add_parser('score')
    q.add_argument('files', type=Path, nargs='+')
    q.set_defaults(func=lambda a: score(a.files))
    args = parser.parse_args()
    try:
        args.func(args)
    except ValueError as error:
        parser.error(str(error))
