"""Reads one game: how it ended, how the tested side played, what went wrong. Everything is counted from the test runner's trace; what the
numbers mean, and where they differ from what a replay can say, is in README.md."""
import collections, functools, gzip, json, math, pathlib, re, statistics

ROOT = pathlib.Path(__file__).resolve().parents[2]
BATTALION, HERO, MONSTER, SIEGE, WORKER, BUILDING, SUMMONED, MINUTE = 256, 4, 8, 16, 32, 64, 8192, 300
MARKS = (5, 10, 15, 20)
CLASSES = [('cavalry', r'Knight|Rohirrim|Warg'), ('pikes', r'Pike|TowerShield|Lancer|Easterling'), ('archers', r'Archer|Ranger|Crossbow|Elven|Yeoman|Bowm'),
           ('monsters', r'Troll|Mumak|Ent$|TreeBerd'), ('siege', r'Trebuchet|Ballista|Catapult|Ram$|SiegeTower|Mine$')]
ECONOMY = r'Farm|Furnace|Slaughter[Hh]ouse|LumberMill|GondorForge|MarketPlace'
BASE_FLAG = re.compile('CastleFlag|CampFlag|OutpostFlag|ExpansionFlag')
PART_OF_BASE = re.compile('Castle|Camp|Foundation|Gate')      # stands from the start or was never bought
SUMMONS = re.compile('Horde_Summoned|Gwaihir|Oathbreaker|Balrog$')
NO_SUMMON_WITHIN, ORDERS_A_MINUTE = 650, 150
ABOUT = 600
IN_TRAINING, HERO_IN_TRAINING = 100, 200                   # frames: paid before the mark, first seen after it


def unit_class(name):
    return next((c for c, pattern in CLASSES if re.search(pattern, name)), 'foot')


@functools.lru_cache(None)
def prices(ini=ROOT / 'game/data/ini'):
    """{object: (list price, is it a building?, what a player pays)} from the game's own files. Mordor's orcs are built for free."""
    define = dict(re.findall(r'^\s*#define\s+(\w+)\s+([^\s;]+)', (ini / 'gamedata.ini').read_text('latin1'), re.M))
    def number(x):
        while x in define:
            x = define[x]
        return float(x)
    found, parent = {}, {}
    for f in (ini / 'object').rglob('*.ini'):
        for block in re.split(r'^(?=(?:Object|ChildObject)\s)', f.read_text('latin1'), flags=re.M):
            head = re.match(r'(Object|ChildObject)\s+(\w+)(?:[ \t]+(\w+))?', block)
            cost = re.search(r'^\s*BuildCost\s*=\s*([\w.]+)', block, re.M)
            if head and head[1] == 'ChildObject':
                parent[head[2]] = head[3]
            if head and cost:
                kinds = ' '.join(re.findall(r'^\s*KindOf\s*=([^;\n]*)', block, re.M)).split()
                found[head[2]] = number(cost[1]), 'STRUCTURE' in kinds or bool(re.search(ECONOMY, head[2])), 0 if 'BUILD_FOR_FREE' in kinds else number(cost[1])
    for child, of in parent.items():
        if child not in found and of in found:
            found[child] = found[of]
    return found


def lines(path):
    """The brain and the runner write to one file, so a line may be torn; torn lines are counted, never guessed at."""
    torn = 0
    with gzip.open(path, 'rt', errors='replace') as f:
        for line in f:
            if line.startswith(('{"ev":"t"', '{"ev":"h"', '{"ev":"site"', '\n')):
                continue
            try:
                yield json.loads(line)
            except ValueError:
                torn += 1
    yield dict(ev='torn', n=torn)


def read(cell, receipt, path, maps):
    out = dict(cell, key=receipt['key'], why=receipt['why'], frame=receipt['frame'], wall=receipt['wall'], outcome='X', faults=[])
    if receipt['frame'] < 0:
        out['faults'].append('never started')
        return out
    events = collections.defaultdict(list)
    for z in lines(path):
        events[z['ev']].append(z)
    samples = events['s'] + events['end']
    ours = [4 + i for i in range(len(cell['us']))]
    theirs = [4 + len(ours) + i for i in range(len(cell['them']))]
    crash = [z['why'] for z in events['fatal']]
    if crash or receipt['why'] not in ('end', 'maxframe'):
        out['faults'].append('crash: ' + '; '.join([receipt['why'], *crash]))
    if not samples:
        return out
    for i, faction, place in zip(ours + theirs, cell['us'] + cell['them'], cell['our_places'] + cell['their_places']):
        p = samples[0]['p'][i]
        if (p['i'], p['n'], p['side'].capitalize()) != (i, f'Player_{place + 1}', faction):
            raise ValueError(f"{receipt['key']}: player {i} is {p['n']} {p['side']}, not {faction}")
    dead = lambda s, side: all(s['p'][i]['dead'] & 255 for i in side)
    last = samples[-1]
    if not out['faults']:
        lost, won = dead(last, ours), dead(last, theirs)
        if receipt['why'] == 'maxframe' and not lost and not won:
            out['outcome'] = 'C'
        elif receipt['why'] == 'end' and lost != won:
            out['outcome'] = 'L' if lost else 'W'
        else:
            raise ValueError(f"{receipt['key']}: ended with both or neither side beaten")
    out['torn'] = events['torn'][0]['n']
    out['players'] = [player(i, faction, cell, events, [s for s in samples if not s['p'][i]['dead'] & 255], theirs, maps, out['faults'])
                      for i, faction in zip(ours, cell['us'])]
    return out


def at(samples, frame):
    return next((s for s in samples if s['f'] == frame), None)


def player(me, faction, cell, events, samples, theirs, maps, faults):
    """The tested AI's play. Units come from `watch`, every 20 seconds; buildings and money from the samples, every 50."""
    price, mine, units, first = prices(), collections.defaultdict(list), {}, None
    houses = {}
    for u in events['unit']:
        if u['seen_by'] != me:
            continue
        if u['kind'] & BUILDING and u['player'] in theirs:
            houses[u['id']] = u
        if u['player'] != me or u['kind'] & (BUILDING | WORKER | 128):
            continue
        first = first or u['f']
        mine[u['id']].append(u)
        units.setdefault(u['id'], u)
    alive = samples[-1]['f'] if samples else 0
    out = dict(faction=faction, alive=alive)
    if not samples or not units:
        faults.append(f'{faction}: no units seen')
        return out
    state = lambda s: s['p'][me]
    # --- what was bought. Merged battalions are made of two that have been counted, summoned ones cost nothing
    bought = [(u['f'], u['name'], u['kind']) for u in units.values() if u['f'] > first and price.get(u['name'], (0,))[0] > 0 and not u['kind'] & SUMMONED and 'Combo' not in u['name'] and '_Summoned' not in u['name']]
    built, before, farms = [], None, {}
    for c in events['census']:
        have = collections.Counter(n.split(':', 1)[1] for n in c['names'] if n.startswith(f'{me}:'))
        have = collections.Counter({n: k for n, k in have.items() if n in price and price[n][1] and price[n][0] > 0 and not PART_OF_BASE.search(n)})
        if before is not None:
            built += [(c['f'], n) for n, k in (have - before).items() for _ in range(k)]
        else:
            built += [(c['f'], n) for n in have.elements() if c['f'] > 26]
        before = have
        farms[c['f']] = sum(k for n, k in have.items() if re.search(ECONOMY, n))
    marks = {}
    for m in MARKS:
        s = at(samples, m * MINUTE)
        if s is None:
            continue
        p = state(s)
        spent = 1000 + p['earned'] - p['money']
        soldiers, paid = collections.Counter(), [(n, k) for f, n, k in bought if f <= m * MINUTE + (HERO_IN_TRAINING if k & HERO else IN_TRAINING)]
        for name, kind in paid:
            if not kind & HERO:
                soldiers[unit_class(name)] += price[name][0]
        army_bill = sum(price[n][2] for n, k in paid if not k & HERO)
        heroes = sum(price[n][0] for n, k in paid if k & HERO)
        economy = sum(price[n][0] for f, n in built if f <= m * MINUTE and re.search(ECONOMY, n))
        other = sum(price[n][0] for f, n in built if f <= m * MINUTE and not re.search(ECONOMY, n))
        total = sum(soldiers.values())
        marks[m] = dict(spent=spent, soldiers=army_bill / spent, heroes=heroes / spent, economy=economy / spent, buildings=other / spent,
                        upgrades=(spent - army_bill - heroes - economy - other) / spent, farms=farms.get(m * MINUTE, 0),
                        battalions=sum(not k & HERO for _, k in paid), heroes_bought=len({n for n, k in paid if k & HERO and price[n][0] > 100}),
                        mix={c: v / total for c, v in soldiers.items()} if total else {})
    out['marks'] = marks
    out.update({k: state(samples[-1])[k] for k in ('killed', 'lost', 'bkilled', 'blost')})
    # --- attacks: battalions in the enemy's 40% of the way between the bases, the same border as in docs/replays.md
    foe = min(theirs, key=lambda i: math.dist(samples[0]['p'][i]['base'], state(samples[0])['base']))
    a, b = state(samples[0])['base'], samples[0]['p'][foe]['base']
    length = math.dist(a, b)
    way = lambda q: ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / length ** 2
    army = lambda u: not u['kind'] & (HERO | SUMMONED) and (u['kind'] & (BATTALION | MONSTER | SIEGE) or u['name'] in price)
    forward, blows, idle, seen = collections.defaultdict(set), [], 0, 0
    for u in (x for v in mine.values() for x in v if army(x)):
        if way(u['at']) > 0.6:
            forward[u['f']].add(u['id'])
        if u['fighting'] and u['target'] in houses:
            blows.append(u['f'])
        if u['f'] > 3 * MINUTE:
            seen += 1
            idle += u['order'] == 0 and not u['fighting']
    waves = []
    for f in sorted(forward):
        if waves and f - waves[-1][1] <= 200:
            waves[-1][1] = f
            waves[-1][2] |= forward[f]
        else:
            waves.append([f, f, set(forward[f])])
    waves = [w for w in waves if len(w[2]) >= 2]           # one battalion alone is claiming a farm or lost its way
    out.update(first_attack=waves[0][0] / MINUTE if waves else None, first_house=min(blows) / MINUTE if blows else None, attacks=len(waves) / (alive / MINUTE / 5),
               pushes=sum(len(w[2]) >= 4 for w in waves) / (alive / MINUTE / 5), idle=idle / seen if seen else None)
    gold = [state(s)['money'] for s in samples if s['f'] >= 5 * MINUTE]
    out.update(gold=statistics.median(gold) if gold else None, gold_most=max((state(s)['money'] for s in samples)))
    # --- orders. The brain's own; what scripts order is not in the trace
    cost = collections.defaultdict(lambda: (0, 0))         # an exe with two brains writes two lines, and only one of them knows this player
    for z in events['brain_cost']:
        if z['f'] <= alive:
            cost[z['f']] = max(cost[z['f']], (z['orders'][me], z['refused'][me]))
    given = [0] + [cost[f][0] for f in sorted(cost)]
    out.update(orders=given[-1] / (max(cost) / MINUTE) if cost else None, orders_most=max((y - x for x, y in zip(given, given[1:])), default=0),
               refused=cost[max(cost)][1] if cost else 0)
    # --- called units near a base or outpost: one call is what comes within 8 seconds, measured from its middle. An empty castle on a map for
    # more players is no base: somebody must live there, or have been seen to have built there by then
    flags = [p for name, places in maps[cell['map']]['at'].items() if BASE_FLAG.match(name) for p in places]
    homes = [samples[0]['p'][i]['base'] for i in range(4, 4 + len(cell['us']) + len(cell['them']))]
    built_at = {}
    for u in events['unit']:
        if u['seen_by'] == me and u['kind'] & BUILDING and u['player'] >= 4:
            built_at.setdefault(u['id'], (u['f'], u['at']))
    lived_in = lambda flag, f: any(math.dist(flag, h) < 900 for h in homes) or any(g <= f and math.dist(flag, q) < 450 for g, q in built_at.values())
    calls = collections.defaultdict(list)
    for z in events['summon']:
        if z['player'] == me and SUMMONS.search(z['what']):
            calls[z['what'], z['f'] // 40].append((z['x'], z['y']))
    near = []
    for (what, slot), places in calls.items():
        middle = [statistics.mean(c) for c in zip(*places)]
        near.append((min((math.dist(middle, p) for p in flags if lived_in(p, slot * 40 + 39)), default=9999), (what, slot)))
    out.update(calls=len(near), calls_in_bases=sum(d < NO_SUMMON_WITHIN for d, _ in near))
    # --- faults
    say = lambda text: faults.append(f'{faction}: {text}')
    for d, (what, slot) in near:
        if d < NO_SUMMON_WITHIN:
            say(f'called {what} {d:.0f} from a base or outpost at {slot * 40 / MINUTE:.1f} min')
    if out['orders_most'] > ORDERS_A_MINUTE:
        say(f"{out['orders_most']} orders in 50 seconds")
    if out['refused'] > 100 and out['refused'] > given[-1] / 4:
        say(f"{out['refused']} orders refused, {given[-1]} given")
    if alive >= 5 * MINUTE and sum(f <= 5 * MINUTE for f, _ in built) < 3:
        say('fewer than three buildings in five minutes')
    for what, start, end in standing(mine, army, alive):
        say(f'{what} battalions did nothing from {start / MINUTE:.1f} to {end / MINUTE:.1f} min')
    start = None
    for s in samples:
        rich = state(s)['money'] >= 5000
        start = s['f'] if rich and start is None else start if rich else None
        if start is not None and s['f'] - start == 5 * MINUTE:
            say(f'5000 gold unspent for five minutes from {start / MINUTE:.1f} min')
            break
    return out


def standing(mine, army, alive, least=5, share=0.8, minutes=4):
    """An army that does nothing: at least `least` battalions, and for `minutes` on end `share` of them neither fight nor get further than
    ABOUT from one spot; some pace up and down. Reported once, with its whole length."""
    span, count, stuck, found = minutes * MINUTE, collections.Counter(), collections.Counter(), []
    for v in mine.values():
        for i, u in enumerate(v):
            if not army(u) or u['f'] % 100 != 1:
                continue
            count[u['f']] += 1
            past = [x for x in v[:i + 1] if x['f'] >= u['f'] - span]
            stuck[u['f']] += past[0]['f'] == u['f'] - span and all(math.dist(x['at'], u['at']) < ABOUT and not x['fighting'] for x in past)
    run = None
    for f in sorted(count):
        if count[f] >= least and stuck[f] >= share * count[f]:
            run = [max(run[0], stuck[f]), run[1], f] if run else [stuck[f], f - span, f]
        elif run:
            found.append(run)
            run = None
    out = []
    for most, start, end in found + ([run] if run else []):
        if out and start <= out[-1][2]:                    # broken for a moment only
            out[-1] = [max(most, out[-1][0]), out[-1][1], end]
        else:
            out.append([most, start, end])
    return out
