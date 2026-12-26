"""Win32 dialog for the private 32-bit Windows runtime bundled with Pro AI."""
import ctypes as c
from contextlib import contextmanager
import os
from pathlib import Path
import struct
import sys
from threading import Thread

from launcher import DEFAULT_GAME, Launcher, ORIGINAL, version

user = c.windll.user32
kernel = c.windll.kernel32
HOME = Path(os.environ['LOCALAPPDATA']) / 'BFME1-ProAI'
TITLE = 'BFME 1 - Pro AI Launcher'
BROWSE, SETUP, TOGGLE, PROGRESS, REMOVE, FOLDER, STATUS, HEADER = range(100, 108)
INIT, COMMAND, CLOSE, DONE, UPDATE = 0x110, 0x111, 0x10, 0x8001, 0x8002
HELPER = Path(sys.argv[1])


def choose(hwnd):
    class OpenFile(c.Structure):
        _fields_ = [(key, c.c_uint) for key in 'size owner instance filter custom capacity index file length'.split()] + [
            ('file_title', c.c_void_p), ('max_title', c.c_uint), ('dir', c.c_wchar_p),
            ('title', c.c_wchar_p), ('flags', c.c_uint), ('unused', c.c_byte * 32)]
    path = c.create_unicode_buffer(1024)
    pattern = c.create_unicode_buffer('BFME 1 (lotrbfme.exe)\0lotrbfme.exe\0')
    initial = DEFAULT_GAME.anchor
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
        (0x82, 0, 12, 11, 308, 12, HEADER, 'BFME 1    |    Patch 2.22'),
        (0x81, 0x10880, 12, 30, 235, 15, FOLDER, 'Looking for BFME 1...'),
        (0x80, 0x10000, 252, 29, 66, 17, BROWSE, '&Browse...'),
        (0x82, 0, 12, 57, 306, 15, STATUS, ''),
        ('msctls_progress32', 1, 12, 73, 306, 7, PROGRESS, ''),
        (0x80, 0x10000, 12, 88, 306, 24, TOGGLE, 'Turn Pro AI O&N'),
        (0x82, 0, 12, 123, 306, 14, -1, 'Open BFME 1 Pro AI normally.'),
        (0x80, 0x10000, 12, 146, 95, 17, REMOVE, '&Remove Pro AI'),
        (0x80, 0x10000, 116, 146, 98, 17, SETUP, 'Rebuild / &Update'),
        (0x80, 0x10001, 223, 146, 95, 17, 2, '&Close'),
    ]
    def text(s):
        return (s + '\0').encode('utf-16le')
    buf = struct.pack('<IIH4hHH', 0x80c808c0, 0, len(controls), 0, 0, 330, 178, 0, 0)
    buf += text(TITLE) + struct.pack('<H', 10) + text('Segoe UI')
    for cls, style, x, y, w, h, ident, label in controls:
        buf += b'\0' * (-len(buf) % 4)
        buf += struct.pack('<II5h', 0x50000000 | style, 0, x, y, w, h, ident)
        buf += text(cls) if isinstance(cls, str) else struct.pack('<HH', 0xffff, cls)
        buf += text(label) + b'\0\0'
    return buf


@contextmanager
def operation():
    # A shortcut can be opened while the settings window is still on screen.
    handle = kernel.CreateMutexW(None, False, 'Local\\BFME1-ProAI-operation')
    if not handle:
        raise c.WinError()
    try:
        if kernel.GetLastError() == 183:
            raise ValueError('Pro AI is busy. Wait for the current operation to finish and try again.')
        yield
    finally:
        kernel.CloseHandle(handle)


class Window:
    busy = closing = False
    app = error = None
    build = None

    def progress(self, label, percent):
        self.stage = label, percent
        user.PostMessageW(self.hwnd, UPDATE, 0, 0)

    def run(self, action, folder):
        self.error = None
        try:
            with operation():
                if self.build is None:
                    self.build = version()
                app = self.app = Launcher(HOME, HELPER, self.progress)
                code = notice = None
                if action == BROWSE:
                    app.select(folder)
                elif action == REMOVE:
                    app.remove()
                elif action == SETUP or (action == TOGGLE and not app.files):
                    code = app.install()
                elif action == TOGGLE:
                    code = app.toggle(not app.enabled)
                elif app.enabled:
                    code = app.active_code()
                else:
                    notice = app.detect()
                if code:
                    self.status = f'Pro AI ON   |   Maps: {app.map_id}   |   Match code: {code}'
                elif notice:
                    self.status = notice
                else:
                    self.status = 'Pro AI OFF   |   Turn ON to create the shortcut.'
        except (Exception, SystemExit) as exc:
            self.error = str(exc)
            if isinstance(exc, PermissionError):
                self.error += '\nClose BFME and use writable folders for both the launcher and the game.'
            try:
                self.app = Launcher(HOME, HELPER)
            except Exception as settings_error:
                self.app = None
                self.error = f'Cannot load {HOME / "launcher.json"}: {settings_error}'
            self.status = ('Check the files and retry. Remove Pro AI before changing folders.'
                           if self.app and self.app.files else 'Check the files, then retry or use Browse.')
        finally:
            user.PostMessageW(self.hwnd, DONE, 0, 0)

    def controls(self):
        app = self.app
        for ident, enabled in ((BROWSE, app and not app.files), (SETUP, app and app.files),
                               (TOGGLE, app and app.game), (REMOVE, app and app.files)):
            user.EnableWindow(user.GetDlgItem(self.hwnd, ident), not self.busy and bool(enabled))
        user.ShowWindow(user.GetDlgItem(self.hwnd, PROGRESS), 5 if self.busy else 0)
        if not self.busy:
            if self.build:
                user.SetDlgItemTextW(self.hwnd, HEADER, 'BFME 1    |    Patch 2.22    |    Pro AI v' + self.build)
            user.SetDlgItemTextW(self.hwnd, FOLDER, str(app.game) if app and app.game else 'Browse to the original lotrbfme.exe')
            user.SetDlgItemTextW(self.hwnd, TOGGLE, 'Turn Pro AI O&FF' if app and app.enabled else 'Turn Pro AI O&N')
            user.SetDlgItemTextW(self.hwnd, STATUS, self.status)

    def dispatch(self, hwnd, message, wp, lp):
        try:
            if message == UPDATE:
                if self.busy and not self.closing:
                    label, percent = self.stage
                    user.SendDlgItemMessageW(hwnd, PROGRESS, 0x402, percent, 0)
                    user.SetDlgItemTextW(hwnd, STATUS, f'{label}... {percent}%')
                return 1
            if message == DONE:
                self.busy = False
                self.controls()
                if self.error:
                    user.MessageBoxW(hwnd, self.error, TITLE, 0x10)
                if self.closing or not self.app:
                    user.EndDialog(hwnd, 0)
                return 1
            if message == CLOSE or (message == COMMAND and wp == 2):
                if self.busy:
                    self.closing = True
                    user.SetDlgItemTextW(hwnd, STATUS, 'Finishing safely before closing...')
                else:
                    user.EndDialog(hwnd, 0)
                return 1
            if message not in (INIT, COMMAND) or self.busy:
                return 0
            self.hwnd = hwnd
            action = 0 if message == INIT else wp
            if message == COMMAND and (action not in (BROWSE, SETUP, TOGGLE, REMOVE) or
                                       not user.IsWindowEnabled(user.GetDlgItem(hwnd, action))):
                return 0
            folder = choose(hwnd) if action == BROWSE else None
            if action == BROWSE and not folder:
                return 1
            if action == REMOVE and user.MessageBoxW(hwnd, 'Turn OFF and remove the shortcut and generated files?', TITLE, 0x24) != 6:
                return 1
            self.busy = True
            self.controls()
            self.progress('Checking files', 0)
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
    if sys.argv[2:] == ['--play-pro-ai']:
        try:
            with operation():
                Launcher(HOME, HELPER).play()
        except (Exception, SystemExit) as error:
            user.MessageBoxW(None, str(error), TITLE, 0x10)
    else:
        lock = kernel.CreateMutexW(None, False, 'Local\\BFME1-ProAI')
        if not lock or kernel.GetLastError() == 183:
            user.MessageBoxW(None, 'Cannot open another launcher. Close Pro AI and try again.', TITLE, 0x30)
        else:
            if not c.windll.comctl32.InitCommonControlsEx(c.byref((c.c_uint * 2)(8, 0x20))):
                raise c.WinError()
            callback = c.WINFUNCTYPE(c.c_int, *([c.c_int] * 4))(Window().dispatch)
            if user.DialogBoxIndirectParamW(None, template(), None, callback, 0) == -1:
                raise c.WinError()
