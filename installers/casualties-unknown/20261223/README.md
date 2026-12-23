# Casualties: Unknown installer 20261223

[Installation guide](https://hangulpatchstudio.com/g/casualties-unknown) · [Release ZIP](https://hangulpatchstudio.com/dl/194) · [Checksums](SHA256SUMS.txt)

This is the standard Windows and Steam Deck package for game 1.1.0, Steam build 27388784. The Korean patch uses translation review round 3. The game's own files are not modified.

| File | SHA-256 |
| --- | --- |
| CasualtiesUnknown_Korean_20261223.zip | `93e46f402e77a3cbfabe1370e65230752df3fd1c6768d4d0868188b2cdb0f36e` |
| CasualtiesUnknown_한글패치설치.exe inside the ZIP | `624d59320679b6d4b28dfaa9eeac3f09c2c64c043c4f21f636509063b3860911` |

VirusTotal reports: [ZIP](https://www.virustotal.com/gui/file/93e46f402e77a3cbfabe1370e65230752df3fd1c6768d4d0868188b2cdb0f36e) · [EXE](https://www.virustotal.com/gui/file/624d59320679b6d4b28dfaa9eeac3f09c2c64c043c4f21f636509063b3860911)

## Verification

The Windows wizard [installer.py](windows/installer.py) and [engine.py](windows/engine.py) compiled to the code objects extracted from the release EXE. The [Steam Deck script](steam-deck/deck_install.py) matches the ZIP member byte for byte. Both installers use the same external payload.zip and verify its SHA-256 before installation.

If another mod already placed a file at the same path, the installer keeps a copy under `.hps-casualties-unknown/original` in the game folder and puts it back on uninstall.

The build used [Python 3.13.17](https://www.python.org/), Tkinter, and [PyInstaller 6.21.0](https://pyinstaller.org/) on Windows x64, with --onefile --windowed --noupx, a version resource, and embedded build.json, banner.png and icon.ico. The payload contains [BepInEx 5.4.23.5](https://github.com/BepInEx/BepInEx/releases) for Windows x64 Mono, and the fonts Galmuri11, NeoDunggeunmo, Dokdo, Nanum Pen Script and IBM Plex Sans KR under the SIL Open Font License. The [GitHub release](https://github.com/hangulpatchstudio/casualties-unknown/releases/tag/20261223) offers the same ZIP.
