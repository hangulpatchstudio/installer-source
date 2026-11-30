# 블러드 웨스트 (Blood West) installer 20261129

[Game and installation guide](https://hangulpatchstudio.com/g/blood-west) · [Download release ZIP](https://hangulpatchstudio.com/dl/159) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `BloodWest_Korean_20261129.zip` | `bcf4421e7ac4daa299effac29fedde8f055428a5b7078411083283c28561fd0a` |
| Windows installer EXE | `BloodWest_Korean_Setup.exe` | `1b5d9d41847f1fd06009e4328538cb71de1ab609a83da5bf2a76abecdb72d31c` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
