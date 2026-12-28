"""python3 compatibility.py GAME_DIR [path/to/pro.All.big]"""
import hashlib
import json
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent
PAYLOAD = ROOT / 'native/payload.bin'
ORIGINAL = 'lotrbfme.exe'
PATCHED = 'lotrbfme-proai.exe'
MOD = 'pro.All.big'
MAPS = '_patch222maps.big'
# Known 2.22 file sets, not Workshop version numbers.
BASE = {
    'ini.big': 'f5220a9357c467d5ed8499dc9140d2d995e487abd8ba08216dba7496782e8156',
    'libraries.big': '43e1708d3f0a6c04eaddbdbf3ae420508767049b0a8a5f15c05a9eb19140de96',
    '_patch222.big': 'f56e5215c45b05ca0ce4d751002a8cf06f4ffc7b31bca21cb758d2a3cf283511',
    '_patch222libraries.big': '0149e0bc41980dd778a3924b0d26cf63d3c89b897e2959af4d59e09ff960c7fd',
    'maps.big': '499d60ebd3c37d556dfbba4b0f0cb92bc893c94f8ca3d720b4a7125a91a368d4',
    MAPS: (
        'dc26338dabb09a97056990d6cd7b8c825c9c2fbf2e9707c4bcb6dd9acf6dbac8',
        '2a890bbe8ae0b1c54dcdb834e8a13e2273eca9c1d91524453f7aff38d0853a79',
    ),
    'bases.big': '669e231907f71bbd940d68b7dad98356dac75a4dddffc5ad48999bb53a43d719',
    '_patch222bases.big': '8c28c1abc8d34d089636f80a720e1540ab2a486818b744aba7d3f0beec19bfa5',
    'data.big': '5ee6404750cf03529ab28cde65599f41d315a0d2513f46b32e117d917e4733c0',
}


def wine_z_drive(path):
    if sys.platform != 'win32' or path.anchor.upper() != 'Z:\\':
        return False
    import ctypes
    return hasattr(ctypes.windll.ntdll, 'wine_get_version')


def check_path(path):
    wine_z = wine_z_drive(path)
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        reparse = getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        # Wine 11 reports the Unix filesystem root itself as a mount point.
        if (wine_z and part.parent == part and reparse and stat.S_ISDIR(info.st_mode)
                and getattr(info, 'st_reparse_tag', 0) in (0, 0xA0000003)
                and part.samefile('\\\\?\\unix\\')):
            continue
        # Older Wine can follow a Unix symlink even in lstat().
        if stat.S_ISLNK(info.st_mode) or reparse or (wine_z and part.resolve(strict=True) != part):
            raise ValueError(f'Choose a real local path, not a link or junction: {part}')


def digest(path, on_chunk=None):
    check_path(path)
    if not path.is_file():
        raise ValueError(f'Missing file: {path}')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
            if on_chunk:
                on_chunk(len(chunk))
    return h.hexdigest()


def base_hashes(game, progress=None):
    expected = json.loads(PAYLOAD.read_bytes().split(b'\n', 1)[0])['exes']
    hashes = {}
    files = {ORIGINAL: tuple(expected), **BASE}
    if progress:
        total = done = 0
        percent = -1
        for name in files:
            path = game / name
            check_path(path)
            if not path.is_file():
                raise ValueError(f'Missing file: {path}')
            total += path.stat().st_size

        def advance(count):
            nonlocal done, percent
            done += count
            current = min(100, done * 100 // max(1, total))
            if current != percent:
                percent = current
                progress(current)

    for name, wanted in files.items():
        actual = digest(game / name, advance if progress else None)
        allowed = wanted if isinstance(wanted, tuple) else (wanted,)
        if actual not in allowed:
            if name == MAPS:
                ids = ' or '.join(h[:8].upper() for h in allowed)
                raise ValueError(f'Unsupported Patch 2.22 maps: {game / name}\n'
                                 f'Found SHA-256: {actual}\nBoth players need the same map set ({ids}).')
            raise ValueError(f'Unsupported BFME 1 Patch 2.22 build: {game / name}\n'
                             f'Expected SHA-256: {" or ".join(allowed)}\nFound: {actual}\n'
                             'If your game was updated, get the newest Pro AI Launcher.')
        hashes[name] = actual
    return hashes


def fingerprint(base, exe, mod):
    files = {**base, PATCHED: exe, MOD: mod}
    manifest = ''.join(f'{k}:{v}\n' for k, v in sorted(files.items()))
    return hashlib.sha256(manifest.encode('ascii')).hexdigest()[:16].upper()


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    game = Path(sys.argv[1]).absolute()
    mod = Path(sys.argv[2]).absolute() if len(sys.argv) == 3 else ROOT / 'build' / MOD
    try:
        base = base_hashes(game)
        code = fingerprint(base, digest(game / PATCHED), digest(mod))
        print(f'BFME 1 Patch 2.22 | Maps: {base[MAPS][:8].upper()} | Pro AI match code: {code}')
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
