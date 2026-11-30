# 퀸즈 도메인 (Queen's Domain) installer 20261112

[Game and installation guide](https://hangulpatchstudio.com/g/queens-domain) · [Download release ZIP](https://hangulpatchstudio.com/dl/132) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `QueensDomain_Korean_20261112.zip` | `aabadf2a0df80499b9558179c8065778e6972378a9c049d143c1b87bee21a559` |
| Windows installer EXE | `QueensDomain_Korean_Setup.exe` | `1c075632ea20e9a6617a79f1881a1f6b4c38f088512c6d1b8511c466d3b06e0f` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
