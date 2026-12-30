# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for the portable Windows build of RenPad.

Usage (PowerShell):
    python -m PyInstaller --noconfirm --clean `
        --distpath build/pyinstaller/dist `
        --workpath build/pyinstaller/work `
        RenPad.spec

The normal entry point is tools/build_release.ps1, which runs this spec and
stages the result into release/RenPad/ together with the licenses and notices.
"""

from pathlib import Path


ROOT = Path(SPECPATH).resolve()

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RenPad",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "renpad.ico"),
    version=str(ROOT / "assets" / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="RenPad",
)
