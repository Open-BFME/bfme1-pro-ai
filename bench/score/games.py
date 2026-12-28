"""Plays the scorecard's games through bench/nx. Every game is named by its content, so a second run finds what is there and submits nothing
twice. One frame limit for every arm. A game that never starts (frame -1) is a fault of the machine: it is tried again, under a key of its
own, and is never a loss."""
import gzip, json, os, pathlib, re, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'bench/score')]
from bench import nxq, series
from mods import NUMBER, kind_of, their_number

CAP, TRIES = 9000, 3
GAME_MATHS = 'WINEDLLOVERRIDES=mscoree,mshtml=;msvcr71,msvcp71=n'      # Wine's own msvcr71.dll differs in the last digit of a sine


def slots(cell):
    """The tested side comes first, so its players have the numbers 4, 5, 6 in the trace."""
    us = [f'4,{NUMBER[f]},{p},0' for f, p in zip(cell['us'], cell['our_places'], strict=True)]
    them = [f"4,{their_number(cell['us'], cell['them'], f)},{p},1" for f, p in zip(cell['them'], cell['their_places'], strict=True)]
    return ';'.join(us + them)


def job(cell, arm, lane, attempt=1):
    """The nxq command and the key it will get. `arm`: variant, exe_sha256, brain (the behaviours), mods {opponent: {kind: [build, sha256]}}."""
    build, mod = arm['mods'][cell['opponent']][kind_of(cell['us'], cell['them'])]
    digits = lambda places: ''.join(str(p + 1) for p in places)
    brains = cell['our_places'] + (cell['their_places'] if cell['opponent'] in arm.get('same_brain', []) else [])
    env = [f'BFME_SLOTS={slots(cell)}', f'BFME_EXACT_CAP={CAP}', f"BFME_BRAIN={arm['brain']}", f'BFME_BRAINPLAYERS={digits(brains)}']
    if arm.get('rival_brain'):                            # an exe with a second brain in it (brains.py)
        env += [f"BFME_RIVAL={arm['rival_brain'].get(cell['opponent'], '0')}", f"BFME_RIVALPLAYERS={digits(cell['their_places'])}"]
    if arm.get('game_maths'):
        env.append(GAME_MATHS)
    if attempt > 1:
        env.append(f'BFME_TRY={attempt}')                 # nobody reads it: another key for the same game
    command = ['run', lane, build, '1v1', '--pair', 'Gondor,Isengard', '--map', cell['map'], '--seat', '0', '--seed', str(cell['seed']),
               '--max-frame', str(CAP), '--variant', arm['variant'], '--census']
    for e in env:
        command += ['--env', e]
    receipt = dict(exe=arm['exe_sha256'], mod=str(nxq.Q / 'mods' / (mod + '.big')), map=cell['map'], seed=cell['seed'] * 1000, slots='4,4,0,0;4,5,1,1',
                   noobs=False, max_frame=CAP, every=250, stop=None, env=sorted(env + ['BFME_CENSUS=1']))
    return nxq.key(receipt), command, receipt


def behaviours(tree):
    """What is on by default in this checkout, and `watch`, which gives no orders and writes down what the tested player sees."""
    table = (pathlib.Path(tree) / 'native/behaviours/list.h').read_text()
    names = re.findall(r'^\s*\{\s*"(\w+)",\s*\w+,\s*\d+,\s*1\s*\}', table, re.M)
    if not names or '"watch"' not in table:
        raise ValueError('native/behaviours/list.h: no behaviours, or no watch')
    return ','.join(names + ['watch'])


def stored(folder, key):
    p = folder / f'{key}.json'
    return json.loads(p.read_text()) if p.exists() else None


def nx(deadline, *args):
    for attempt in range(4):                              # the server drops a connection now and then; asking again changes nothing
        try:
            return series.nx(deadline, *args)
        except subprocess.CalledProcessError as e:
            if e.returncode not in (255, 12, 30) or attempt == 3:
                raise
            time.sleep(5)


def play(cells, arm, lane, folder, window, seconds):
    """Submits what is missing, at most `window` unfinished, and collects. Returns {cell id: receipt} of the cells that are through."""
    folder.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)
    deadline, done, waiting = time.monotonic() + seconds, {}, [(c, 1) for c in cells]
    while waiting and time.monotonic() < deadline:
        ready, batch = [], []
        for cell, attempt in waiting:
            key, command, want = job(cell, arm, lane, attempt)
            got = stored(folder, key)
            (ready if got else batch).append((cell, attempt, key, command, want, got))
        waiting = [x[:2] for x in batch]
        for cell, attempt, key, _, want, got in ready:
            if any(got[k] != v for k, v in want.items()):
                raise ValueError(f'{key}: not the game that was asked for')
            if got['frame'] < 0 and attempt < TRIES:
                waiting.insert(0, (cell, attempt + 1))
            else:
                done[cell['id']] = got
        if not batch:
            continue
        batch = batch[:window]
        requests = [[key, command, arm['exe_sha256'], pathlib.Path(want['mod']).stem] for _, _, key, command, want, _ in batch]
        began = time.monotonic()
        try:
            lines = nx(deadline, 'series', json.dumps(dict(requests=requests, background=None))).splitlines()
        except TimeoutError:
            break                                         # what is running goes on; the same command collects it later
        finished = []
        for (_, _, key, *_), line in zip(batch, lines, strict=True):
            state, raw = json.loads(line)
            if state in ('done', 'failed'):
                finished.append((key, raw))
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            traces = [k for k, raw in finished if json.loads(raw)['frame'] >= 0]
            if traces:
                nx(deadline, 'fetch-many', tmp, *traces)
            for k in traces:
                (folder / f'{k}.jsonl.gz').write_bytes(gzip.compress((pathlib.Path(tmp) / f'{k}.jsonl').read_bytes(), 6, mtime=0))
            for k, raw in finished:                       # the receipt last: it says that the trace is here
                series.atomic(folder / f'{k}.json', raw)
        if finished:
            print(time.strftime('%H:%M:%S'), f'{len(done) + len(finished)}/{len(cells)}', *(k for k, _ in finished), flush=True)
        else:
            time.sleep(max(0, min(began + 15, deadline) - time.monotonic()))
    return done


def push(archive_dir, name):
    """Uploads and registers one archive of mods.py. Names are never used twice, so a registration is never overwritten."""
    (ROOT / 'build').mkdir(exist_ok=True)
    target = ROOT / 'build' / f'{name}.nx.tgz'
    target.write_bytes((archive_dir / f'{name}.nx.tgz').read_bytes())
    out = subprocess.run(['bench/nx', 'push', name], cwd=ROOT, capture_output=True, text=True, timeout=300)
    target.unlink()
    if out.returncode:
        raise ValueError(f'push {name}: {out.stderr[-400:]}')
    return out.stdout.split()[-1]
