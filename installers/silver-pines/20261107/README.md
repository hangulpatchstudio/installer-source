# 실버 파인즈 (Silver Pines) installer 20261107

[Game and installation guide](https://hangulpatchstudio.com/g/silver-pines) · [Download release ZIP](https://hangulpatchstudio.com/dl/113) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `silver-pines-20261107.zip` | `a5f034f286e5773627253ff0b0674fe9d420875f567145a3635eb86d089dd693` |
| Windows installer EXE | `SilverPines-한글패치-20261107/SilverPines_한글패치설치.exe` | `dd332cae3f524ff779075561497d634775e070c52452c59dcd30ecfeab51ccab` |

The Windows installer uses PyInstaller with Python 3.14.

## Installer source

The files below matched the installer bytecode.

- [windows/installer.py](windows/installer.py)
- [windows/runtime_engine.py](windows/runtime_engine.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `SilverPines-한글패치-20261107/deck_install.py` in the release ZIP.
