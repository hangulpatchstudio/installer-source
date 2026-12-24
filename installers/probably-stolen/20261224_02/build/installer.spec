# -*- mode: python ; coding: utf-8 -*-


from os import environ
from pathlib import Path

source_dir = Path(SPECPATH).resolve().parent / "windows"
input_dir = Path(environ["HPS_INSTALLER_INPUTS"]).resolve()


a = Analysis(
    [str(source_dir / 'installer.py')],
    pathex=[],
    binaries=[],
    datas=[(str(input_dir / 'banner.png'), '.'), (str(input_dir / 'icon.ico'), '.'), (str(input_dir / 'payload.zip'), '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ProbablyStolen_한글패치설치',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(Path(SPECPATH) / 'version_info.txt'),
    uac_admin=True,
    icon=[str(input_dir / 'icon.ico')],
)
