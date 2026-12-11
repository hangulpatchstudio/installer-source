# 언더킵 (Underkeep) installer 20261212_02

Extra edition for players who use Underkeep Mod Framework (installs as the framework mod `mods/hangulpatchstudio-korean`).

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/174) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261212_02_live.zip` | `af4ee48cf7560b1d4fde044a2449f036e24f64fb9d94c53172b4236a6cc85f06` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `d51dee055d8d52e4cbcb6ae8844a5dbb514531938577aab75e4bea01ef7dc02a` |

The Windows installer uses PyInstaller with Python 3.13.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
