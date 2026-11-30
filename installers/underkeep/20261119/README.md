# 언더킵 (Underkeep) installer 20261119

[Game and installation guide](https://hangulpatchstudio.com/g/underkeep) · [Download release ZIP](https://hangulpatchstudio.com/dl/142) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `Underkeep_Korean_20261119_live.zip` | `9c9a5fdbb41ca1b748cccbb99706c27ba8b795a655c597636186245ab39e880b` |
| Windows installer EXE | `Underkeep_Korean_Setup.exe` | `d71cccb67aa3bcb2d6314c3d30c07bf74a2eb26cbc87bad40f3b26873ae1f120` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/9c9a5fdbb41ca1b748cccbb99706c27ba8b795a655c597636186245ab39e880b)
