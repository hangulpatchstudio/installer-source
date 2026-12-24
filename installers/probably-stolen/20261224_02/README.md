# Probably Stolen installer 20261224_02

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/199) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261224_02.zip` | `2c51c645b7daaea6e692b9c44cad1c5cd557007a823ab892dc1d512754ad68dc` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `473461304f64080100738902a7a85cae174a447c354d82750921344696a56d51` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[Changes to BepInEx and HarmonyX](loader/) with the source of the program that makes them.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/2c51c645b7daaea6e692b9c44cad1c5cd557007a823ab892dc1d512754ad68dc)
