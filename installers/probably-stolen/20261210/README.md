# Probably Stolen installer 20261210

[Game and installation guide](https://hangulpatchstudio.com/g/probably-stolen) · [Download release ZIP](https://hangulpatchstudio.com/dl/170) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `ProbablyStolen_Korean_20261210.zip` | `0b06e77a4e15690b437fccdb353efc27c69c601625272f7232137caddcfd57c0` |
| Windows installer EXE | `ProbablyStolen_한글패치설치.exe` | `c708144d7983eb2f394dacb2cfc9fb9bfe27269e79172c85b138ca93b5be5289` |

The Windows installer uses PyInstaller with Python 3.13. [View the build recipe and PyInstaller configuration](build/).

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/0b06e77a4e15690b437fccdb353efc27c69c601625272f7232137caddcfd57c0)
