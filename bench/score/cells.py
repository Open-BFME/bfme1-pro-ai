"""Which games make up a scorecard. quick is the beginning of standard, standard the beginning of full, so a longer run keeps what the shorter
one has played. In each size every faction, matchup, opponent and map kind appears, spread as evenly as it can be: every next game takes the
map and the seats that its factions and its opponent have seen least."""
import collections, itertools

FACTIONS = ['Gondor', 'Rohan', 'Isengard', 'Mordor']
LEVELS = ['ea-0', 'ea-33', 'ea-67', 'ea-100']
STYLES = ['rush', 'boom', 'turtle']
# map: (what kind it is, start places of one side and of the other)
DUEL = {'map mp fords of isen': ('Fords', (0,), (1,)),
        'map mp westfold': ('castles, expansions', (0,), (1,)),
        'map mp rohan': ('castles, small', (0,), (1,)),
        'map mp fangorn': ('castles, four outposts', (0,), (1,)),
        'map mp mirkwood': ('castles, no outposts', (0,), (1,)),
        'map mp little lune': ('castles, large', (0,), (1,)),
        'map mp osgiliath': ('camps, expansions', (0,), (1,)),
        'map mp greenway': ('camps, small', (0,), (1,))}
TEAMS = {2: {'map mp anorien': ('castles, 2v2', (0, 1), (2, 3)), 'map mp osgiliath': ('camps, 2v2', (0, 2), (1, 3))},
         3: {'map mp dimrill dale': ('castles, 3v3', (0, 3, 4), (1, 2, 5)), 'map mp near harad': ('camps, 3v3', (0, 1, 2), (3, 4, 5))}}
LINEUPS = [('Gondor', 'Isengard', 'Rohan', 'Mordor'), ('Rohan', 'Mordor', 'Gondor', 'Isengard'), ('Gondor', 'Rohan', 'Isengard', 'Mordor'), ('Isengard', 'Mordor', 'Gondor', 'Rohan')]
SIZES = {'quick': 64, 'standard': 256, 'full': 640}


def wanted():
    """(our factions, theirs, opponent) in the order of play: the quick set, the rest of the standard set, the rest of the full set."""
    pairs = list(itertools.product(FACTIONS, FACTIONS))
    level = lambda n: [((a,), (b,), LEVELS[(i // 4 + i + n) % 4]) for i, (a, b) in enumerate(pairs)]      # n = 0..3 gives every matchup every level
    others = [((FACTIONS[(k + k // 4) % 4],), (FACTIONS[(k + k // 4 + 1 + k // 8) % 4],), o) for k, o in enumerate([*STYLES, 'pro'] * 30)]
    def team(n, k):
        a, b, c, d = LINEUPS[k % 4]
        return (a, b, a)[:n], (c, d, c)[:n], LEVELS[(k + k // 4) % 4]
    twos, threes = [team(2, k) for k in range(48)], [team(3, k) for k in range(24)]
    out = level(0) + level(1) + level(2) + others[:12] + twos[:2] + threes[:2]                                    # quick
    out += level(3) + [x for _ in range(2) for n in range(4) for x in level(n)] + others[12:40] + twos[2:16] + threes[2:8]       # standard
    return out + [x for _ in range(4) for n in range(4) for x in level(n)] + others[40:] + twos[16:] + threes[8:]                 # full


def cells(size, block=0, first_seed=1, seeds=120, duel=DUEL, teams=TEAMS):
    """`block` 1, 2, ... are the same games with other seeds, for measuring noise. All seeds lie in first_seed .. first_seed + seeds - 1.
    Other maps can be given for a check on ground that nobody has worked on."""
    seen, out = collections.Counter(), []
    for i, (us, them, opponent) in enumerate(wanted()):
        n = len(us)
        maps = duel if n == 1 else teams[n]
        def used(choice):
            name, seat = choice
            return (sum(3 * seen[n, 'us', f, name] + 2 * seen[n, 'them', f, name] for f in us) + 3 * seen[n, opponent, name] + 2 * seen[n, name] + seen[n, name, seat]
                    + 2 * sum(seen[n, 'us', f, seat] for f in us) + seen[n, opponent, seat] + 6 * seen[n, us, them, name])
        name, seat = min(itertools.product(sorted(maps, key=lambda m: (list(maps).index(m) + i) % len(maps)), (i % 2, 1 - i % 2)), key=used)
        for f in us:
            seen[n, 'us', f, name] += 1
            seen[n, 'us', f, seat] += 1
        for f in them:
            seen[n, 'them', f, name] += 1
        for k in ((n, opponent, name), (n, name), (n, name, seat), (n, opponent, seat), (n, us, them, name)):
            seen[k] += 1
        kind, *places = maps[name]
        cell = dict(us=list(us), them=list(them), opponent=opponent, map=name, kind=kind, our_places=list(places[seat]), their_places=list(places[1 - seat]))
        game = '-'.join([name[7:].replace(' ', '_'), '+'.join(us), '+'.join(them), opponent, f"p{cell['our_places'][0] + 1}"])
        number = i + 40 * block
        while (game, number % seeds) in seen:
            number += 1
        seen[game, number % seeds] = 1
        out.append(dict(cell, seed=first_seed + number % seeds, id=f'{game}-{first_seed + number % seeds}'))
    return out[:SIZES[size]]
