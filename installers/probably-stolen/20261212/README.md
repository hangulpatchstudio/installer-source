# Probably Stolen installer 20261212

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/172) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261212.zip` | `a50274b7e533304df4dfdacf8de046f5c90552c7ab9c7d66293381ea584cbb0a` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `2bff5567edf911a0686e5300ef2a64d908a5ea343e71f1f66fca7081630cc943` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/a50274b7e533304df4dfdacf8de046f5c90552c7ab9c7d66293381ea584cbb0a)
