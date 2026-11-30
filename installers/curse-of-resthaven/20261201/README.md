# 커스 오브 레스트헤이븐 (Curse of Resthaven) installer 20261201

[Game and installation guide](https://hangulpatchstudio.com/g/curse-of-resthaven) · [Download release ZIP](https://hangulpatchstudio.com/dl/163) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Resthaven_Korean_20261201.zip` | `44595b4f1219b6579ffc20a59f24d3468ef92b76924677721dda0cc357868352` |
| Windows installer EXE | `Resthaven_Korean_Setup.exe` | `3d89fc48c2d8f4da6a0f274e68247c0aaec0c431ed62943c62d2d1660d0c73a4` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/installer.py](windows/installer.py)
- [windows/runtime_engine.py](windows/runtime_engine.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
