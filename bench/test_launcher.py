"""Offline: python3 -m unittest bench.test_launcher (no game or Wine required)."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import big
import compatibility as compat
from launcher import Launcher, MOD, ORIGINAL, PATCHED, version
import package_windows


class MapsTest(unittest.TestCase):
    def test_known_map_sets_use_distinct_actual_digests_and_unknown_is_refused(self):
        maps = compat.BASE[compat.MAPS]
        self.assertEqual(len(maps), 2)
        expected = json.loads(compat.PAYLOAD.read_bytes().split(b'\n', 1)[0])['exe']
        codes = set()
        for value in (*maps, '0' * 64):
            files = {**compat.BASE, ORIGINAL: expected, compat.MAPS: value}
            with patch.object(compat, 'digest', side_effect=lambda p: files[p.name]):
                if value not in maps:
                    with self.assertRaisesRegex(ValueError, 'Unsupported Patch 2.22 maps'):
                        compat.base_hashes(Path('.'))
                else:
                    actual = compat.base_hashes(Path('.'))
                    self.assertEqual(actual[compat.MAPS], value)
                    codes.add(compat.fingerprint(actual, 'exe', 'mod'))
        self.assertEqual(len(codes), 2)


class LauncherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.game, self.home = root / 'Game & friends', root / 'Local Data'
        self.game.mkdir()
        self.base = {name: name.encode() for name in (ORIGINAL, *compat.BASE)}
        for name, data in self.base.items():
            (self.game / name).write_bytes(data)
        hashes = {name: compat.digest(self.game / name) for name in self.base}
        payload = root / 'payload.bin'
        payload.write_text(json.dumps({'exe': hashes.pop(ORIGINAL)}))
        for mock in (patch.object(compat, 'PAYLOAD', payload), patch.object(compat, 'BASE', hashes),
                     patch('launcher.generate', return_value=(b'patched game', b'mod'))):
            mock.start()
            self.addCleanup(mock.stop)
        self.app = Launcher(self.home)
        self.app.select(self.game)
        self.exe, self.mod = self.app.outputs()

    def tearDown(self):
        for name, data in self.base.items():
            self.assertEqual((self.game / name).read_bytes(), data)

    @patch('launcher.subprocess.Popen')
    def test_select_setup_repeat_toggle_and_remove(self, start):
        self.assertFalse(Launcher(self.home).enabled)
        code = self.app.install()
        self.assertEqual(self.app.install(), code)
        app = Launcher(self.home)
        self.assertEqual(app.game, self.game)
        self.assertEqual(code, app.code())
        with patch.dict(os.environ, BFME_BRAIN='0', BFME_BRAINPLAYERS='3', BFME_LOG='file'):
            app.play(code)
        self.assertEqual(start.call_args.args[0], [str(self.exe), '-mod', str(self.mod)])
        self.assertEqual(start.call_args.kwargs['cwd'], self.game)
        self.assertNotIn('BFME_BRAIN', start.call_args.kwargs['env'])
        app.toggle(False)
        Launcher(self.home).play(None)
        self.assertEqual(start.call_args.args[0], [str(self.game / ORIGINAL)])
        self.assertEqual(start.call_args.kwargs['cwd'], self.game)
        self.assertEqual(app.toggle(True), code)
        with self.assertRaisesRegex(ValueError, 'Remove'):
            app.select(self.game)
        extra = self.home / 'unrelated'
        extra.touch()
        app.remove()
        self.assertTrue(extra.exists())
        self.assertFalse(any(p.exists() for p in app.outputs()))
        self.assertFalse(Launcher(self.home).enabled)

    @patch('launcher.subprocess.Popen')
    def test_bad_selection_and_stale_base_block_both_modes(self, start):
        with self.assertRaisesRegex(ValueError, 'Missing file'):
            self.app.select(self.home / 'not a game')
        self.app.install()
        for name in (ORIGINAL, '_patch222.big', '_patch222maps.big'):
            path = self.game / name
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, name):
                self.app.play(None)
            self.app.toggle(False)
            with self.assertRaisesRegex(ValueError, name):
                self.app.play(None)
            with self.assertRaisesRegex(ValueError, name):
                self.app.install()
            path.write_bytes(self.base[name])
            self.app.toggle(True)
        start.assert_not_called()

    @patch('launcher.subprocess.Popen')
    def test_changed_supported_maps_must_be_compared_again(self, start):
        code = self.app.install()
        path = self.game / compat.MAPS
        path.write_bytes(b'other supported maps')
        try:
            other = compat.digest(path)
            with patch.dict(compat.BASE, {compat.MAPS: (compat.BASE[compat.MAPS], other)}):
                with self.assertRaisesRegex(ValueError, 'compare match codes'):
                    self.app.play(code)
                self.assertEqual(self.app.map_id, other[:8].upper())
        finally:
            path.write_bytes(self.base[compat.MAPS])
        start.assert_not_called()

    def test_missing_exe_sync_and_build_update(self):
        code = self.app.install()
        self.exe.unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.app.code()
        self.assertEqual(self.app.install(), code)
        with patch('launcher.version', return_value='new'), patch('launcher.generate', return_value=(b'next', b'mod')):
            with self.assertRaisesRegex(ValueError, 'version'):
                self.app.code()
            self.assertNotEqual(self.app.install(), code)
            self.assertEqual(self.exe.read_bytes(), b'next')

    def test_existing_or_changed_file_is_never_overwritten_or_removed(self):
        self.exe.write_bytes(b'foreign')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.app.install()
        self.assertEqual(self.exe.read_bytes(), b'foreign')
        self.exe.unlink()
        self.app.install()
        self.mod.write_bytes(b'foreign')
        for operation in (self.app.install, self.app.remove, self.app.code):
            with self.assertRaisesRegex(ValueError, 'changed'):
                operation()
        self.assertEqual(self.mod.read_bytes(), b'foreign')
        self.assertTrue(self.exe.is_file())

    def test_links_and_identical_replacement(self):
        self.app.install()
        other = self.exe.rename(self.game / 'other.exe')
        self.exe.write_bytes(other.read_bytes())
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.app.remove()
        self.exe.unlink()
        os.link(other, self.exe)
        with self.assertRaisesRegex(ValueError, 'linked'):
            self.app.remove()
        self.exe.unlink()
        self.exe.symlink_to(other)
        with self.assertRaisesRegex(ValueError, 'link'):
            self.app.remove()
        self.assertTrue(other.is_file())
        with self.assertRaisesRegex(ValueError, 'link'):
            compat.check_path(self.exe / 'child')

    def test_failure_cleanup(self):
        original = Path.open
        def fail(path, mode='r', *args, **kwargs):
            if path == self.mod and mode == 'xb':
                raise PermissionError('protected')
            return original(path, mode, *args, **kwargs)
        with patch.object(Path, 'open', fail), self.assertRaisesRegex(PermissionError, 'protected'):
            self.app.install()
        self.assertFalse(self.exe.exists())
        self.assertFalse(Launcher(self.home).enabled)
        self.assertEqual(list(self.home.iterdir()), [self.app.settings])

    def test_archive_order_and_fingerprint(self):
        root = self.home / 'test'
        root.mkdir()
        for name in ('a', 'B'):
            (root / name).touch()
        big.pack(root, self.mod)
        self.assertEqual([n for n, _ in big.entries(self.mod)], ['b', 'a'])
        base = compat.base_hashes(self.game)
        code = compat.fingerprint(base, 'exe', 'mod')
        self.assertEqual(compat.fingerprint(dict(reversed(list(base.items()))), 'exe', 'mod'), code)
        self.assertNotEqual(compat.fingerprint(base, 'exe', 'other'), code)
        self.assertNotEqual(compat.fingerprint({**base, 'maps.big': 'new'}, 'exe', 'mod'), code)
        self.assertEqual(len(version()), 12)

    def test_refuse_unverified_runtime(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            package_windows.package(self.game / ORIGINAL, self.home / 'Pro-AI-Windows.exe')
        self.assertFalse((self.home / 'Pro-AI-Windows.exe').exists())
