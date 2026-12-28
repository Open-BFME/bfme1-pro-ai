"""Check an unsigned build against the clean tree and pinned runtime before signing."""
import hashlib
from pathlib import Path, PureWindowsPath
import sys
from zipfile import ZipFile

import pefile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from package_windows import ROOT, SHA256, sources


if __name__ == '__main__':
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit('python3 bench/check_windows_exe.py python-embed.zip Pro-AI-Windows.exe')
    runtime, exe = map(Path, sys.argv[1:])
    assert hashlib.sha256(runtime.read_bytes()).hexdigest() == SHA256
    with ZipFile(runtime) as z:
        expected = {name: z.read(name) for name in z.namelist() if name != 'python.exe'}
    for name in (*sources(), 'compatibility.py', 'launcher.py', 'windows_ui.py', 'LICENSE'):
        expected[name] = (ROOT / name).read_bytes()
    pe = pefile.PE(str(exe))
    assert pe.OPTIONAL_HEADER.Subsystem == 2 and pe.FILE_HEADER.Machine == 0x14c
    assert pe.get_overlay_data_start_offset() is None
    assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size == 0
    assert pe.OPTIONAL_HEADER.DllCharacteristics & 0x140 == 0x140
    resources = {item.id: item.directory.entries for item in pe.DIRECTORY_ENTRY_RESOURCE.entries}
    assert set(resources) == {10, 16, 24}
    assert len(resources[10]) == len(expected)
    for n, (item, name) in enumerate(zip(resources[10], sorted(expected)), 100):
        entry = item.directory.entries[0].data.struct
        assert item.id == n and pe.get_data(entry.OffsetToData, entry.Size) == expected[name], name
    for name in expected:                                     # the stub creates each folder before it writes the files
        for folder in list(PureWindowsPath(name).parents)[:-1]:
            assert f'\\{folder}\0'.encode('utf-16-le') in exe.read_bytes(), folder
    manifest = resources[24][0].directory.entries[0].data.struct
    assert b'level="asInvoker"' in pe.get_data(manifest.OffsetToData, manifest.Size)
    version = pe.FileInfo[0][0].StringTable[0].entries
    assert version[b'ProductName'] == b'BFME 1 Pro AI' and version[b'ProductVersion'] == b'0.2.1'
    print(f'Windows GUI, asInvoker, no overlay, {len(expected)} verified files: {exe.name}')
