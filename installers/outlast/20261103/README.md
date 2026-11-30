# 아웃라스트 (Outlast) installer 20261103

[Game and installation guide](https://hangulpatchstudio.com/g/outlast) · [Download release ZIP](https://hangulpatchstudio.com/dl/101) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Outlast_Korean_20261103.zip` | `4dfe38d25ad24c224772e5ab8c351f8c27cb22061b70a420ad26c25769ba4def` |
| Windows installer EXE | `Outlast_Korean_20261103/OutlastKoreanSetup.exe` | `c22bc77ea4819595b55e92c5d3a6cdcd12098b3ccfaf8fc3046fe224e5a77353` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `Outlast_Korean_20261103/deck_install.py` in the release ZIP.
