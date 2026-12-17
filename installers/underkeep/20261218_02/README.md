# 언더킵 (Underkeep) installer 20261218_02

Extra edition for players who use Underkeep Mod Framework (installs as the framework mod `mods/hangulpatchstudio-korean`).

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/186) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261218_02_live.zip` | `676de6b4ba509af32f2d69f14691d3142785b4b66512bbaee694107f3237faef` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `824c3483566158d643e80da61cf21d504c6833a746f9b08aa2943960ae855dcc` |

The Windows installer uses [PyInstaller 6.21.0](https://pyinstaller.org/) with [Python 3.13.17](https://www.python.org/), Tk and [Pillow](https://python-pillow.org/). It is built with `--onefile --windowed --name Underkeep_Korean_Setup` and embeds `payload.zip` and `steam-header.jpg`. The game assets and patch payload are excluded from this source archive.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/676de6b4ba509af32f2d69f14691d3142785b4b66512bbaee694107f3237faef)

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
