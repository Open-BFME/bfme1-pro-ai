"""maps.py GAME_DIR > maps.json : where every multiplayer map has its bases, outposts, plots and start places, and whether an AI plays on it at
all. Reads the game's own archives (later ones override earlier ones, as in the game). The result comes from EA's files: keep it out of the
repository."""
import collections, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import big, mapscript as m


def read(data):
    data = m.unref(data) if data[:4] == b'EAR\0' else data
    table, start = m.toc(data)
    at, sides = collections.defaultdict(list), []
    for name, _, a, b in m.chunks(data, start, len(data), table):
        if name == 'HeightMapData':
            r = m.R(data, a, b)
            size = r.u('i'), r.u('i')
        if name == 'SidesList':
            sides = re.findall(rb'Skirmish(?:Gondor|Rohan|Isengard|Mordor)', data[a:b])
        if name == 'ObjectsList':
            for _, _, c, d in m.chunks(data, a, b, table):
                r = m.R(data, c, d)
                x, y = r.u('f'), r.u('f')
                r.p += 12                                  # height, angle, flags
                what = r.s().split('/')[-1]
                if 'Waypoint' in what:
                    start_place = re.search(rb'Player_(\d)_Start', data[r.p:d])
                    what = 'Start' + start_place[1].decode() if start_place else ''
                if re.search(r'Flag|Lair|^Start', what):
                    at[what].append((round(x), round(y)))
    return dict(size=size, ai=len(set(sides)) == 4, at=at)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    files = {}
    for archive in ('maps.big', '_patch222maps.big'):
        files.update({n: b for n, b in big.entries(pathlib.Path(sys.argv[1]) / archive) if n.endswith('.map')})
    maps = {}
    for name, data in sorted(files.items()):
        found = re.fullmatch(r'maps/(map mp [^/]+)/\1\.map', name)
        if found:
            maps[found[1]] = read(data)
    json.dump(maps, sys.stdout, separators=(',', ':'))
