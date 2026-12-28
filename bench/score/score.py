"""The scorecard: one command for every candidate. See README.md in this directory.

  score.py play OUT --tree CHECKOUT --spec @pro-ai.txt --variant EXE --exe-sha256 HASH --lane LANE --maps maps.json --pro CHECKOUT:@pro-ai.txt
           [--size quick|standard|full] [--block N] [--run]
      builds and registers the archives, plays what is missing, writes OUT/SIZE.txt to read and OUT/SIZE.json for machines.
      Without --run it only says what it would do. Repeat the same command to go on.
  score.py report OUT --size SIZE --maps maps.json     the two files again, from the games that are there
  score.py compare A.json B.json                       two candidates on the same games, B against A
  score.py noise A.json B.json ...                     blocks of one candidate: how much its score moves by luck alone"""
import argparse, collections, concurrent.futures, fcntl, json, os, pathlib, statistics, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells as plan, games, mods, stats, trace

SHARE = {'ea-0': 0, 'ea-33': 1 / 3, 'ea-67': 2 / 3, 'ea-100': 1}
F = plan.FACTIONS
HUMAN = json.loads((HERE / 'human.json').read_text())


# ---- Playing --------------------------------------------------------------------------------------------------------------------
def registered(name):
    r = subprocess.run(['bench/nx', 'score', 'score-check', name, '1v1-quick'], cwd=games.ROOT, capture_output=True, text=True, timeout=120)
    if r.returncode and 'no build' not in r.stderr:
        raise ValueError(f'nx: {r.stderr[-300:]}')
    return r.returncode == 0


def prepare(a, out):
    """The candidate and its opponents, frozen on the first run: OUT/arm.json."""
    order = dict(tree=str(pathlib.Path(a.tree).resolve()), spec=a.spec, variant=a.variant, exe_sha256=a.exe_sha256, pro=a.pro, pro_brain=a.pro_brain)
    path = out / 'arm.json'
    if path.exists():
        arm = json.loads(path.read_text())
        if arm['order'] != order:
            raise ValueError(f'{path} is about another candidate; use a new directory')
        if bool(arm.get('game_maths')) != a.game_maths:
            raise ValueError(f'{path} was begun with the other maths file; use a new directory')
        return arm
    out.mkdir(parents=True, exist_ok=True)
    arm = dict(order=order, name=out.resolve().name, variant=a.variant, exe_sha256=a.exe_sha256, brain=games.behaviours(a.tree), mods={}, opponents={}, game_maths=a.game_maths)
    if a.pro_brain == 'second':
        arm['rival_brain'] = {'pro': games.behaviours(a.pro.split(':')[0]).removesuffix(',watch')}
    elif a.pro_brain == 'same':
        arm['same_brain'] = ['pro']
    for facts in mods.compose(a.tree, f'{a.lane}-{arm["name"]}', out / 'archives', [*SHARE, *plan.STYLES, 'pro=' + a.pro], a.spec):
        arm['mods'][facts['opponent']] = facts['mods']
        arm['opponents'][facts['opponent']] = facts['opponent_sha256']
        arm['tested_sha256'] = facts['tested_sha256']
        for name, sha in facts['mods'].values():
            if not registered(name):
                if not sha.startswith(games.push(out / 'archives', name)):
                    raise ValueError(f'{name}: the server packed something else')
            (out / 'archives' / f'{name}.nx.tgz').unlink()
        print('registered', facts['opponent'], flush=True)
    (out / 'archives').rmdir()
    path.write_text(json.dumps(arm, indent=1))
    return arm


def chosen(a):
    extra = {}
    if a.other_maps:
        other = json.loads(pathlib.Path(a.other_maps).read_text())
        extra = dict(duel=other['duel'], teams={int(k): v for k, v in other['teams'].items()})
    return plan.cells(a.size, a.block, a.first_seed, a.seeds, **extra)


def file_name(a):
    return a.size + (f'-block{a.block}' if a.block else '') + ('-other-maps' if a.other_maps else '')


# ---- Reading --------------------------------------------------------------------------------------------------------------------
def one(task):
    return trace.read(*task)


def results(wanted, receipts, folder, maps):
    tasks = [(c, receipts[c['id']], folder / f"{receipts[c['id']]['key']}.jsonl.gz", maps) for c in wanted if c['id'] in receipts]
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one, tasks, chunksize=4))


def collect(wanted, arm, lane, folder):
    """Receipts that are already here, without asking the server."""
    found = {}
    for c in wanted:
        for attempt in range(1, games.TRIES + 1):
            got = games.stored(folder, games.job(c, arm, lane, attempt)[0])
            if got:
                found[c['id']] = got
    return found


# ---- The report -----------------------------------------------------------------------------------------------------------------
def points(r):
    return dict(W=1, C=0.5).get(r['outcome'], 0)


def percent(x):
    return 'below 0%' if x < 0 else 'above 100%' if x > 1 else f'{100 * x:.0f}%'


def tally(rows):
    n = collections.Counter(r['outcome'] for r in rows)
    lives = [r['frame'] / 300 for r in rows if r['outcome'] == 'L']
    return f"{n['W']}/{n['L']}/{n['C']}" + (f"+{n['X']}X" if n['X'] else '') + (f' ({statistics.median(lives):.0f} min)' if lives else '')


def levels(rows, value):
    played = {f: [(SHARE[r['opponent']], value(r)) for r in rows if r['opponent'] in SHARE and len(r['us']) == 1 and r['us'][0] == f] for f in F}
    played = {f: v for f, v in played.items() if v}
    if not played:
        return {}
    return {**stats.level_for_half(played), **stats.level_for_half({'all': [x for v in played.values() for x in v]})}


MEASURES = [('soldiers', 'gold into soldiers', '%'), ('quality', 'gold into upgrades, research and heroes', '%'), ('upgrades', '  upgrades and research', '%'), ('heroes', '  heroes', '%'),
            ('economy', 'gold into farms', '%'), ('buildings', 'gold into other buildings', '%'), ('spent', 'gold spent', ''), ('battalions', 'battalions trained', ''), ('heroes_bought', 'heroes bought', ''),
            ('farms', 'farms held', '')]
STYLE = [('first_attack', 'first attack, min'), ('first_house', 'first blow at a building, min'), ('attacks', 'attacks in 5 min'), ('pushes', '  with four or more battalions'), ('orders', 'orders a minute')]
ALONE = [('idle', 'idle battalions', '%'), ('gold', 'gold unspent, usual', ''), ('gold_most', 'gold unspent, most', ''), ('calls_in_bases', 'calls beside a base or outpost', '')]


def likeness(rows):
    """[(faction, minute or None, measure, ours, [25%, median, 75%] of top players, how far outside in widths of that range, games)]"""
    out = []
    for f in F:
        P = [r['players'][0] for r in rows if len(r['us']) == 1 and r['us'][0] == f and r.get('players') and 'marks' in r['players'][0]]
        def add(minute, key, label, unit, values, human):
            values = [v for v in values if v is not None]
            if len(values) < 5:
                return
            ours = statistics.median(values)
            if human is None:
                out.append((f, minute, label, unit, ours, None, 0, len(values)))
                return
            low, middle, high = human[1:4]
            width = max(high - low, 0.1 * abs(middle), 0.05 if unit == '%' else 0.5)      # our own error is about 5 points
            out.append((f, minute, label, unit, ours, (low, middle, high), (low - ours if ours < low else ours - high if ours > high else 0) / width, len(values)))
        for minute in trace.MARKS:
            at = [dict(m, quality=m['upgrades'] + m['heroes']) for p in P for k, m in p['marks'].items() if int(k) == minute]
            human = HUMAN[f]['marks'][str(minute)]
            for key, label, unit in MEASURES:
                add(minute, key, label, unit, [m[key] for m in at], human.get(key))
            for kind in ['foot'] + [c for c, _ in trace.CLASSES]:
                add(minute, kind, f'army: {kind}', '%', [m['mix'].get(kind, 0) for m in at if m['mix']], human['mix'].get(kind))
        for key, label in STYLE:                           # no attack at all counts as later than any
            add(None, key, label, '', [NEVER if p[key] is None and key.startswith('first') else p[key] for p in P], HUMAN[f][key])
        for key, label, unit in ALONE:
            add(None, key, label, unit, [p[key] for p in P], None)
    return out


NEVER = 999


def shown(x, unit):
    return 'never' if x == NEVER else f'{100 * x:.0f}%' if unit == '%' else f'{x:.0f}' if abs(x) >= 20 else f'{x:.1f}'


def report(name, size, arm, wanted, rows):
    """(text, summary)"""
    good = [r for r in rows if r['outcome'] != 'X']
    broken = [r for r in rows if r['outcome'] == 'X']
    ran = [r for r in rows if r['frame'] >= 0]
    half, even = levels(ran, lambda r: float(r['outcome'] == 'W')), levels(ran, points)
    maths = ", the game's own maths" if arm.get('game_maths') else ''
    T = [f"{name}: {size}, {len(rows)} of {len(wanted)} games. exe {arm['exe_sha256'][:12]}, scripts {arm['tested_sha256'][:12]}, limit {games.CAP} frames ({games.CAP // 300} min){maths}", '']
    T += ['HOW MUCH OF ITS BONUS EA\'S HARD AI MAY KEEP (90% range)', f"{'':10}{'wins half':>26}   {'holds even (alive = half a win)':>34}   {'won/lost/alive against 0, 33, 67, 100%':<}"]
    for f in [*F, 'all']:
        if f in half:
            r = [x for x in good if len(x['us']) == 1 and (f == 'all' or x['us'][0] == f)]
            cell = lambda h: f'{percent(h[1])} ({percent(h[0])} to {percent(h[2])})'
            T.append(f'{f:10}{cell(half[f]):>36}{cell(even[f]):>36}   ' + '  '.join(tally([x for x in r if x['opponent'] == o]).split(' ')[0] for o in SHARE))
    # --- the weakest first
    groups = collections.defaultdict(list)
    for r in ran:
        a = '+'.join(r['us'])
        groups[f"{a} against {'+'.join(r['them'])}"].append(r)
        groups[f"{a} on {r['kind']}"].append(r)
        if r['opponent'] not in SHARE:                     # the levels are in the table above
            groups[f"{a} against {r['opponent']}"].append(r)
    ranked = sorted(((statistics.mean(points(r) for r in v), statistics.median(r['frame'] for r in v), k, v) for k, v in groups.items() if len(v) >= 3), key=lambda x: x[:2])
    T += ['', 'WEAKEST CELLS over all levels (won/lost/alive, median defeat)'] + [f'  {k:44}{tally(v)}' for _, _, k, v in ranked[:12]]
    alike = likeness(good)
    worst = {}
    for x in alike:                                        # one line per faction and measure, and one for its army: where it is furthest off
        what = x[0], x[2].split(':')[0]
        if x[6] > worst.get(what, (0,) * 8)[6]:
            worst[what] = x
    gaps = sorted(worst.values(), key=lambda x: -x[6])
    T += ['', 'LARGEST GAPS TO TOP PLAYERS (median here; median and middle half of the players)']
    for f, minute, label, unit, ours, human, far, n in gaps[:16]:
        T.append(f"  {f:9}{label.strip() + (f' by {minute}:00' if minute else ''):52}{shown(ours, unit):>8}   players {shown(human[1], unit)} ({shown(human[0], unit)} to {shown(human[2], unit)})")
    # --- everything
    duels = [r for r in ran if len(r['us']) == 1]
    T += ['', 'BY OPPONENT (won/lost/alive, median defeat)', f"{'':10}" + ''.join(f'{o:>17}' for o in [*SHARE, *plan.STYLES, 'pro'])]
    T += [f'{f:10}' + ''.join(f"{tally([r for r in duels if r['us'][0] == f and r['opponent'] == o]):>17}" for o in [*SHARE, *plan.STYLES, 'pro']) for f in F]
    T += ['', 'BY MATCHUP (row: tested)', f"{'':10}" + ''.join(f'{o:>17}' for o in F)]
    T += [f'{f:10}' + ''.join(f"{tally([r for r in duels if r['us'][0] == f and r['them'][0] == o]):>17}" for o in F) for f in F]
    kinds = list(dict.fromkeys(r['kind'] for r in duels))
    T += ['', 'BY MAP', f"{'':26}" + ''.join(f'{f:>17}' for f in F)] + [f'{k:26}' + ''.join(f"{tally([r for r in duels if r['us'][0] == f and r['kind'] == k]):>17}" for f in F) for k in kinds]
    T += ['', 'BY SEAT   ' + '   '.join(f"start {s + 1}: {tally([r for r in duels if r['our_places'][0] == s])}" for s in (0, 1))]
    teams = [r for r in ran if len(r['us']) > 1]
    if teams:
        T += ['', 'TEAMS'] + [f"{'+'.join(k[0])+' - '+'+'.join(k[1]):52}{tally(v)}" for k, v in sorted(group(teams, lambda r: (r['us'], r['them'])).items())]
    T += ['', 'PLAY BESIDE TOP PLAYERS (1v1): median here [middle half of the players], * outside it. n = games here', f"{'':42}" + ''.join(f'{f"by {m}:00":>24}' for m in trace.MARKS)]
    for f in F:
        mine = [x for x in alike if x[0] == f]
        if not mine:
            continue
        T.append(f + ' ' * (42 - len(f)) + ''.join(f"{'n ' + str(next((x[7] for x in mine if x[1] == m), 0)):>24}" for m in trace.MARKS))
        cell = lambda x: shown(x[4], x[3]) + ('*' if x[6] else ' ') + (f' [{shown(x[5][0], x[3])} to {shown(x[5][2], x[3])}]' if x[5] else ' [not in replays]')
        for label in dict.fromkeys(x[2] for x in mine if x[1]):
            row = {x[1]: x for x in mine if x[2] == label}
            if not label.startswith('army') or any(x[4] >= 0.03 or x[5][2] >= 0.03 for x in row.values()):
                T.append(f'  {label:40}' + ''.join(f'{cell(row[m]) if m in row else "":>24}' for m in trace.MARKS))
        T += [f'  {label:40}{cell(x):>24}   n {x[7]}' for x in mine for label in [x[2]] if not x[1]]
    faults = [(r['key'], r['id'], x) for r in rows for x in r['faults']]
    kinds = collections.Counter(fault_kind(x) for _, _, x in faults)
    T += ['', f'FAULTS: {len(broken)} games without a result' + ''.join(f'; {k} {n}' for k, n in kinds.most_common())] + [f'  {k}  {i}  {x}' for k, i, x in faults]
    missing = [c['id'] for c in wanted if c['id'] not in {r['id'] for r in rows}]
    T += ['', f'NOT PLAYED: {len(missing)}'] + [f'  {i}' for i in missing[:20]] if missing else []
    rate = [float(r['outcome'] == 'W') for r in ran]
    summary = dict(wins_half={f: list(v) for f, v in half.items()}, holds_even={f: list(v) for f, v in even.items()}, won=sum(rate), games=len(ran), missing=missing,
                   gaps=[dict(faction=f, minute=m, measure=l, ours=o, players=h, far=round(d, 2), games=n) for f, m, l, _, o, h, d, n in alike], faults=[dict(key=k, id=i, fault=x) for k, i, x in faults])
    return '\n'.join(T) + '\n', summary


def group(rows, key):
    out = collections.defaultdict(list)
    for r in rows:
        out[tuple(map(tuple, key(r)))].append(r)
    return out


def fault_kind(text):
    for word, kind in (('never started', 'never started'), ('crash', 'crash'), ('called', 'call beside a base'), ('did nothing', 'idle army'), ('orders refused', 'orders refused'),
                       ('orders in', 'too many orders'), ('buildings', 'not building'), ('unspent', 'gold unspent')):
        if word in text:
            return kind
    return 'other'


def write(a, out, arm, wanted, rows):
    text, summary = report(arm['name'], file_name(a), arm, wanted, rows)
    (out / f'{file_name(a)}.txt').write_text(text)
    (out / f'{file_name(a)}.json').write_text(json.dumps(dict(arm=arm, size=a.size, block=a.block, cap=games.CAP, summary=summary, games=rows), indent=1))
    return text


# ---- Two candidates ------------------------------------------------------------------------------------------------------------
def rank(r):
    """Won, sooner is better; then alive; then lost, later is better; a crash is the shortest life."""
    return dict(W=(3, -r['frame']), C=(2, 0), L=(1, r['frame']), X=(0, r['frame']))[r['outcome']]


def compare(a, b):
    if a['cap'] != b['cap'] or any(a['arm']['opponents'][o] != b['arm']['opponents'][o] for o in SHARE | dict.fromkeys(plan.STYLES)):
        raise ValueError('not the same limit or not the same opponents')
    if bool(a['arm'].get('game_maths')) != bool(b['arm'].get('game_maths')):
        raise ValueError("one of them was played with Wine's maths, the other with the game's")
    A, B = ({r['id']: r for r in x['games'] if r['frame'] >= 0} for x in (a, b))
    same_pro = a['arm']['opponents'].get('pro') == b['arm']['opponents'].get('pro')
    both = [i for i in A if i in B and (same_pro or A[i]['opponent'] != 'pro')]
    T = [f"{b['arm']['name']} against {a['arm']['name']}, {len(both)} games with the same seeds", f"{'':10}{'games':>6}{'won before':>12}{'won now':>9}{'won only now/before':>21}{'chance':>8}{'change in points':>28}{'better/worse':>14}{'chance':>8}"]
    out = {}
    for f in [*F, 'teams', 'all']:
        ids = [i for i in both if f == 'all' or (f == 'teams' and len(A[i]['us']) > 1) or A[i]['us'] == [f]]
        if not ids:
            continue
        won = lambda x: x['outcome'] == 'W'
        gain, loss = sum(won(B[i]) and not won(A[i]) for i in ids), sum(won(A[i]) and not won(B[i]) for i in ids)
        up, down = sum(rank(B[i]) > rank(A[i]) for i in ids), sum(rank(B[i]) < rank(A[i]) for i in ids)
        mean, low, high = stats.mean_range([points(B[i]) - points(A[i]) for i in ids])
        out[f] = dict(games=len(ids), before=sum(won(A[i]) for i in ids), now=sum(won(B[i]) for i in ids), only_now=gain, only_before=loss, p_wins=stats.sign_test(gain, loss),
                      points=[mean, low, high], better=up, worse=down, p_order=stats.sign_test(up, down))
        o = out[f]
        T.append(f"{f:10}{o['games']:6}{o['before']:12}{o['now']:9}{f'{gain}/{loss}':>21}{o['p_wins']:8.3f}{f'{mean:+.3f} ({low:+.3f} to {high:+.3f})':>28}{f'{up}/{down}':>14}{o['p_order']:8.3f}")
    clear = out['all']['points'][1] > 0
    falls = [f for f in F if f in out and out[f]['points'][2] < 0]
    T += ['', 'Clearly better as a whole.' if clear else 'Not clearly better as a whole.', f"Clearly worse: {', '.join(falls)}." if falls else 'No faction is clearly worse.',
          'Better/worse compares each pair of games: won sooner, alive, lost later. Points: won 1, alive 1/2. Clearly = the 90% range does not touch 0.']
    return '\n'.join(T) + '\n', out


def noise(blocks):
    """Blocks hold the same games with other seeds, so all that differs between them is luck."""
    first = blocks[0]
    game = lambda r: (r['us'], r['them'], r['opponent'], r['map'], r['our_places'])
    if any(b['arm']['exe_sha256'] != first['arm']['exe_sha256'] or b['arm']['tested_sha256'] != first['arm']['tested_sha256'] or list(map(game, b['games'])) != list(map(game, first['games'])) for b in blocks):
        raise ValueError('not blocks of one candidate, or one of them is not complete')
    T = [f"{len(blocks)} blocks of {len(first['games'])} games: only luck differs", f"{'':10}" + ''.join(f'{f:>22}' for f in [*F, 'all'])]
    cell = lambda v: f'{100 * v[1]:.0f}% ({100 * v[0]:.0f} to {100 * v[2]:.0f})'
    for key, label in (('wins_half', 'wins half'), ('holds_even', 'holds even')):
        T += [f'{label:10}' + ''.join(f"{cell(b['summary'][key][f]):>22}" for f in [*F, 'all']) for b in blocks]
        middles = [b['summary'][key]['all'][1] for b in blocks]
        T.append(f'  the overall number moves by {100 * statistics.stdev(middles):.0f} points (standard deviation)')
    T.append('won       ' + ', '.join(str(sum(r['outcome'] == 'W' for r in b['games'])) for b in blocks))
    pairs = [(x, y) for i, x in enumerate(blocks) for y in blocks[:i]]
    for label, value in (('points a game', points), ('share of games won', lambda r: float(r['outcome'] == 'W'))):
        spread = statistics.pstdev([value(b) - value(a) for x, y in pairs for a, b in zip(x['games'], y['games'])])
        T.append(f'{label}: a pair of games differs by {spread:.2f} (standard deviation), so two candidates must differ by '
                 + ', '.join(f'{2.8 * spread / n ** 0.5:.3f} in {size}' for size, n in plan.SIZES.items()) + ' to be told apart 8 times in 10')
    return '\n'.join(T) + '\n'


# ---- The command --------------------------------------------------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    for name in ('play', 'report'):
        s = sub.add_parser(name)
        s.add_argument('out', type=pathlib.Path)
        s.add_argument('--size', choices=list(plan.SIZES), default='quick')
        s.add_argument('--block', type=int, default=0, help='0 for scoring; 1, 2, ... the same games with other seeds, to measure noise')
        s.add_argument('--first-seed', type=int, default=1)
        s.add_argument('--seeds', type=int, default=120)
        s.add_argument('--maps', type=pathlib.Path, required=True, help='what maps.py wrote')
        s.add_argument('--other-maps', help='JSON with other maps than those in cells.py')
        s.add_argument('--lane', required=True)
        if name == 'play':
            s.add_argument('--tree', required=True, help='checkout of the tested AI, with game/')
            s.add_argument('--spec', nargs='+', default=['@pro-ai.txt'])
            s.add_argument('--variant', required=True, help='registered test exe with the exact cap (bench/README.md)')
            s.add_argument('--exe-sha256', required=True)
            s.add_argument('--pro', required=True, help='CHECKOUT:SPEC of who plays the "pro" games: the released AI or an earlier version of the new one')
            s.add_argument('--pro-brain', choices=['same', 'second', 'none'], required=True, help='its brain: the one in the exe, a second one in the exe (brains.py), or scripts only')
            s.add_argument('--game-maths', action='store_true', help="load the game's own msvcr71.dll and msvcp71.dll instead of Wine's, as on Windows")
            s.add_argument('--window', type=int, default=9)
            s.add_argument('--seconds', type=int, default=3600)
            s.add_argument('--run', action='store_true')
    s = sub.add_parser('compare')
    s.add_argument('before', type=pathlib.Path)
    s.add_argument('after', type=pathlib.Path)
    s = sub.add_parser('noise')
    s.add_argument('blocks', type=pathlib.Path, nargs='+')
    a = p.parse_args(argv)
    if a.what == 'compare':
        print(compare(json.loads(a.before.read_text()), json.loads(a.after.read_text()))[0], end='')
        return
    if a.what == 'noise':
        print(noise([json.loads(f.read_text()) for f in a.blocks]), end='')
        return
    out, maps, wanted = a.out.resolve(), json.loads(a.maps.read_text()), chosen(a)
    a.pro = f"{pathlib.Path(a.pro.split(':')[0]).resolve()}:{a.pro.split(':', 1)[1]}" if a.what == 'play' else None
    if a.what == 'play' and not a.run:
        print(f"{len(wanted)} games of {games.CAP} frames at most, seeds {min(c['seed'] for c in wanted)} to {max(c['seed'] for c in wanted)}; nothing submitted without --run")
        print(*(c['id'] for c in wanted), sep='\n')
        return
    if a.what == 'play':
        arm = prepare(a, out)
        with open(out / 'lock', 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            receipts = games.play(wanted, arm, a.lane, out / 'games', a.window, a.seconds)
    else:
        arm = json.loads((out / 'arm.json').read_text())
        receipts = collect(wanted, arm, a.lane, out / 'games')
    print(write(a, out, arm, wanted, results(wanted, receipts, out / 'games', maps)), end='')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        sys.exit(f'score: {e}')
