"""brains.py OUR_CHECKOUT THEIR_CHECKOUT OPEN_BFME_1 RETAIL_EXE RUNNER_EXE OUT_EXE : a test exe with two native brains in it.

For games against the released AI or an earlier version with its own brain. RUNNER_EXE is bench/mkexe.sh's; put bench/speedpatch.py on OUT_EXE
as usual. The first brain obeys BFME_BRAIN and BFME_BRAINPLAYERS, the second BFME_RIVAL and BFME_RIVALPLAYERS. They share no memory: each
source is compiled into a namespace of its own, and the two hooks call one after the other. Same requirements as native/build.py."""
import pathlib, re, shutil, subprocess, sys, tempfile

NAMES = ['brain_frame', 'brain_command', 'script_begins', 'script_ends', 'beacons_allowed', '_fltused']
BOTH = '''extern "C" int _fltused = 0;
extern "C" __declspec(dllexport) void __cdecl brain_frame(void *engine) { own::own_brain_frame(engine); rival::rival_brain_frame(engine); }
extern "C" __declspec(dllexport) int __cdecl brain_command(void *unit, void *parms) {
    if (own::s_scripts == 0) return 0;      // for an older brain too: the released one kept dying trolls alive (native/brain.cpp, brain_command)
    return own::own_brain_command(unit, parms) || rival::rival_brain_command(unit, parms);      // each holds back scripts from units it has claimed
}
extern "C" __declspec(dllexport) void __cdecl script_begins() { own::own_script_begins(); }
extern "C" __declspec(dllexport) void __cdecl script_ends() { own::own_script_ends(); }
extern "C" __declspec(dllexport) int __fastcall beacons_allowed(void *logic) { return own::own_beacons_allowed(logic); }
'''


def main(ours, theirs, open_bfme, retail, runner, out):
    with tempfile.TemporaryDirectory(dir=pathlib.Path(out).resolve().parent) as tmp:
        native = pathlib.Path(tmp) / 'native'
        native.mkdir()
        for name in ('build.py', 'patch.py', 'fixes.cpp', 'check.cpp', 'stress.cpp'):
            shutil.copy(pathlib.Path(ours) / 'native' / name, native / name)
        source = ''
        for space, tree in (('own', ours), ('rival', theirs)):
            shutil.copytree(pathlib.Path(tree) / 'native', native / space, ignore=shutil.ignore_patterns('*.bin', '__pycache__'))
            source += ''.join(f'#undef {n}\n#define {n} {space}_{n}\n' for n in NAMES) + f'namespace {space} {{\n#include "{space}/brain.cpp"\n}}\n'
        main_file = native / 'rival/brain.cpp'
        text, n = re.subn(r'"BFME_BRAIN(PLAYERS)?"', lambda m: f'"BFME_RIVAL{m[1] or ""}"', main_file.read_text())
        if n != 2:
            raise SystemExit(f'{theirs}: expected two settings in brain.cpp, found {n}')
        main_file.write_text(text)
        (native / 'brain.cpp').write_text(source + ''.join(f'#undef {n}\n' for n in NAMES) + BOTH)
        subprocess.run([sys.executable, '-B', str(native / 'build.py'), open_bfme, retail, '--test', runner, out], check=True)


if __name__ == '__main__':
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
