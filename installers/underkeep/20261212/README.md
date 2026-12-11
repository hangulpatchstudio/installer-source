# 언더킵 (Underkeep) installer 20261212

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/173) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261212_live.zip` | `3e5699c0d5341ed2469dde79f4453eb726508b49454eae8c10c3cb0fa172fc68` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `e144ad500bca5e8732e478b8e2017e591b5019f9e28190719fa5b9fa50946318` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
