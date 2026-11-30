# 스타샌드 아일랜드 (Starsand Island) installer 20261112

[Game and installation guide](https://hangulpatchstudio.com/g/starsand-island) · [Download release ZIP](https://hangulpatchstudio.com/dl/133) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `starsand-island-20261112-exe.zip` | `cc675c884bed39d1b14a5d731de3f3f389ebd775a6498f1e520a3f5cd40d5c44` |
| Windows installer EXE | `starsand-island-20261112/StarsandIsland_한글패치설치.exe` | `9daf5b0b2e14fae087c7b9e81f8dc6ee6f495c9faf7db3f2756f69d80d3c0402` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/code_patch.py](windows/code_patch.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `starsand-island-20261112/deck_install.py` in the release ZIP.
