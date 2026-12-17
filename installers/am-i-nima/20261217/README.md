# Am I Nima installer 20261217

[Installation guide](https://hangulpatchstudio.com/g/am-i-nima) · [Release ZIP](https://hangulpatchstudio.com/dl/183) · [Checksums](SHA256SUMS.txt)

This is the standard Windows and Steam Deck package for game 1.0.22, Steam build 27466165. The Korean patch uses translation review round 3.

| File | SHA-256 |
| --- | --- |
| AmINima_Korean_20261217.zip | `e6b8eccc24095ebc7870c6805c22c9fa1f26d0c864d51a7a97324645e4e8346b` |
| AmINima_한글패치설치.exe inside the ZIP | `33757f43056d5a6e78fa12495925fa5dbbda418673ae41c493c20f932fd695e3` |

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/e6b8eccc24095ebc7870c6805c22c9fa1f26d0c864d51a7a97324645e4e8346b)

## Verification

The Windows wizard [installer.py](windows/installer.py) and [engine.py](windows/engine.py) compiled to the code objects extracted from the release EXE. The [Steam Deck script](steam-deck/deck_install.py) matches the ZIP member byte for byte. Both installers use the same external payload.zip and verify its SHA-256 before installation.

The build used [Python 3.13.17](https://www.python.org/), Tkinter, and [PyInstaller 6.21.0](https://pyinstaller.org/) on Windows x64, with --onefile --windowed --noupx and embedded build.json, banner.png and icon.ico. The payload contains [BepInEx 5.4.23.5](https://github.com/BepInEx/BepInEx/releases) for Windows x64 Mono. The [GitHub release](https://github.com/hangulpatchstudio/am-i-nima/releases/tag/20261217) offers the same ZIP as am-i-nima-20261217-exe.zip. Artwork, build metadata and translation assets are included in the release package.
