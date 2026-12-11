# Probably Stolen installer 20261212_02

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/175) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261212_02.zip` | `4aab094f7e113632789413e3a8c5052b52d83ffd04894b7c22f2f0c54b2d5414` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `6000b9ad39fbe5b37028fc63c799b028c42e518bef16e79e1e30f1568825629a` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/4aab094f7e113632789413e3a8c5052b52d83ffd04894b7c22f2f0c54b2d5414)
