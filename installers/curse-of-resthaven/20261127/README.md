# 커스 오브 레스트헤이븐 (Curse of Resthaven) installer 20261127

[Game and installation guide](https://hangulpatchstudio.com/g/curse-of-resthaven) · [Download release ZIP](https://hangulpatchstudio.com/dl/158) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Resthaven_Korean_20261127.zip` | `620f8a096bffa03a6ae580294e120fd71f894b82e5dc70745b3ee1715d8a0857` |
| Windows installer EXE | `Resthaven_Korean_Setup.exe` | `e98c39417bbd4c4dd00a1e48102e3c42741497547ea3e234fdc39d2b35246cb7` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/installer.py](windows/installer.py)
- [windows/runtime_engine.py](windows/runtime_engine.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
