# Probably Stolen installer 20261120

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/147) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261120.zip` | `276878fcb4dee6928edf4da461fcb4d5a5867ac7485788ebebd2c8df0f89768e` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `cfd60efc785c1af09479a902efa08e166026341f8d929d0606d901dcb4444b81` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/276878fcb4dee6928edf4da461fcb4d5a5867ac7485788ebebd2c8df0f89768e)
