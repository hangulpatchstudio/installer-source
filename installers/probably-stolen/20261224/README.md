# Probably Stolen installer 20261224

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/198) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261224.zip` | `60ae26e85f8d68fafed62dc1f3e173e8a77dbcfb86eb8da6c5404f6fd08a0ed2` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `74929fb9ff9653e4e2e8752a8c64bed5aa978a2a06ab57c41c75cf21e58f62ad` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[Changes to BepInEx and HarmonyX](loader/) with the source of the program that makes them.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/60ae26e85f8d68fafed62dc1f3e173e8a77dbcfb86eb8da6c5404f6fd08a0ed2)
