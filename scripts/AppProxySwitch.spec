# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from pathlib import Path

# The desktop host's PATH includes Poppler/libheif DLLs. Qt 6.12 expects
# Windows ICU, not Poppler's version-suffixed ICU exports. Build only against
# this Python installation and Windows; Qt hooks add their own DLL directories.
os.environ['PATH'] = os.pathsep.join([
    sys.prefix, str(Path(sys.prefix) / 'DLLs'),
    str(Path(os.environ['WINDIR']) / 'System32'), os.environ['WINDIR'],
])

project = Path(SPECPATH).parent

a = Analysis(
    [str(project/'src/main.py')],
    pathex=[],
    binaries=[],
    datas=[(str(project/'assets/github.svg'),'assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
allowed_roots = [Path(sys.prefix).resolve(), Path(os.environ['WINDIR']).resolve()]
unexpected = [source for _, source, _ in a.binaries
              if not any(Path(source).resolve().is_relative_to(root) for root in allowed_roots)]
if unexpected:
    raise RuntimeError('Refusing DLLs from unrelated tools: ' + repr(unexpected))
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AppProxySwitch',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(project/'assets/app.ico')],
    version=str(project/'scripts/version.txt'),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AppProxySwitch',
)
