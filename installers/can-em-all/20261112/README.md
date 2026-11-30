# 몽땅 캔으로(Can 'Em All) installer 20261112

[Game and installation guide](https://hangulpatchstudio.com/g/can-em-all) · [Download release ZIP](https://hangulpatchstudio.com/dl/130) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `CanEmAll_Korean_20261112.zip` | `6bd43fca2462ef263f9735029170d2d321e0e4592e70fd7c2874b68f9ef582f9` |
| Windows installer EXE | `CanEmAll_Korean_Setup.exe` | `2deb00bc7a08d10865ce42204bf99f845c29b15c27772cdb729fabdadf6a1ffd` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
