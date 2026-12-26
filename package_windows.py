"""python3 package_windows.py python-3.13.17-embed-win32.zip Pro-AI-Windows.zip"""
import hashlib
import io
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from launcher import ROOT, sources

RUNTIME = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-win32.zip'
SHA256 = '4afd37bc88ed1391209a4c58deb902cd0741a476692412b23d340aff6e9285e7'


def package(runtime, output):
    data = runtime.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError(f'Wrong runtime SHA-256. Get the official archive: {RUNTIME}')
    with ZipFile(io.BytesIO(data)) as python, ZipFile(output, 'x') as z:
        def add(name, content):
            z.writestr(ZipInfo('BFME Pro AI/' + name), content, compress_type=ZIP_DEFLATED)
        add('Play Pro AI.cmd', (ROOT / 'windows/play.cmd').read_text('ascii').replace('\n', '\r\n').encode())
        for name in (*sources(), 'compatibility.py', 'launcher.py', 'windows_ui.py', 'LICENSE'):
            add('app/' + name, (ROOT / name).read_bytes())
        for name in sorted(python.namelist()):
            content = python.read(name)
            if name == 'python313._pth':
                content += b'\r\n..\r\n'
            add('app/runtime/' + name, content)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(f'{__doc__}\nGet: {RUNTIME}')
    package(Path(sys.argv[1]), Path(sys.argv[2]))
