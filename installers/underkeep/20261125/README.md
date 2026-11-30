# 언더킵 (Underkeep) installer 20261125

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/153) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261125_live.zip` | `772c727722e0e3248c06a2b22d3cdebef96deeb721aec9c59befc62fee2dff68` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `0a381aaf4814dd5847314312e2ca7c442db8c3838fcfce03e3f061a4ad9e3323` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
