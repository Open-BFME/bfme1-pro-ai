"""python3 package_windows.py python-3.13.17-embed-win32.zip Pro-AI-Windows.exe"""
import hashlib
import io
import json
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from launcher import ROOT, sources

RUNTIME = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-win32.zip'
SHA256 = '4afd37bc88ed1391209a4c58deb902cd0741a476692412b23d340aff6e9285e7'
MINGW = 'i686-w64-mingw32-'


def package(runtime, output):
    data = runtime.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError(f'Wrong runtime SHA-256. Get the official archive: {RUNTIME}')
    with tempfile.TemporaryDirectory() as tmp, ZipFile(io.BytesIO(data)) as python:
        work = Path(tmp)
        for name in ('setup.c', 'setup.rc', 'setup.manifest'):
            shutil.copyfile(ROOT / 'windows' / name, work / name)
        # The runtime's original ._pth contains only its stdlib and its own directory.
        files = {name: python.read(name) for name in python.namelist() if name != 'python.exe'}
        for name in (*sources(), 'compatibility.py', 'launcher.py', 'windows_ui.py', 'LICENSE'):
            files[name] = (ROOT / name).read_bytes()
        folders = sorted({str(p) for name in files for p in PureWindowsPath(name).parents} - {'.'})
        (work / 'folders.h').write_text(''.join(f'L{json.dumps(chr(92) + name)},\n' for name in folders))
        with (work / 'files.h').open('w') as names, (work / 'setup.rc').open('a') as rc:
            for number, name in enumerate(sorted(files), 100):
                (work / f'{number}.bin').write_bytes(files[name])
                print(f'{number} RCDATA "{number}.bin"', file=rc)
                print(f'L{json.dumps(str(PureWindowsPath(name)))},', file=names)
        subprocess.run([MINGW + 'windres', 'setup.rc', '-O', 'coff', '-o', 'setup.res'], cwd=work, check=True)
        subprocess.run([MINGW + 'gcc', '-Os', '-Wall', '-Wextra', '-Werror', '-municode', '-mwindows',
                        '-static', '-s', '-Wl,--no-insert-timestamp,--nxcompat,--dynamicbase', 'setup.c',
                        'setup.res', '-lole32', '-lshell32', '-luuid', '-o', 'setup.exe'], cwd=work, check=True)
        with output.open('xb') as dest:
            dest.write((work / 'setup.exe').read_bytes())
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(f'{__doc__}\nGet: {RUNTIME}')
    package(Path(sys.argv[1]), Path(sys.argv[2]))
