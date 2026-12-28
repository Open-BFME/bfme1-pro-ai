"""Offline: python3 -m unittest bench.test_launcher (no game or Wine required)."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import big
import compatibility as compat
from launcher import Launcher, LINK, MOD, ORIGINAL, PATCHED, registered_game, version
import package_windows


class WineDriveTest(unittest.TestCase):
    def test_only_wine_z_mount_at_unix_root_is_allowed(self):
        root = PureWindowsPath('Z:/')
        shortcut = root / 'Downloads' / LINK
        mount = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
                                st_reparse_tag=0xA0000003)
        directory = SimpleNamespace(st_mode=stat.S_IFDIR)
        entries = {root: mount}

        class WindowsPath(PureWindowsPath):
            def lstat(self):
                return entries.get(self, directory)

            def resolve(self, *, strict):
                return self

        wine = MagicMock()
        with patch('sys.platform', 'win32'), patch('ctypes.windll', wine, create=True), \
                patch.object(WindowsPath, 'samefile', return_value=True, create=True) as same:
            compat.check_path(WindowsPath(shortcut))
            same.assert_called_once_with('\\\\?\\unix\\')
            for part in (shortcut.parent, shortcut, root / ORIGINAL, root / MOD):
                entries[part] = mount
                with self.assertRaisesRegex(ValueError, 'link or junction'):
                    compat.check_path(WindowsPath(part))
                del entries[part]
            with patch.object(mount, 'st_reparse_tag', 0xA000000C):
                with self.assertRaises(ValueError):
                    compat.check_path(WindowsPath(shortcut))
            same.return_value = False
            with self.assertRaises(ValueError):
                compat.check_path(WindowsPath(shortcut))
            same.return_value = True
            entries[PureWindowsPath('C:/')] = mount
            with self.assertRaises(ValueError):
                compat.check_path(WindowsPath('C:/Downloads'))
            del wine.ntdll.wine_get_version
            with self.assertRaises(ValueError):
                compat.check_path(WindowsPath(shortcut))


class MapsTest(unittest.TestCase):
    def test_known_map_sets_use_distinct_actual_digests_and_unknown_is_refused(self):
        maps = compat.BASE[compat.MAPS]
        self.assertEqual(len(maps), 2)
        expected = json.loads(compat.PAYLOAD.read_bytes().split(b'\n', 1)[0])['exes']
        self.assertEqual(len(expected), 2)
        codes = set()
        for exe, value in ((exe, value) for exe in expected for value in (*maps, '0' * 64)):
            files = {**compat.BASE, ORIGINAL: exe, compat.MAPS: value}
            with patch.object(compat, 'digest', side_effect=lambda p, callback: files[p.name]):
                if value not in maps:
                    with self.assertRaisesRegex(ValueError, 'Unsupported Patch 2.22 maps'):
                        compat.base_hashes(Path('.'))
                else:
                    actual = compat.base_hashes(Path('.'))
                    self.assertEqual(actual[compat.MAPS], value)
                    codes.add(compat.fingerprint(actual, 'exe', 'mod'))
        self.assertEqual(len(codes), 4)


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
        payload.write_text(json.dumps({'exes': {hashes.pop(ORIGINAL): True, hashlib.sha256(b'updated').hexdigest(): False}}))
        self.helper = root / 'Pro-AI-Windows.exe'
        self.link = root / LINK
        template = root / 'template.lnk'
        template.write_bytes(b'shell link')
        for mock in (patch('launcher.TEMPLATE', template), patch.object(compat, 'PAYLOAD', payload), patch.object(compat, 'BASE', hashes),
                     patch('launcher.generate', return_value=(b'patched game', b'mod'))):
            mock.start()
            self.addCleanup(mock.stop)
        self.app = Launcher(self.home, self.helper)
        self.app.select(self.game)
        self.exe, self.mod = self.app.outputs()

    def tearDown(self):
        for name, data in self.base.items():
            self.assertEqual((self.game / name).read_bytes(), data)

    @patch('launcher.subprocess.Popen')
    def test_select_setup_repeat_toggle_and_remove(self, start):
        self.assertFalse(Launcher(self.home, self.helper).enabled)
        code = self.app.install()
        self.assertEqual(self.app.install(), code)
        app = Launcher(self.home, self.helper)
        self.assertEqual(app.game, self.game)
        self.assertEqual(code, app.code())
        with patch.dict(os.environ, BFME_BRAIN='0', BFME_BRAINPLAYERS='3', BFME_LOG='file'):
            app.play()
        self.assertEqual(start.call_args.args[0], [str(self.exe), '-mod', str(self.mod)])
        self.assertEqual(start.call_args.kwargs['cwd'], self.game)
        self.assertNotIn('BFME_BRAIN', start.call_args.kwargs['env'])
        app.toggle(False)
        self.assertFalse(self.link.exists())
        with self.assertRaisesRegex(ValueError, 'OFF'):
            Launcher(self.home, self.helper).play()
        start.assert_called_once()
        self.assertEqual(app.toggle(True), code)
        start.assert_called_once()
        self.assertEqual(self.link.read_bytes(), b'shell link')
        with self.assertRaisesRegex(ValueError, 'Remove'):
            app.select(self.game)
        extra = self.home / 'unrelated'
        extra.touch()
        app.remove()
        self.assertTrue(extra.exists())
        self.assertFalse(self.link.exists())
        self.assertFalse(any(p.exists() for p in app.outputs()))
        self.assertFalse(Launcher(self.home, self.helper).enabled)

    @patch('launcher.subprocess.Popen')
    def test_bad_selection_and_stale_base_block_launch(self, start):
        with self.assertRaisesRegex(ValueError, 'Missing file'):
            self.app.select(self.home / 'not a game')
        self.app.install()
        for name in (ORIGINAL, '_patch222.big', '_patch222maps.big'):
            path = self.game / name
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, name):
                self.app.play()
            self.app.toggle(False)
            with self.assertRaisesRegex(ValueError, 'OFF'):
                self.app.play()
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
                    self.app.play()
                self.assertEqual(self.app.map_id, other[:8].upper())
        finally:
            path.write_bytes(self.base[compat.MAPS])
        start.assert_not_called()

    @patch('launcher.subprocess.Popen')
    def test_game_updated_to_the_other_known_exe_asks_for_a_rebuild(self, start):
        code = self.app.install()
        path = self.game / ORIGINAL
        path.write_bytes(b'updated')
        try:
            for action in (self.app.play, self.app.active_code, self.app.code):
                with self.assertRaisesRegex(ValueError, 'Choose Rebuild / Update'):
                    action()
            app = Launcher(self.home, self.helper)
            self.assertNotEqual(app.install(), code)
            app.play()
            start.assert_called_once()
        finally:
            path.write_bytes(self.base[ORIGINAL])

    @patch('launcher.registered_game')
    def test_detect_registry_default_and_saved_selection(self, registered):
        first = self.home.parent / 'first'
        for reg, default in [(self.game, self.game), (None, self.game), (self.game, first / 'absent')]:
            registered.return_value = reg
            with patch('launcher.DEFAULT_GAME', default):
                app = Launcher(first, self.helper)
                app.detect()
                self.assertEqual(app.game, self.game)
                self.assertFalse(app.enabled)
                self.assertFalse(self.link.exists())
                self.assertFalse(self.exe.exists())
                app.settings.unlink()
        registered.reset_mock()
        self.app.detect()
        registered.assert_not_called()

    @patch('launcher.registered_game')
    def test_detect_ambiguous_missing_unsupported_and_stale(self, registered):
        app = Launcher(self.home.parent / 'first', self.helper)
        absent = self.home / 'missing'
        registered.return_value = None
        with patch('launcher.DEFAULT_GAME', absent):
            self.assertIn('not found', app.detect())
        with patch('launcher.DEFAULT_GAME', self.game):
            registered.return_value = absent
            self.assertIn('Two possible', app.detect())
        with patch('launcher.DEFAULT_GAME', absent):
            with self.assertRaisesRegex(ValueError, 'Missing file'):
                app.detect()
            bad = self.home / ORIGINAL
            bad.write_bytes(b'invalid')
            registered.return_value = self.home
            with self.assertRaisesRegex(ValueError, 'Unsupported'):
                app.detect()
        self.assertFalse(app.settings.exists())

    def test_registry_32bit_and_invalid_values(self):
        reg = MagicMock(REG_SZ=1, KEY_READ=4, KEY_WOW64_32KEY=8)
        with patch.dict('sys.modules', winreg=reg):
            reg.QueryValueEx.return_value = ('C:\\BFME1\\', 1)
            self.assertEqual(registered_game(), Path('C:\\BFME1\\'))
            self.assertEqual(reg.OpenKey.call_args.args[-1], 12)
            for value in ('', 'relative', r'C:\..\path', r'\\server\game', 'C:relative', '"C:\\game"'):
                reg.QueryValueEx.return_value = (value, 1)
                with self.assertRaisesRegex(ValueError, 'Invalid'):
                    registered_game()

    @patch('launcher.subprocess.Popen')
    def test_existing_install_without_shortcut_and_missing_or_changed_shortcut(self, start):
        code = self.app.install()
        self.link.unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.app.play()
        data = json.loads(self.app.settings.read_text())
        del data['shortcut']
        data['enabled'] = False
        self.app.settings.write_text(json.dumps(data))
        app = Launcher(self.home, self.helper)
        self.assertFalse(app.enabled)
        self.assertEqual(app.toggle(True), code)
        self.link.write_bytes(b'foreign')
        for action in (app.play, app.remove, app.install):
            with self.assertRaisesRegex(ValueError, 'owned shortcut'):
                action()
        self.assertEqual(self.link.read_bytes(), b'foreign')
        self.assertTrue(self.exe.exists())
        start.assert_not_called()

    def test_shortcut_collision_and_links(self):
        self.link.touch()
        with self.assertRaisesRegex(ValueError, 'owned shortcut'):
            self.app.install()
        self.link.unlink()
        self.link.symlink_to(self.game / ORIGINAL)
        with self.assertRaisesRegex(ValueError, 'link'):
            self.app.install()
        self.assertFalse(self.exe.exists())

    def test_progress_is_monotonic_and_reaches_the_build_stage(self):
        events = []
        app = Launcher(self.home, self.helper, lambda label, percent: events.append((label, percent)))
        app.install()
        self.assertTrue(any(label.startswith('Building') for label, _ in events))
        amounts = [percent for _, percent in events]
        self.assertEqual(amounts, sorted(amounts))
        self.assertTrue(any(0 < percent < 30 for percent in amounts))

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
        self.assertFalse(Launcher(self.home, self.helper).enabled)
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
