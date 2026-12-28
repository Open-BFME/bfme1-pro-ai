"""Build an arena-only runner. Never change the native sources or write a player payload."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def instrument(source):
    # Fail a build, not a trial, if the brain's frame/think order changes.
    for old, new in (
        ('static void configure() {', '#include "arena.cpp"\nstatic void configure() {'),
        ('    if (!s_on) return;', '    if (!s_on || !arena_frame()) return;'),
        ('    look_around();', '    look_around();\n    arena_policy();'),
        ('    s_behaviour = -1;\n}\nstatic void report()',
         '    s_behaviour = -1;\n    arena_advance();\n}\nstatic void report()'),
    ):
        if source.count(old) != 1:
            raise ValueError(f'expected one brain.cpp hook: {old}')
        source = source.replace(old, new)
    return source


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('open_bfme', 'retail', 'runner', 'output'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    if args.output.exists() or args.output.is_symlink():
        p.error('choose a new output file; existing files are never overwritten')
    with tempfile.TemporaryDirectory() as temp:
        native = Path(temp) / 'native'
        shutil.copytree(HERE.parents[1] / 'native', native)
        shutil.copy(HERE / 'arena.cpp', native)
        (Path(temp) / 'game').symlink_to(HERE.parents[1] / 'game')  # patch.py takes the matchups from the ini files there
        brain = native / 'brain.cpp'
        brain.write_text(instrument(brain.read_text()))
        subprocess.run([sys.executable, native / 'build.py', args.open_bfme, args.retail,
                        '--test', args.runner, args.output], check=True)
