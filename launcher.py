"""Local, single-game install. Only the two fixed generated names are ever owned."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from compatibility import (MAPS, MOD, ORIGINAL, PATCHED, PAYLOAD, ROOT, base_hashes,
                           check_path, digest, fingerprint)
from native import patch


def sources():
    yield from ('big.py', 'build.py', 'core.py', 'extract.py', 'mapedit.py',
                'mapscript.py', 'pro-ai.txt', 'native/patch.py', 'native/payload.bin')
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


def generate(game, work):
    # extract.py and build.py clean their own output folders; never run them in a checkout.
    for name in sources():
        dest = work / name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    exe = patch.apply((game / ORIGINAL).read_bytes(), PAYLOAD.read_bytes())
    script = "import sys; sys.path.insert(0,'.'); import extract, build; build.main(['pro','@pro-ai.txt'])"
    result = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', '-c', script, str(game)],
                            cwd=work, capture_output=True, encoding='utf-8')
    if result.returncode:
        raise ValueError(f'Could not build Pro AI ({result.returncode}):\n{result.stderr[-1200:]}')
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
    def __init__(self, home):
        self.home = home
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
            if type(self.enabled) is not bool or self.files.keys() not in (set(), {PATCHED, MOD}):
                raise ValueError(f'Invalid launcher settings: {self.settings}')

    def save(self):
        check_path(self.settings)
        self.home.mkdir(exist_ok=True)
        data = dict(format='bfme1-proai-1', game=str(self.game), enabled=self.enabled,
                    build=self.build, files=self.files)
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            saved = Path(tmp) / 'launcher.json'
            saved.write_text(json.dumps(data), 'utf-8')
            saved.replace(self.settings)

    def select(self, game):
        game = game.absolute()
        if self.files:
            raise ValueError('Remove Pro AI from the selected game before changing folders.')
        validate_location(game, self.home)
        base_hashes(game)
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

    def remove(self):
        for path in self.owned().values():
            path.unlink()
        self.files = {}
        self.build = None
        self.enabled = False
        self.save()

    def install(self):
        base_hashes(self.game)
        self.owned()
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            pair = generate(self.game, Path(tmp))
        base = base_hashes(self.game)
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
            self.build = version()
            self.enabled = True
            self.save()
            return self.match_code(base)
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            raise

    def match_code(self, base):
        self.map_id = base[MAPS][:8].upper()
        return fingerprint(base, self.files[PATCHED][2], self.files[MOD][2])

    def code(self):
        base = base_hashes(self.game)
        present = self.owned()
        if len(present) != 2:
            raise ValueError('Pro AI files missing. Choose Rebuild / Update to rebuild them.')
        if self.build != version():
            raise ValueError('Different Pro AI version installed. Choose Rebuild / Update.')
        return self.match_code(base)

    def toggle(self, enabled):
        code = self.code() if enabled else None
        self.enabled = enabled
        self.save()
        return code

    def play(self, displayed_code):
        if self.enabled:
            if self.code() != displayed_code:
                raise ValueError('Your maps or game files changed. Reopen Pro AI and compare match codes again.')
            exe, mod = self.outputs()
            args = [str(exe), '-mod', str(mod)]
        else:
            base_hashes(self.game)
            args = [str(self.game / ORIGINAL)]
        env = {k: v for k, v in os.environ.items() if k.upper() not in ('BFME_BRAIN', 'BFME_BRAINPLAYERS', 'BFME_LOG')}
        return subprocess.Popen(args, cwd=self.game, env=env)
