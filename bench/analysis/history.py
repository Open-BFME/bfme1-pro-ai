"""Read completed nx jobs and their telemetry. Never infer a label from a lead."""
import csv
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from bench import match

FACTIONS = {3: 'Rohan', 4: 'Gondor', 5: 'Isengard', 6: 'Mordor'}


class Player(NamedTuple):
    faction: str
    units: int
    buildings: int
    killed: int
    lost: int
    razed: int
    destroyed: int
    earned: int
    heroes: int
    pressure: int
    dead: bool


@dataclass
class Game:
    job: dict
    teams: tuple
    live: dict
    winner: int | None  # +1 team 0, -1 team 1, None right-censored
    call: tuple | None
    split: str

    @property
    def key(self):
        return self.job['key']

    @property
    def seed(self):
        return self.job['seed']

    @property
    def scenario(self):
        return self.job['map'], self.seed, self.teams

    def eligible(self, frame, gap=500):
        return (not self.job['stop'] and self.job['frame'] >= frame + gap and frame in self.live
                and not any(p.dead for side in self.live[frame] for p in side))


def environment(job):
    # nx run accepts overrides (including a different set of players).
    return dict(e.split('=', 1) for e in job.get('env', ()))


def exclusion(job, variants, excluded_sources=()):
    env = environment(job)
    tests = {'BFME_DUEL', 'BFME_PINGS', 'BFME_UI', 'BFME_CLICKS', 'BFME_KEY', 'BFME_LOCAL', 'BFME_SHOTS'}
    drills = {'capfight', 'arena', 'drill', 'duel', 'spelltest', 'gift'}
    if (tests.intersection(env) or drills.intersection(env.get('BFME_BRAIN', '').split(','))
            or any(name.startswith('BFME_ARENA_') for name in env)):
        return 'synthetic'
    if job.get('lane') in excluded_sources:
        return 'excluded source'
    if not variants.fullmatch(job['variant']):
        return 'unreviewed variant'
    if 'BFME_SEED' in env or 'BFME_MAP' in env:
        return 'overridden scenario'
    if env.get('BFME_EVERY', str(job['every'])) != '250':
        return 'different cadence'
    slots = env.get('BFME_SLOTS', job['slots'])
    rows = [tuple(map(int, slot.split(','))) for slot in slots.split(';')]
    counts = Counter(t for state, f, pos, t in rows if state == 4 and f in FACTIONS)
    if (len(rows) not in (2, 4, 8) or len({row[2] for row in rows}) != len(rows)
            or counts != {0: len(rows)//2, 1: len(rows)//2}):
        return 'not balanced Hard AI'
    return None


def sides(job):
    rows = [tuple(map(int, s.split(','))) for s in environment(job).get('BFME_SLOTS', job['slots']).split(';')]
    return tuple(tuple(sorted((f'Player_{pos+1}', FACTIONS[f]) for _, f, pos, t in rows if t == i)) for i in (0, 1))


def samples(path, job):
    if not path.is_file():
        raise ValueError('missing trace')
    try:
        with path.open('rb') as f:
            events = [json.loads(l) for l in f if l.startswith((b'{"ev":"s"', b'{"ev":"end"'))]
    except json.JSONDecodeError as e:
        raise ValueError('invalid sample JSON') from e
    if not events or events[-1]['f'] != job['frame']:
        raise ValueError('missing or mismatched final frame')
    ended = job['why'] == 'end'
    if job['why'] not in ('maxframe', 'called', 'end') or ended != (events[-1]['ev'] == 'end'):
        raise ValueError('end reason mismatch')
    every = int(environment(job).get('BFME_EVERY', job['every']))
    regular = events[:-1] if ended else events
    if any(s['ev'] != 's' or s['vcend'] or s['f'] != i*every for i, s in enumerate(regular, 1)):
        raise ValueError('irregular sample sequence')
    if ended and (events[-1]['vcend'] != job['frame']-1 or not 0 < job['frame'] - len(regular)*every <= every):
        raise ValueError('invalid victory frame')
    return events


def snapshot(event, teams):
    players = [p for p in event['p'] if p['n'].startswith('Player_')]
    roster = {p['n']: p for p in players}
    expected = {name: faction for side in teams for name, faction in side}
    if len(players) != len(roster) or expected != {n: p['side'] for n, p in roster.items()}:
        raise ValueError('slots do not match telemetry')

    def player(p, enemies):
        # automatch reads four bytes at the defeated byte. The adjacent flag adds 256 even while alive.
        if p['dead'] not in (256, 257):
            raise ValueError('unknown defeated flag')
        near = max(p['near'][roster[n]['i']] for n, _ in enemies)
        return Player(p['side'], p['units'], p['bbuilt'] - p['blost'], p['killed'], p['lost'], p['bkilled'],
                      p['blost'], p['earned'], p['heroes'], near, p['dead'] == 257)
    return tuple(tuple(player(roster[n], teams[1-i]) for n, _ in side) for i, side in enumerate(teams))


def game(job, events, split):
    teams = sides(job)
    live = {}
    winner = None
    for event in events:
        state = snapshot(event, teams)
        if event['ev'] == 'end':
            a, b = (all(p.dead for p in side) for side in state)
            if a == b:
                raise ValueError('ambiguous elimination')
            winner = 1 if b else -1
        else:
            live[event['f']] = state
    # Replay only live observations: a call on the terminal sample cannot save any time.
    names = [[n for n, _ in side] for side in teams]
    i = match.called(events[:len(live)], names)
    call = None
    if i is not None:
        x, y = (match.strength(events[i], team) for team in names)
        call = events[i]['f'], 1 if x > y else -1
    return Game(job, teams, live, winner, call, split)


def unique(games, audit):
    # Different exes, logging flags and limits can replay identical games. Prefer uncapped-by-call,
    # then the longest observed version. Never discard development rows based on later results.
    seen = {}
    for g in sorted(games, key=lambda g: (g.split == 'later', bool(g.job['stop']), -g.job['frame'], g.key)):
        digest = hashlib.sha256(repr(g.scenario).encode())
        prefixes = []
        for state in g.live.values():
            digest.update(repr(state).encode())
            prefixes.append(digest.digest())
        if g.winner:
            digest.update(repr((g.job['frame'], g.winner)).encode())
        fingerprint = digest.digest()
        if fingerprint in seen:
            audit[g.key]['result'] = 'repeat of ' + seen[fingerprint]
            continue
        for h in prefixes:
            seen.setdefault(h, g.key)
        seen[fingerprint] = g.key
        yield g


def read(done, tele, variants, holdout, since, builds, excluded_sources=()):
    audit, games = {}, []
    for path in sorted(done.glob('*.json')):
        job = json.loads(path.read_text())
        key = job['key']
        if key != path.stem or not re.fullmatch('[a-f0-9]{20}', key):
            raise ValueError(f'invalid job key: {path}')
        split = 'later' if job['finished'] >= since else 'holdout' if job['seed'] in holdout else 'dev'
        mod = Path(job['mod']).stem if job['mod'] else 'stock'
        row = audit[key] = {k: job[k] for k in ('key', 'variant', 'map', 'seed', 'finished', 'why', 'frame', 'max_frame')}
        row.update(split=split, source=job.get('lane'), mod=mod, build=builds.get(mod, mod),
                   slots=environment(job).get('BFME_SLOTS', job['slots']),
                   stop=bool(job['stop']), env=' '.join(job.get('env', ())), trace='ok', result='kept', winner='')
        try:
            events = samples(tele / (key + '.jsonl'), job)
        except ValueError as e:
            row['trace'] = row['result'] = str(e)
            continue
        reason = exclusion(job, variants, excluded_sources)
        if reason:
            row['result'] = reason
            continue
        try:
            g = game(job, events, split)
        except ValueError as e:
            row['result'] = str(e)
            continue
        if g.winner:
            row['winner'] = g.winner
        games.append(g)
    if not audit:
        raise ValueError(f'no job summaries in {done}')
    return games, audit


def save_audit(path, audit):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=next(iter(audit.values())).keys())
        writer.writeheader()
        writer.writerows(audit.values())


def save_players(path, games):
    with path.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['key', 'frame', 'team', 'seat', *Player._fields])
        for g in games:
            for frame, state in g.live.items():
                for i, side in enumerate(state):
                    for (seat, _), player in zip(g.teams[i], side):
                        writer.writerow([g.key, frame, i, seat, *player])
