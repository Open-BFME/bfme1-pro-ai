"""Offline decision certificates for a trusted single-threshold test build."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from bench import nxq, series


def require(ok, message):
    if not ok:
        raise ValueError(message)


def threshold(case, original):
    params = case['params']
    if params == '':
        return original
    require(re.fullmatch(r'threshold=[0-9]', params), 'expected threshold=N (0..9)')
    return int(params[-1])


def validate_match(case, result, job, rows):
    seat, cap, watch = case['seat'], case['cap'], case['watch']
    require(seat in (0, 1) and 250 < cap <= 9000 and 'watch' in watch.split(','), 'expected diagnostic 1v1')
    for digest in (case['exe_sha256'], case['mod_sha256']):
        require(re.fullmatch('[0-9a-f]{64}', digest), 'expected pinned SHA-256')
    env = [f'BFME_BRAINPLAYERS={seat+1}', 'BFME_BRAIN='+watch, 'BFME_CENSUS=1',
           'BFME_COUNTERS=1', f'BFME_EXACT_CAP={cap}']
    if case['params']:
        env.append('BFME_TUNE='+case['params'])
    expected = dict(exe=case['exe_sha256'], mod=str(nxq.Q/'mods'/(case['mod_sha256']+'.big')),
                    variant=case['variant'], seed=case['seed']*1000, map='map mp fords of isen',
                    slots=f'4,4,{seat},0;4,5,{1-seat},1', noobs=False, stop=None,
                    every=250, max_frame=cap, env=sorted(env))
    for key, value in expected.items():
        require(job[key] == value, f'wrong job {key}')
    require(nxq.key(expected) == job['key'] == result['key'], 'wrong receipt key')
    end = job['frame']
    require(0 < end <= cap and end == result['frame'], 'terminal frame mismatch')
    outcome, events = series.validate(case, job, rows)
    require(end > 250, 'need at least one native cost sample')
    require([e['when'] for e in events['slots']] == ['pre', 'post'] and
            events['slots'][0]['d'] == events['slots'][1]['d'], 'wrong pre-launch slots')
    require([e['f'] for e in events['h']] == [-1, -2, *range(250, end, 250), end], 'incomplete hashes')
    require(result['outcome'] == outcome, 'wrong reported outcome')


def ordered(rows):
    for row in rows:
        if row['ev'] == 't':
            continue
        if row['ev'] == 'brain_cost':
            row = row.copy()
            del row['kcycles_a_frame'], row['most']
        yield row


def classify(rows, actual):
    gates = [(index, row) for index, row in enumerate(rows) if row['ev'] == 'gate']
    require([g['f'] for _, g in gates] == list(range(6, rows[-1]['f'], 5)), 'missing or repeated gate')
    frames = [row['f'] for row in rows if row.get('f', -1) >= 0]
    require(frames == sorted(frames), 'out-of-order trace')
    first = {}
    for index, gate in gates:
        value = gate['value']
        require(type(value) is int and value >= -1 and gate['player'] == 4, 'invalid gate input')
        answer = -1 if value == -1 else int(value >= actual)
        require(type(gate['yes']) is int and gate['yes'] == answer, f'bad gate at {index}')
        if value >= 0:
            for candidate in range(10):
                if (value >= candidate) != answer:
                    first.setdefault(candidate, index)
    return first


def compare(base, other, index):
    # The threshold can first influence execution at the answer, not the input.
    count = len(base) if index is None else index
    if index is None:
        require(len(other) == count, 'no-op changed event count')
    else:
        require(len(other) > index, 'missing first decision')
    for n in range(count):
        if json.dumps(base[n], allow_nan=False) != json.dumps(other[n], allow_nan=False):
            raise ValueError(f'event {n} differs: {base[n]["ev"]} f{base[n].get("f")}')
    if index is not None:
        require(other[index] == dict(base[index], yes=1-base[index]['yes']), 'wrong first decision')


def load(manifest, directory, name, original):
    case, = [x for x in manifest if x['id'] == name]
    result, = [x for x in json.loads((directory/'results.json').read_text()) if x['id'] == name]
    def read(key):
        path = (directory/result[key]).resolve()
        require(not Path(result[key]).is_absolute() and path.is_relative_to(directory.resolve()), 'not run-relative')
        data = path.read_bytes()
        pin = key + '_sha256'
        if pin in result:
            require(hashlib.sha256(data).hexdigest() == result[pin], f'changed {key} receipt')
        return data
    job = json.loads(read('job'))
    data = read('trace')
    rows = [json.loads(line) for line in data.splitlines()]
    validate_match(case, result, job, rows)
    rows = list(ordered(rows))
    first = classify(rows, threshold(case, original))
    return case, rows, first, hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('id')
    parser.add_argument('--original', type=int, required=True, choices=range(10))
    parser.add_argument('--check', help='verify a second completed ID in this study')
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    case, rows, first, digest = load(manifest, args.directory, args.id, args.original)
    report = dict(id=args.id, trace_sha256=digest, events=len(rows), through=rows[-1]['f'],
                  no_op=[n for n in range(10) if n not in first and n != threshold(case, args.original)],
                  replay={n: rows[index]['f'] for n, index in first.items()})
    if args.check:
        require(args.check != args.id, 'cannot compare a receipt to itself')
        other, test, _, _ = load(manifest, args.directory, args.check, args.original)
        require(other == dict(case, id=args.check, params=other['params']), 'different study conditions')
        index = first.get(threshold(other, args.original))
        compare(rows, test, index)
        report.update(verified=args.check, equal_events=len(rows) if index is None else index)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
