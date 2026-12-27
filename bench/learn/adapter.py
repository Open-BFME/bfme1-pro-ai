"""Compile a private, test-only native strategy family into build/fast2.exe's copy."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import bindings

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def canonical(params):
    if not isinstance(params, dict) or params.keys() - bindings.BOUNDS.keys():
        raise ValueError(f'expected settings from {list(bindings.BOUNDS)}: {params}')
    pairs = []
    for name, value in sorted(params.items()):
        low, default, high = bindings.BOUNDS[name]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f'{name}: expected integer {low}..{high}, got {value!r}')
        if value != default:
            pairs.append(f'{name}={value}')
    return ','.join(pairs)


def settings():
    if not 1 <= len(bindings.BOUNDS) <= 8:
        raise ValueError('expected 1..8 bindings')
    variables, rows = [], []
    for name, (low, default, high) in sorted(bindings.BOUNDS.items()):
        if (not re.fullmatch('[a-z][a-z0-9_]{0,19}', name)
                or any(type(v) is not int for v in (low, default, high))
                or not 0 <= low <= default <= high <= 9999 or low == high):
            raise ValueError(f'invalid binding: {name}')
        variables.append(f'static int tune_{name};')
        rows.append(f'    {{"{name}", {low}, {default}, {high}, &tune_{name}}},')
    return '\n'.join([*variables, 'static const TuneSetting s_tune[] = {', *rows, '};', ''])


def replace_once(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f'{path}: expected exactly one occurrence of {before!r}')
    path.write_text(text.replace(before, after))


def stage(directory):
    native = directory/'native'
    shutil.copytree(ROOT/'native', native, ignore=shutil.ignore_patterns('payload.bin', '__pycache__'))
    (native/'settings.inc').write_text(settings())
    shutil.copyfile(HERE/'tune.h', native/'tune.h')
    brain = native/'brain.cpp'
    anchor = '#include "behaviours/list.h"'
    replace_once(brain, anchor, '#include "tune.h"\n' + anchor)
    anchor = 'if (log && s_log == 0) s_log = c_fopen(log, "a");'
    replace_once(brain, anchor, anchor + '\n    configure_tune();')
    bindings.bind(native/'behaviours', replace_once)
    return native


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('open_bfme')
    parser.add_argument('retail')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    runner = ROOT/'build/fast2.exe'
    if b'BFME_EXACT_CAP' not in runner.read_bytes() or args.output.exists():
        parser.error('need freshly built exact-cap fast2.exe and unused output path')
    with tempfile.TemporaryDirectory() as directory:
        native = stage(Path(directory))
        subprocess.run([sys.executable, '-B', native/'build.py', args.open_bfme, args.retail,
                        '--test', runner, args.output], check=True, timeout=200)


if __name__ == '__main__':
    main()
