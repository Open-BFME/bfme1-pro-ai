"""Win32 dialog for the private 32-bit Windows runtime bundled with Pro AI."""
import ctypes as c
import os
from pathlib import Path
import struct
from threading import Thread

from launcher import Launcher, ORIGINAL, version

user = c.windll.user32
kernel = c.windll.kernel32
HOME = Path(os.environ['LOCALAPPDATA']) / 'BFME1-ProAI'
TITLE = 'BFME 1 - Pro AI Launcher'
BROWSE, SETUP, TOGGLE, PLAY, REMOVE, FOLDER, STATUS = range(100, 107)
INIT, COMMAND, DONE = 0x110, 0x111, 0x8001


def choose(hwnd):
    class OpenFile(c.Structure):
        _fields_ = [(key, c.c_uint) for key in 'size owner instance filter custom capacity index file length'.split()] + [
            ('file_title', c.c_void_p), ('max_title', c.c_uint), ('dir', c.c_wchar_p),
            ('title', c.c_wchar_p), ('flags', c.c_uint), ('unused', c.c_byte * 32)]
    path = c.create_unicode_buffer(1024)
    pattern = c.create_unicode_buffer('BFME 1 (lotrbfme.exe)\0lotrbfme.exe\0')
    drive = Path.home().anchor
    game = Path(drive) / 'BFME1'
    initial = str(game) if (game / ORIGINAL).is_file() else drive
    dialog = OpenFile(owner=hwnd, dir=initial, filter=c.addressof(pattern), file=c.addressof(path),
                      length=len(path), title='Select the original lotrbfme.exe (Patch 2.22)',
                      flags=0x1000 | 0x800 | 0x8 | 0x4 | 0x100000)  # no link resolution or cwd change
    dialog.size = c.sizeof(dialog)
    if c.windll.comdlg32.GetOpenFileNameW(c.byref(dialog)):
        selected = Path(path.value)
        if selected.name.lower() != ORIGINAL:
            raise ValueError('Select the original lotrbfme.exe, not a shortcut or a copy.')
        return selected.parent
    error = c.windll.comdlg32.CommDlgExtendedError()
    if error:
        raise ValueError(f'Cannot open the file picker (Windows dialog error {error}).')


def template():
    # A native dialog uses system-scaled dialog units and handles keyboard navigation.
    controls = [
        (0x82, 0, 12, 11, 308, 12, -1, 'BFME 1    |    Patch 2.22    |    Pro AI v' + version()),
        (0x81, 0x10880, 12, 30, 235, 15, FOLDER, ''),
        (0x80, 0x10000, 252, 29, 66, 17, BROWSE, '&Browse...'),
        (0x82, 0, 12, 57, 306, 15, STATUS, ''),
        (0x80, 0x10000, 12, 78, 95, 21, TOGGLE, ''),
        (0x80, 0x10000, 116, 78, 98, 21, SETUP, 'Rebuild / &Update'),
        (0x80, 0x10000, 223, 78, 95, 21, PLAY, ''),
        (0x82, 0, 12, 111, 306, 24, -1, 'Different Maps IDs? Use the same 2.22 patch files before playing.\nNot for ranked play. Matching codes cannot guarantee sync.'),
        (0x80, 0x10000, 12, 161, 95, 17, REMOVE, '&Remove Pro AI'),
        (0x82, 0, 12, 141, 306, 12, -1, 'ON / OFF only affects Play here. Your usual shortcut stays unchanged.'),
        (0x80, 0x10001, 223, 161, 95, 17, 2, '&Close'),
    ]
    def text(s):
        return (s + '\0').encode('utf-16le')
    buf = struct.pack('<IIH4hHH', 0x80c808c0, 0, len(controls), 0, 0, 330, 190, 0, 0)
    buf += text(TITLE) + struct.pack('<H', 10) + text('Segoe UI')
    for cls, style, x, y, w, h, ident, label in controls:
        buf += b'\0' * (-len(buf) % 4)
        buf += struct.pack('<II5hHH', 0x50000000 | style, 0, x, y, w, h, ident, 0xffff, cls)
        buf += text(label) + b'\0\0'
    return buf


class Window:
    busy = False
    code = None
    error = None

    def refresh(self):
        app = self.app = Launcher(HOME)
        def button(ident, enabled, title=None):
            user.EnableWindow(user.GetDlgItem(self.hwnd, ident), not self.busy and bool(enabled))
            if title:
                user.SetDlgItemTextW(self.hwnd, ident, title)
        button(2, True)
        button(BROWSE, not app.files)
        button(SETUP, app.files)
        button(TOGGLE, app.game, 'Turn Pro AI O&FF' if app.enabled else 'Turn Pro AI O&N')
        button(PLAY, app.game and (not app.enabled or self.code), '&Play Pro AI' if app.enabled else '&Play original')
        button(REMOVE, app.files)
        user.SetDlgItemTextW(self.hwnd, FOLDER, str(app.game) if app.game else 'Browse to the original lotrbfme.exe')
        if self.code:
            status = f'Pro AI ON   |   Maps: {self.map_id}   |   Match code: {self.code}'
        elif app.enabled:
            status = 'Pro AI unavailable. Check the files or choose Rebuild / Update.'
        else:
            status = 'Pro AI OFF     |     ' + ('Play starts the original game.' if app.files else 'Turn ON to build from your game files.')
        user.SetDlgItemTextW(self.hwnd, STATUS, status)

    def run(self, action, folder):
        app = self.app
        try:
            if action == BROWSE:
                app.select(folder)
            elif action == SETUP:
                self.code = app.install()
            elif action == TOGGLE:
                self.code = app.toggle(not app.enabled)
            elif action == REMOVE:
                app.remove()
                self.code = None
            elif action == PLAY:
                app.play(self.code)
            else:
                self.code = app.code() if app.enabled else None
            if self.code:
                self.map_id = app.map_id
        except (Exception, SystemExit) as exc:
            self.code = None
            self.error = str(exc)
            if isinstance(exc, PermissionError):
                self.error += '\nClose the game. Use a writable game folder outside protected locations.'
        user.PostMessageW(self.hwnd, DONE, 0, 0)

    def dispatch(self, hwnd, message, wp, lp):
        try:
            if message == DONE:
                self.busy = False
                self.refresh()
                if self.error:
                    user.MessageBoxW(hwnd, self.error, TITLE, 0x10)
                    self.error = None
                return 1
            if message not in (INIT, COMMAND) or self.busy:
                return 0
            self.hwnd = hwnd
            action = 0 if message == INIT else wp
            if action == 2:
                user.EndDialog(hwnd, 0)
                return 1
            if action not in (0, BROWSE, SETUP, TOGGLE, PLAY, REMOVE):
                return 0
            folder = choose(hwnd) if action == BROWSE else None
            if action == BROWSE and not folder:
                return 1
            if action == REMOVE and user.MessageBoxW(hwnd, 'Remove the two generated files and switch OFF?', TITLE, 0x24) != 6:
                return 1
            self.busy = True
            self.refresh()
            if action == TOGGLE and not self.app.files:
                action = SETUP
            label = 'Building from your game files. This can take a minute...' if action == SETUP else 'Checking files...'
            user.SetDlgItemTextW(hwnd, STATUS, label)
            Thread(target=self.run, args=(action, folder)).start()
            return 1
        except Exception as exc:
            user.MessageBoxW(hwnd, str(exc), TITLE, 0x10)
            if self.busy:
                user.EndDialog(hwnd, 1)
            return 1


if __name__ == '__main__':
    if not kernel.SetDefaultDllDirectories(0xA00):  # Only the private runtime and System32.
        raise c.WinError()
    lock = kernel.CreateMutexW(None, False, 'Local\\BFME1-ProAI')
    if not lock or kernel.GetLastError() == 183:
        user.MessageBoxW(None, 'Cannot open another launcher. Close Pro AI and try again.', TITLE, 0x30)
    else:
        callback = c.WINFUNCTYPE(c.c_int, *([c.c_int] * 4))(Window().dispatch)
        if user.DialogBoxIndirectParamW(None, template(), None, callback, 0) == -1:
            raise c.WinError()
