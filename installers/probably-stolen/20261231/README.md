# Probably Stolen installer 20261231

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/210) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261231.zip` | `61ed20612efa140fe93ddbc0c1187009ef92ceeff5adc24ead05ab2e2383ab82` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `f855422e7a93286fccf734cd48d5826e5826cde320d4795561eab4fbb15c435e` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[Changes to BepInEx and HarmonyX](loader/) with the source of the program that makes them.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/61ed20612efa140fe93ddbc0c1187009ef92ceeff5adc24ead05ab2e2383ab82)
