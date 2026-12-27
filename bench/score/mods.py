"""mods.py TREE LABEL OUT OPPONENT[,OPPONENT...] SPEC... : the six archives in which the tested AI meets each opponent.

TREE is a checkout of the tested AI (with game/), SPEC what its build.py takes, such as @pro-ai.txt. OPPONENT is a name in rivals.py or
NAME=TREE:SPEC[:SPEC...], any other checkout, such as the released AI or an earlier version of the new one.

The engine gives an AI player the scripts of the map's side whose faction has the same `Side`, so one archive holds four sets of scripts at
most. GI-RM: the tested AI plays Gondor and Isengard, the opponent Rohan and Mordor, and so on: four of these cover every game without a
mirror, with EA's factions as they are. GI-GI and RM-RM are for mirrors: there EA's faction Rohan is turned into a second Gondor (Mordor into
a second Isengard, and so on) whose `Side` is written in small letters, and whoever asks for a side by name (TWIN_FILES, the scripts'
SKIRMISH_PLAYER_FACTION) gets the right spelling. A twin plays the same game as the original, but not step by step.

Writes OUT/NAME.nx.tgz for `nx push` and prints one JSON line per opponent. NAME ends in the start of the archive's hash, so a registered
name always means the same bytes."""
import hashlib, json, pathlib, re, shutil, subprocess, sys, tarfile, tempfile

HERE = pathlib.Path(__file__).resolve().parent
FACTIONS = ['Rohan', 'Gondor', 'Isengard', 'Mordor']
NUMBER = {f: 3 + i for i, f in enumerate(FACTIONS)}         # in the engine's list of factions
SETS = {'GI': ('Gondor', 'Isengard'), 'RM': ('Rohan', 'Mordor'), 'GR': ('Gondor', 'Rohan'), 'IM': ('Isengard', 'Mordor')}
TWIN = {'Gondor': 'Rohan', 'Rohan': 'Gondor', 'Isengard': 'Mordor', 'Mordor': 'Isengard'}
TWIN_FILES = ['data/ini/object/civilian/civilianbuildings.ini', 'data/ini/object/system/system.ini', 'data/ini/victorysystem.ini']
KINDS = {'GI-RM': False, 'RM-GI': False, 'GR-IM': False, 'IM-GR': False, 'GI-GI': True, 'RM-RM': True}      # does it have twins?


def kind_of(us, them):
    """The archive for these factions; without twins where that is possible."""
    fits = [k for k in KINDS if set(us) <= set(SETS[k[:2]]) and set(them) <= set(SETS[k[3:]])]
    if not fits:
        raise ValueError(f'no archive for {us} against {them}')
    return fits[0]


def their_number(us, them, faction):
    return NUMBER[TWIN[faction] if KINDS[kind_of(us, them)] else faction]


def spell_sides(c, core, ours):
    """With twins the opponent and his allies are "gondor", the tested AI is "Gondor"."""
    for m in c.M.values():
        for script in m.scripts():
            for group in core.groups(script):
                for k in group.kids:
                    name, p = core.read(m, k)
                    if name == 'SKIRMISH_PLAYER_FACTION' and (p[0] in (core.ME, core.ALL, core.AL)) != ours:
                        k.head = k.head.replace(p[1].encode(), p[1].lower().encode())      # the same length


def pack(tree, prefix, twins, out, specs):
    """Runs inside TREE's own build.py, in a process of its own, because two checkouts have two sets of modules with the same names."""
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(tree), str(HERE)]
    import build, core, rivals
    c = rivals.assemble(specs[0]) if specs[0] in rivals.NAMES else build.assemble(build.parse([f'@{tree/s[1:]}' if s.startswith('@') else s for s in specs]))
    if twins:
        spell_sides(c, core, prefix == 'NX')
    out.mkdir(parents=True)
    build.emit(c, prefix, out)
    (out / 'pack.json').write_text(json.dumps(dict(files=c.files, markers=sorted(set(c.markers)), human=c.human)))


def insertion(base, text, path):
    start = 0                                              # may run into the new text when that begins like the old text behind it: the same result
    while start < min(len(base), len(text)) and base[start] == text[start]:
        start += 1
    if not text.endswith(base[start:]) or len(text) < len(base):
        raise ValueError(f'{path}: more than one insertion into EA\'s file')
    return start, text[start:len(text) - (len(base) - start)]


def merge(base, a, b, path):
    """Both sides may add one block to the same ini file of EA's; anything else needs a look."""
    if a is None or b is None or a == b:
        return a if b is None else b
    for at, new in sorted([insertion(base, a, path), insertion(base, b, path)], reverse=True):
        base = base[:at] + new + base[at:]
    return base


def name_twins(text):
    """Who may take a flag, which castle he gets there, and the victory table: every line about a faction again for its twin."""
    sides = '|'.join(FACTIONS)
    text = re.sub(rf'^\s*(?:CastleToUnpackForFaction|SidesAllowed)\s*=\s*({sides})\b.*\n', lambda m: m[0] + m[0].replace(m[1], m[1].lower(), 1), text, flags=re.M)
    return re.sub(rf'^FactionVictoryData ({sides})\b.*?^End\s*?\n', lambda m: m[0] + '\n' + m[0].replace(m[1], m[1].lower(), 1), text, flags=re.M | re.S)


def assign(templates, types, kind):
    """Which faction runs whose scripts in this kind of archive."""
    def use(faction, library):
        nonlocal types
        types, n = re.subn(rf'(^PlayerAIType {faction}SkirmishAI\n\s*LibraryMap = )"[^"]*"', lambda m: rf'{m[1]}"Libraries\{library}\{library}.map"', types, flags=re.M)
        if n != 1:
            raise ValueError(f'{faction}: AI type not found')
    us, them = (SETS[k] for k in kind.split('-'))
    for f in us:
        use(f, f'NX_AI_{f}Skirmish')
    for f in them:
        seat = TWIN[f] if KINDS[kind] else f
        use(seat, f'NY_AI_{f}Skirmish')
        if KINDS[kind]:
            find = lambda name: re.search(rf'^PlayerTemplate Faction{name}\b.*?^End\n', templates, re.M | re.S)[0]
            twin, n = re.subn(rf'^(\s*Side\s*=\s*){f}\b', lambda m: m[1] + f.lower(), find(f), flags=re.M)
            if n != 1:
                raise ValueError(f'{f}: no Side')
            twin = twin.replace(f'PlayerTemplate Faction{f}', f'PlayerTemplate Faction{seat}', 1).replace(f'{f}SkirmishAI', f'{seat}SkirmishAI')
            templates = templates.replace(find(seat), twin)
    return templates, types


def digest(root, prefix):
    h = hashlib.sha256()
    for p in sorted(root.rglob(f'{prefix}*')):
        if p.is_file():
            h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()


def archive(root, name, types, out):
    """Packs what nxq will make of the upload, for its hash, and then the upload."""
    sys.path.insert(0, str(HERE.parents[1]))
    import big
    p = root / 'data/ini/playeraitypes.ini'
    p.write_bytes(types.encode('latin1'))
    packed = root.parent / 'mod.big'
    big.pack(root, packed)
    sha = hashlib.sha256(packed.read_bytes()).hexdigest()
    packed.unlink()
    p.unlink()
    name += '-' + sha[:8]
    groups = ['Rohan', 'Gondor', 'Isengard', 'Mordor', 'Good', 'Evil', 'GI', 'GM', 'RI', 'RM', 'All']      # nxq asks for all; here they are one archive
    (root / 'groups.json').write_text(json.dumps(dict.fromkeys(groups, types)))
    with tarfile.open(out / f'{name}.nx.tgz', 'w:gz', compresslevel=6) as tar:
        tar.add(root, arcname=name)
    return [name, sha]


def compose(tree, label, out, opponents, specs):
    tree, out = pathlib.Path(tree).resolve(), pathlib.Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    ini = lambda path: (tree / 'game' / path).read_text('latin1')
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp = pathlib.Path(tmp)

        def packed(where, prefix, twins, name, s):
            folder = tmp / f'{name}-{twins}'
            if not folder.exists():
                subprocess.run([sys.executable, '-B', __file__, '--pack', str(where), prefix, str(int(twins)), str(folder), *s], check=True)
            return folder, json.loads((folder / 'pack.json').read_text())

        for opponent in opponents:
            name, _, elsewhere = opponent.partition('=')
            where, *s = elsewhere.split(':') if elsewhere else (tree, name)
            facts = dict(opponent=name, mods={})
            for kind, twins in KINDS.items():
                (ours, a), (theirs, b) = packed(tree, 'NX', twins, 'tested', specs), packed(pathlib.Path(where).resolve(), 'NY', twins, 'opponent-' + name, s)
                root = tmp / 'mod'
                shutil.copytree(ours, root)
                shutil.copytree(theirs, root, dirs_exist_ok=True)
                (root / 'pack.json').unlink()
                files = {path: merge(ini(path), a['files'].get(path), b['files'].get(path), path) for path in sorted(set(a['files']) | set(b['files']))}
                markers = sorted(set(a['markers']) | set(b['markers']))
                if markers:
                    finder = re.search(r'^Object ThreatFinder\b.*?^End', ini('data/ini/object/system/ai.ini'), re.M | re.S)[0]
                    files['data/ini/object/system/nxmarkers.ini'] = '\n\n'.join(finder.replace('Object ThreatFinder', 'Object ' + m, 1) for m in markers) + '\n'
                if twins:
                    files.update({path: name_twins(files.get(path, ini(path))) for path in TWIN_FILES})
                types = ini('data/ini/playeraitypes.ini')
                human = r'"Libraries\Multiplayer_Human\Multiplayer_Human.map"'
                if a['human'] and types.count(human):
                    types = types.replace(human, r'"Libraries\NX_Multiplayer_Human\NX_Multiplayer_Human.map"')
                files['data/ini/playertemplate.ini'], types = assign(ini('data/ini/playertemplate.ini'), types, kind)
                for path, text in files.items():
                    p = root / path
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(text.encode('latin1'))
                if not twins:
                    facts.update(tested_sha256=digest(root, 'NX_'), opponent_sha256=digest(root, 'NY_'))
                facts['mods'][kind] = archive(root, f'{label}-{name}-{kind}', types, out)
                shutil.rmtree(root)
            yield facts


if __name__ == '__main__':
    if sys.argv[1] == '--pack':
        pack(pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4] == '1', pathlib.Path(sys.argv[5]), sys.argv[6:])
    else:
        for line in compose(*sys.argv[1:4], sys.argv[4].split(','), sys.argv[5:]):
            print(json.dumps(line), flush=True)
