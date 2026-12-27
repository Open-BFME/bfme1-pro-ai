"""How a build DECIDES, beside top players. The scorecard says whether it wins; this says where its decisions differ and never adds to the score.

  decide.py SCORE_DIR/quick.json [OTHER ...]            the 1v1 games of one build, or of several side by side. Instead of a result of score.py
                                                        any folder with traces will do
  decide.py SCORE_DIR/quick.json --json OUT.json        for machines

The same code measured the players (pros.json): their recorded games were played back in the engine and written down exactly like a trace of `watch`,
every 20 seconds and with the same fog. So both sides are true positions, not orders. pros.json holds only quartiles. README-decide.md explains each line."""
import argparse, collections, json, math, pathlib, re, statistics, sys

HERE = pathlib.Path(__file__).resolve().parent
HERO, MONSTER, SIEGE, WORKER, BUILDING, FLAG, BATTALION, SUMMONED, PLOT = 4, 8, 16, 32, 64, 128, 256, 8192, 32768
MINUTE, STEP = 300, 100                                    # frames; one shot every 20 seconds
RIDERS = re.compile('Knight|Rohirrim|Warg')
ECONOMY = re.compile(r'Farm|Furnace|Slaughter[Hh]ouse|LumberMill|GondorForge|MarketPlace')
SPENT = 120                                                # list price up to which a battalion is there to be used up: Orcs, Peasants
NEAR, AROUND, BASE, FAR_SIDE = 350, 600, 700, 0.6
NEVER = 99.0

# key: (what it says, '%' or '' for a plain number)
DECISIONS = {
    'there_first': ('first man in his 40% of the way, minute', ''),
    'there_share': ('time with somebody in his 40%', '%'),
    'houses_felled': ('houses felled in 5 minutes', ''),
    'army_his': ('army that stands in his 40%, from 5:00', '%'),
    'army_home': ('army within 700 of its own keep, from 5:00', '%'),
    'big_first': ('first visit with 3+ battalions and 40% of the army, minute', ''),
    'big_five': ('such visits in 5 minutes', ''),
    'big_long': ('  how long they last, minutes', ''),
    'uphill': ('fighting battalions with less than half his value around them', '%'),
    'odds': ('usual odds where it fights, ours to his', ''),
    'riders_die': ('fights of riders that end with their death', '%'),
    'dear_die': ('fights of all but the cheapest that end with death', '%'),
    'hero_dies': ('fights of heroes (1000 gold and more) that end with death', '%'),
    'units_10': ('battalions and heroes alive at 10:00', ''),
    'units_15': ('battalions and heroes alive at 15:00', ''),
    'alive_10': ('value trained by 10:00 that still lives', '%'),
    'alive_15': ('value trained by 15:00 that still lives', '%'),
    'farms_10': ('farms standing at 10:00', ''),
    'farms_15': ('farms standing at 15:00', ''),
    'retaken': ('lost outer farms standing again within 2 minutes', '%'),
    'heroes_10': ('army value in heroes at 10:00', '%'),
    'heroes_15': ('army value in heroes at 15:00', '%'),
    'biggest': ('largest group, share of the army, from 5:00', '%'),
    'healed': ('battalions healed at a Well in 5 minutes', ''),
    'base_first': ('first blow at a house within 700 of his keep, minute', ''),
    'rich': ('time with more than 3000 gold, from 5:00', '%'),
}


def army(u):
    """what fights: battalions, heroes, monsters, engines; no workers, no single man who has not joined his battalion yet"""
    return not u['kind'] & (BUILDING | WORKER | FLAG | PLOT) and bool(u['kind'] & (HERO | MONSTER | SIEGE | BATTALION)) and u['name'] != 'EyeOfSauron'


def measure(shots, gold, me, foes, homes, price, houses_felled, minutes):
    """shots: {frame: [unit, ...]} as the player `me` sees the world, with id, player, kind, name, at, men, full, health (0..1), target, fighting.
    gold: [(frame, money)]. homes: his own keep and the enemy's; start places are no secret. price: {name: list price}. Returns {decision: number or None}."""
    out = dict.fromkeys(DECISIONS)
    frames = sorted(shots)
    home, his = homes
    length = math.dist(home, his) ** 2
    way = lambda p: ((p[0] - home[0]) * (his[0] - home[0]) + (p[1] - home[1]) * (his[1] - home[1])) / length
    value = lambda u: price.get(u['name'], 0) * u['men'] / max(u['full'], 1) * u['health']
    mine = {f: [u for u in shots[f] if u['player'] == me and army(u)] for f in frames}
    theirs = {f: [u for u in shots[f] if u['player'] in foes and army(u)] for f in frames}
    late = [f for f in frames if f >= 5 * MINUTE and mine[f]]

    # --- where the army is
    there = {f: [u for u in mine[f] if way(u['at']) > FAR_SIDE] for f in frames}
    out['there_first'] = next((f / MINUTE for f in frames if there[f]), NEVER)
    counted = [f for f in frames if f >= MINUTE]
    out['there_share'] = sum(bool(there[f]) for f in counted) / len(counted) if counted else None
    def share(pick):
        parts = [sum(value(u) for u in mine[f] if pick(u)) / total for f in late if (total := sum(map(value, mine[f])))]
        return statistics.mean(parts) if parts else None
    out['army_his'], out['army_home'] = share(lambda u: way(u['at']) > FAR_SIDE), share(lambda u: math.dist(u['at'], home) < BASE)
    out['biggest'] = statistics.mean(largest(mine[f], value) for f in late) if late else None
    visits = []
    for f in frames:
        total = sum(map(value, mine[f]))
        if len(there[f]) >= 3 and sum(map(value, there[f])) >= 0.4 * total > 0:
            if visits and f - visits[-1][1] <= 2 * STEP:
                visits[-1][1] = f
            else:
                visits.append([f, f])
    out['big_first'] = visits[0][0] / MINUTE if visits else NEVER
    out['big_five'] = len(visits) / minutes * 5
    out['big_long'] = statistics.median((b - a + STEP) / MINUTE for a, b in visits) if visits else None

    # --- fights: a battalion's fight is a run of shots in which it strikes at his army or his army is on it
    life = collections.defaultdict(list)
    for f in frames:
        for u in mine[f]:
            life[u['id']].append((f, u))
    joined = merged(mine, frames)
    ratios, ends = [], []                                  # ratios: (ours, his) around every fighting battalion
    armies = {f: {u['id'] for u in theirs[f]} for f in frames}
    for ident, seen in life.items():
        run = None
        for i, (f, u) in enumerate(seen):
            close = [v for v in theirs[f] if math.dist(v['at'], u['at']) < NEAR]
            fights = close and (u['fighting'] and u['target'] in armies[f] or any(v['target'] == ident for v in close))
            if fights:
                ours, foe = sum(value(v) for v in mine[f] if math.dist(v['at'], u['at']) < NEAR), sum(map(value, close))
                if foe:
                    ratios.append((ours, foe))
                run = u
            gone = i == len(seen) - 1 and f < frames[-1] and ident not in joined
            if run and (gone or not fights):
                if not u['kind'] & SUMMONED:
                    ends.append((run, gone))
                run = None
    if ratios:
        out['uphill'] = sum(a < 0.5 * b for a, b in ratios) / len(ratios)
        out['odds'] = statistics.median(a / b for a, b in ratios)
    dies = lambda pick: (lambda e: sum(e) / len(e) if len(e) >= 3 else None)([gone for u, gone in ends if pick(u)])
    out['riders_die'] = dies(lambda u: RIDERS.search(u['name']))
    out['dear_die'] = dies(lambda u: price.get(u['name'], 0) > SPENT)

    out['hero_dies'] = dies(lambda u: u['kind'] & HERO and price.get(u['name'], 0) >= 1000)

    # --- what it owns
    for m in (10, 15):
        f = next((f for f in frames if f >= m * MINUTE), None)
        if f is None or f - m * MINUTE > STEP:
            continue
        living = [u for u in mine[f] if not u['kind'] & SUMMONED]
        trained = sum(price.get(seen[0][1]['name'], 0) for ident, seen in life.items()
                      if seen[0][0] <= f and not seen[0][1]['kind'] & SUMMONED and 'Combo' not in seen[0][1]['name'])
        total = sum(map(value, living))
        out[f'units_{m}'] = len(living)
        out[f'alive_{m}'] = min(total / trained, 1.0) if trained else None      # a combined battalion has its own list price, near the sum of its parts
        out[f'heroes_{m}'] = sum(value(u) for u in living if u['kind'] & HERO) / total if total else None
        out[f'farms_{m}'] = sum(u['player'] == me and bool(u['kind'] & BUILDING) and bool(ECONOMY.search(u['name'])) for u in shots[f])
    farms = collections.defaultdict(list)
    for f in frames:
        for u in shots[f]:
            if u['player'] == me and u['kind'] & BUILDING and ECONOMY.search(u['name']) and math.dist(u['at'], home) >= BASE:
                farms[u['id']].append((f, u['at']))
    lost = [(v[-1][0], v[-1][1]) for v in farms.values() if v[-1][0] < frames[-1] - 2 * MINUTE]
    again = [any(f < w[0][0] <= f + 2 * MINUTE + STEP and math.dist(w[0][1], p) < 120 for w in farms.values()) for f, p in lost]
    out['retaken'] = sum(again) / len(again) if len(again) >= 2 else None
    out['houses_felled'] = houses_felled / minutes * 5

    # --- the Well: comes with less than 85% of its strength, is better by 10 points when it leaves
    healed = 0
    strength = lambda u: u['men'] / max(u['full'], 1) * u['health']
    for seen in life.values():
        came = None
        for f, u in seen:
            at_well = any(v['player'] == me and v['kind'] & BUILDING and 'Well' in v['name'] and math.dist(v['at'], u['at']) < 220 for v in shots[f])
            if at_well and came is None and strength(u) < 0.85:
                came = best = strength(u)
            elif at_well and came is not None:
                best = max(best, strength(u))
            elif came is not None:
                healed += best > came + 0.1 or strength(u) > came + 0.1
                came = None
    out['healed'] = healed / minutes * 5

    ids = {u['id']: u for f in frames for u in shots[f] if u['player'] in foes and u['kind'] & BUILDING}
    out['base_first'] = next((f / MINUTE for f in frames for u in mine[f] if u['fighting'] and u['target'] in ids and math.dist(ids[u['target']]['at'], his) < BASE), NEVER)
    gold = [g for f, g in gold if f >= 5 * MINUTE]
    out['rich'] = sum(g > 3000 for g in gold) / len(gold) if gold else None
    return out


def largest(units, value):
    """share of the value in the largest crowd whose members stand within NEAR of one another, in a chain"""
    left, best, total = list(units), 0, sum(map(value, units))
    while left:
        crowd = [left.pop()]
        for u in crowd:
            close = [v for v in left if math.dist(u['at'], v['at']) < NEAR]
            crowd += close
            left = [v for v in left if v not in close]
        best = max(best, sum(map(value, crowd)))
    return best / total if total else 0


def merged(mine, frames):
    """battalions that became half of a combined one: gone where a new Combo stands"""
    out, before = set(), []
    known = set()
    for f in frames:
        ids = {u['id'] for u in mine[f]}
        new = [u for u in mine[f] if u['id'] not in known and 'Combo' in u['name']]
        out |= {u['id'] for u in before if u['id'] not in ids and any(math.dist(u['at'], c['at']) < 600 for c in new)}
        known |= ids
        before = mine[f]
    return out


def of_trace(path, price):
    """(our faction, won / lost / alive, measures) of one 1v1 game: our side is player 4, his 5. None for team games and games that never ran"""
    import trace
    shots, gold, first, last = collections.defaultdict(list), [], None, None
    for z in trace.lines(path):
        if z['ev'] == 'unit' and z['seen_by'] == 4 and z['player'] >= 4:
            shots[z['f']].append(z)
        elif z['ev'] in ('s', 'end'):
            if sum(q['n'].startswith('Player_') for q in z['p']) != 2:
                return None
            end, first = z, first or z
            if not z['p'][4]['dead'] & 255:
                gold.append((z['f'], z['p'][4]['money']))
                last = z
    if last is None or last['f'] < 3 * MINUTE or not shots:
        return None
    us, him = first['p'][4:6]
    outcome = 'L' if end['p'][4]['dead'] & 255 else 'W' if end['p'][5]['dead'] & 255 else 'C'
    return us['side'].capitalize(), outcome, measure(shots, gold, 4, [5], (us['base'], him['base']), price, last['p'][4]['bkilled'], last['f'] / MINUTE)


def quartiles(values):
    values = sorted(v for v in values if v is not None)
    if len(values) < 3:
        return None
    def at(p):
        low, part = divmod(p * (len(values) - 1), 1)
        a, b = values[int(low)], values[min(int(low) + 1, len(values) - 1)]
        return (b if part > 0.5 else a) if b >= NEVER else a + (b - a) * part      # nothing lies between a minute and never
    return [round(at(p), 3) for p in (0.25, 0.5, 0.75)] + [len(values)]


def read(path, price):
    """{faction: [measures, ...]} and the wins, from a score.py result or from any folder with traces"""
    path = pathlib.Path(path)
    if path.is_dir():
        name, files = path.resolve().name, sorted(path.glob('*.jsonl.gz'))
    else:
        result = json.loads(path.read_text())
        name, files = result['arm']['name'], [path.parent / 'games' / f"{g['key']}.jsonl.gz" for g in result['games'] if len(g['us']) == 1 and g['outcome'] != 'X']
    got, wins = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for f in files:
        game = of_trace(f, price)
        if game:
            faction, outcome, m = game
            got[faction].append(m)
            wins[faction][outcome] += 1
    if not got:
        raise SystemExit(f'{path}: no 1v1 game with a trace')
    return name, got, wins


def show(value, unit):
    return '-' if value is None else 'never' if value >= NEVER else f'{100 * value:.0f}%' if unit == '%' else f'{value:.1f}'


def report(builds, pros, out=print):
    """builds: [(name, {faction: [measures]}, {faction: Counter})]"""
    result = {}
    for faction in pros:
        rows = [(name, got.get(faction, []), wins.get(faction, {})) for name, got, wins in builds]
        if not any(got for _, got, _ in rows):
            continue
        out(f'\n{faction.upper():10}' + '   '.join(f"{name}: {len(got)} games, won {wins.get('W', 0)}" for name, got, wins in rows))
        out(f"{'':62}" + ''.join(f'{name[:12]:>13}' for name, _, _ in rows) + '   top players [middle half]     winners / losers')
        inside, paying = collections.Counter(), collections.Counter()
        for key, (text, unit) in DECISIONS.items():
            human = pros[faction].get(key)
            if not human:
                continue
            low, middle, high, n = human['all']
            line, clear = '', human.get('side')
            for name, got, _ in rows:
                mine = quartiles([m[key] for m in got])
                ours = mine[1] if mine else None
                # the side on which losers stand is a fault, the side of the winners is not
                wrong = ours is not None and (ours < low and clear != 'less' or ours > high and clear != 'more')
                inside[name] += ours is not None and not wrong
                paying[name] += ours is not None and not wrong and human['pays']
                result.setdefault(name, {}).setdefault(faction, {})[key] = dict(ours=ours, players=human['all'], outside=wrong)
                line += f"{show(ours, unit) + ('*' if wrong else ' '):>13}"
            won, lost = human.get('won'), human.get('lost')
            out(f'{text:62}{line}   {show(middle, unit):>6} [{show(low, unit)} to {show(high, unit)}]'.ljust(62 + 13 * len(rows) + 34)
                + (f"{show(won[1], unit):>6} / {show(lost[1], unit)}" if won and lost else '') + ('  <' if clear else '') + ('  $' if human['pays'] else ''))
        for name, got, _ in rows:
            if not got:
                continue
            asked = sum(v['ours'] is not None for v in result[name][faction].values())
            most = sum(v['ours'] is not None and pros[faction][key]['pays'] for key, v in result[name][faction].items())
            out(f'  {name}: {paying[name]} of the {most} decisions that pay are like top players or on their winning side; {inside[name]} of all {asked}. This is not a score: see the wins above.')
    out('\nPlayers meet players, a build meets the opponents of the scorecard: read large gaps, not small ones.')
    out('* outside the middle half of the players, and not on the side of those who won.   < winners and losers differ clearly here')
    out('$ pays: already in the first 8 minutes it separates won from lost games, those of the players and 446 of our own builds')
    return result


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('score', nargs='+')
    a.add_argument('--json')
    a = a.parse_args()
    sys.path.insert(0, str(HERE))
    import trace
    price = {k: v[0] for k, v in trace.prices().items()}
    pros = json.loads((HERE / 'pros.json').read_text())
    result = report([read(p, price) for p in a.score], pros)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
