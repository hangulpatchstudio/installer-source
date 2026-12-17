# 언더킵 (Underkeep) installer 20261218

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/185) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261218_live.zip` | `c273cae3dbe986b794d8527a27eb429d765a2b790eb4e377cdf436c4a442d263` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `9a66a4d9041eabc4b7ef73e1e3062ec01dfd1dbf1770523000e4250c0be02f94` |

The Windows installer uses [PyInstaller 6.21.0](https://pyinstaller.org/) with [Python 3.13.17](https://www.python.org/), Tk and [Pillow](https://python-pillow.org/). It is built with `--onefile --windowed --name Underkeep_Korean_Setup` and embeds `payload.zip` and `steam-header.jpg`. The game assets and patch payload are excluded from this source archive.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/c273cae3dbe986b794d8527a27eb429d765a2b790eb4e377cdf436c4a442d263)

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
