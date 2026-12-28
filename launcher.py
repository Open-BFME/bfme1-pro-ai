"""Local, single-game install. Track the generated pair and the launcher shortcut by identity and hash."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile

from compatibility import (MAPS, MOD, ORIGINAL, PATCHED, PAYLOAD, ROOT, base_hashes,
                           check_path, digest, fingerprint)
from native import patch

LINK = 'BFME 1 Pro AI.lnk'
TEMPLATE = ROOT / 'template.lnk'
DEFAULT_GAME = Path(r'C:\BFME1')


def registered_game():
    import winreg
    key = r'SOFTWARE\Electronic Arts\EA Games\The Battle for Middle-earth'
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as handle:
            value, kind = winreg.QueryValueEx(handle, 'InstallPath')
    except FileNotFoundError:
        return None
    if kind == winreg.REG_SZ and value and value == value.strip():
        path = PureWindowsPath(value)
        if (path.is_absolute() and len(path.drive) == 2 and '..' not in path.parts and
                not any(ch in value[2:] for ch in '<>:"|?*\0')):
            return Path(value)
    raise ValueError('Invalid BFME InstallPath in the Windows registry. Select the game with Browse.')


def sources():
    yield from ('big.py', 'build.py', 'core.py', 'extract.py', 'mapedit.py',
                'mapscript.py', 'pro-ai.txt', 'native/patch.py', 'native/matchups.py', 'native/general/sorts.h', 'native/payload.bin')
    for line in (ROOT / 'pro-ai.txt').read_text('utf-8').splitlines():
        name = line.partition('#')[0].strip().partition(':')[0]
        if name:
            if not name.isidentifier():
                raise ValueError(f'Invalid feature: {name}')
            yield f'features/{name}.py'


def version():
    h = hashlib.sha256()
    for name in sources():
        data = (ROOT / name).read_bytes()
        if name != 'native/payload.bin':
            data = data.replace(b'\r\n', b'\n')
        h.update(name.encode() + b'\0' + hashlib.sha256(data).digest())
    return h.hexdigest()[:12].upper()


def made_for(base):
    return f'{version()}-{base[ORIGINAL][:8].upper()}'      # the patched exe holds the original it was made from


def generate(game, work):
    # extract.py and build.py clean their own output folders; never run them in a checkout.
    for name in sources():
        dest = work / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    script = "import sys; sys.path.insert(0,'.'); import extract, build; build.main(['pro','@pro-ai.txt'])"
    result = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', '-c', script, str(game)],
                            cwd=work, capture_output=True, encoding='utf-8', timeout=180)
    if result.returncode:
        raise ValueError(f'Could not build Pro AI ({result.returncode}):\n{result.stderr[-1200:]}')
    exe = patch.apply((game / ORIGINAL).read_bytes(), PAYLOAD.read_bytes(), patch.table(work / 'game/data/ini'))
    return exe, (work / 'build' / MOD).read_bytes()


def identity(path):
    info = path.lstat()
    if info.st_nlink != 1:
        raise ValueError(f'Refusing a linked file: {path}')
    return [info.st_dev, info.st_ino, digest(path)]


def validate_location(game, home):
    if not game.is_absolute() or game.drive.startswith('\\\\'):
        raise ValueError('Choose a local game folder.')
    if game in ROOT.parents or game == ROOT or game in home.parents or game == home:
        raise ValueError('Keep the launcher and its settings outside the game folder.')


class Launcher:
    def __init__(self, home, helper, progress=None):
        self.home = home
        self.helper = helper
        self.progress = progress
        self.link = None
        self.settings = home / 'launcher.json'
        self.game = None
        self.enabled = False
        self.build = None
        self.files = {}
        check_path(self.settings)
        if self.settings.exists():
            data = json.loads(self.settings.read_text('utf-8'))
            self.game = Path(data['game'])
            validate_location(self.game, home)
            if data['format'] != 'bfme1-proai-1':
                raise ValueError(f'Invalid launcher settings: {self.settings}')
            self.enabled, self.build, self.files = data['enabled'], data['build'], data['files']
            self.link = data.get('shortcut')
            if type(self.enabled) is not bool or self.files.keys() not in (set(), {PATCHED, MOD}):
                raise ValueError(f'Invalid launcher settings: {self.settings}')

            # Earlier releases had no shortcut. Their files can be enabled without rebuilding.
            if self.link is None:
                self.enabled = False
            elif not self.enabled or not self.files or not Path(self.link['helper']).is_absolute():
                raise ValueError(f'Invalid shortcut receipt: {self.settings}')

    def check_game(self, game, start=0, end=100):
        def report(percent):
            self.progress('Checking game files', start + percent * (end - start) // 100)
        return base_hashes(game, report if self.progress else None)

    def save(self):
        check_path(self.settings)
        self.home.mkdir(exist_ok=True)
        data = dict(format='bfme1-proai-1', game=str(self.game), enabled=self.enabled,
                    build=self.build, files=self.files, shortcut=self.link)
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            saved = Path(tmp) / 'launcher.json'
            saved.write_text(json.dumps(data), 'utf-8')
            saved.replace(self.settings)

    def detect(self):
        if self.game:
            self.check_game(self.game)
            return
        registered = registered_game()
        if registered != DEFAULT_GAME:
            check_path(DEFAULT_GAME)
            if DEFAULT_GAME.exists():
                if registered is not None:
                    return 'Two possible game folders. Use Browse to choose your installation.'
                self.select(DEFAULT_GAME)
                return
        if registered is None:
            return 'BFME not found. Browse to your original lotrbfme.exe.'
        self.select(registered)

    def select(self, game):
        game = game.absolute()
        if self.files:
            raise ValueError('Remove Pro AI from the selected game before changing folders.')
        validate_location(game, self.home)
        self.check_game(game)
        self.game = game
        self.enabled = False
        self.save()

    def outputs(self):
        return (self.game / PATCHED, self.home / MOD)

    def owned(self):
        present = {}
        for path in self.outputs():
            check_path(path)
            if path.exists():
                if path.name not in self.files or identity(path) != self.files[path.name]:
                    raise ValueError(f'Not a file this launcher created, or it has changed:\n{path}\n'
                                     'Move it aside yourself before retrying.')
                present[path.name] = path
        return present

    def shortcut(self):
        helper = Path(self.link['helper']) if self.link else self.helper
        if not helper.is_absolute() or helper.drive.startswith('\\\\') or '..' in helper.parts:
            raise ValueError('Keep Pro AI Launcher in a local folder.')
        path = helper.with_name(LINK)
        if self.game in path.parents:
            raise ValueError('Move Pro AI Launcher outside the game folder.')
        check_path(path)
        if path.exists() and (not self.link or identity(path) != self.link['identity']):
            raise ValueError(f'Not an owned shortcut or it has changed. Move it aside before retrying:\n{path}')
        return path

    def remove(self):
        owned = self.owned()
        if self.enabled:
            self.toggle(False)
        for path in owned.values():
            path.unlink()
        self.files = {}
        self.build = None
        self.enabled = False
        self.save()

    def install(self):
        self.shortcut()
        self.check_game(self.game, 0, 30)
        self.owned()
        if self.progress:
            self.progress('Building Pro AI from your files. This can take a minute', 35)
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            pair = generate(self.game, Path(tmp))
        base = self.check_game(self.game, 65, 95)
        if self.progress:
            self.progress('Saving Pro AI files', 96)
        self.remove()
        created = []
        try:
            for path, content in zip(self.outputs(), pair):
                with path.open('xb') as f:
                    created.append(path)
                    f.write(content)
                self.files[path.name] = identity(path)
                if self.files[path.name][2] != hashlib.sha256(content).hexdigest():
                    raise ValueError(f'File changed during setup: {path}')
            self.build = made_for(base)
            self.save()
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return self.enable(self.match_code(base))

    def match_code(self, base):
        self.map_id = base[MAPS][:8].upper()
        return fingerprint(base, self.files[PATCHED][2], self.files[MOD][2])

    def code(self):
        base = self.check_game(self.game)
        present = self.owned()
        if len(present) != 2:
            raise ValueError('Pro AI files missing. Choose Rebuild / Update to rebuild them.')
        if self.build != made_for(base):
            raise ValueError('Your game or Pro AI has a new version. Choose Rebuild / Update, then compare match codes.')
        return self.match_code(base)

    def enable(self, code):
        path = self.shortcut()
        content = TEMPLATE.read_bytes()
        stream = path.open('xb')
        try:
            with stream:
                stream.write(content)
            self.link = dict(helper=str(self.helper), identity=identity(path), code=code)
            if self.link['identity'][2] != hashlib.sha256(content).hexdigest():
                raise ValueError(f'Shortcut changed during creation: {path}')
            self.enabled = True
            self.save()
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return code

    def toggle(self, enabled):
        if enabled:
            return self.enable(self.code())
        if self.link:
            self.shortcut().unlink(missing_ok=True)
        self.link = None
        self.enabled = False
        self.save()

    def active_code(self):
        if not self.enabled:
            raise ValueError('Pro AI is OFF. Open the launcher and turn it ON first.')
        if self.helper != Path(self.link['helper']) or not self.shortcut().is_file():
            raise ValueError('Launcher moved or shortcut missing. Turn OFF and ON to recreate the shortcut.')
        code = self.code()
        if code != self.link['code']:
            raise ValueError('Your maps or game files changed. Turn OFF and ON, then compare match codes.')
        return code

    def play(self):
        self.active_code()
        exe, mod = self.outputs()
        args = [str(exe), '-mod', str(mod)]
        env = {k: v for k, v in os.environ.items() if k.upper() not in ('BFME_BRAIN', 'BFME_BRAINPLAYERS', 'BFME_LOG')}
        return subprocess.Popen(args, cwd=self.game, env=env)
