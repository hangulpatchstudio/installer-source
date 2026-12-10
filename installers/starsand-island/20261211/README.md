# 스타샌드 아일랜드 (Starsand Island) installer 20261211

[Game and installation guide](https://hangulpatchstudio.com/g/starsand-island) · [Download release ZIP](https://hangulpatchstudio.com/dl/171) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `starsand-island-20261211-exe.zip` | `a49cc3f5a8132426dbb9585637fd9f156dff7c2da292e74540813ba7b5484520` |
| Windows installer EXE | `starsand-island-20261211/StarsandIsland_한글패치설치.exe` | `ba4010dd13c191782e5d2a4ee869dee855f8bbdff26077becf37a514fc20123e` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/code_patch.py](windows/code_patch.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `starsand-island-20261211/deck_install.py` in the release ZIP.
