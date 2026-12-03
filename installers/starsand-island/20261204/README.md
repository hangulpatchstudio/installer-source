# 스타샌드 아일랜드 (Starsand Island) installer 20261204

[Game and installation guide](https://hangulpatchstudio.com/g/starsand-island) · [Download release ZIP](https://hangulpatchstudio.com/dl/165) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `starsand-island-20261204-exe.zip` | `ab4442debf85c6b1914881ddfdc853c2df136250b592c803a485d1da7b80eee9` |
| Windows installer EXE | `starsand-island-20261204/StarsandIsland_한글패치설치.exe` | `981f1f196c86c3a35a2b1a54569bc6d1ab57a0ee1474ffa952b2c3eb306e7bed` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/code_patch.py](windows/code_patch.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `starsand-island-20261204/deck_install.py` in the release ZIP.
