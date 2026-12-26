# Fallout 4 installer 20261226

[Installation guide](https://hangulpatchstudio.com/g/fallout-4) · [Release ZIP](https://hangulpatchstudio.com/dl/203) · [Checksums](SHA256SUMS.txt)

This is the standard Windows and Steam Deck package for Fallout 4 1.11.240 (Steam build 24564252). The Korean patch uses translation review round 3. The game's own files are not modified.

| File | SHA-256 |
| --- | --- |
| Fallout4_Korean_20261226.zip | `e3c66bd7d53c25ab8aa3ff8db5fd85183ffa05f92561c7256e075806b278e99c` |
| Fallout4_한글패치설치.exe inside the ZIP | `c9975a1f44e492b913e17d3e0943d3ed1c3732f5e841aa96079c85ed95d68c3c` |

VirusTotal reports: [ZIP](https://www.virustotal.com/gui/file/e3c66bd7d53c25ab8aa3ff8db5fd85183ffa05f92561c7256e075806b278e99c) · [EXE](https://www.virustotal.com/gui/file/c9975a1f44e492b913e17d3e0943d3ed1c3732f5e841aa96079c85ed95d68c3c)

## What it installs

The installer reads the game archives already on the PC, builds Korean string tables, interface files and textures from them, and adds the results as loose files under `Data`. Text is matched line by line against the installed game: lines with unchanged English become Korean, new or changed lines stay in English. It also adds three lines to `Fallout4Custom.ini` so the game reads loose files and the Korean font list. No game files or English text are included in the package.

If a mod already placed one of the same loose files there, the installer keeps a copy under `.hps-fallout4` in the game folder and puts it back on uninstall. Saves and game settings are left alone.

## Verification

The Windows wizard [installer.py](windows/installer.py) and its modules [engine.py](windows/engine.py), [langgen.py](windows/langgen.py) and [imgpatch.py](windows/imgpatch.py) compiled to the code objects extracted from the release EXE. The [Steam Deck script](steam-deck/deck_install.py) carries the same three modules and matches the ZIP member byte for byte. Both installers use the same external payload.zip and verify its SHA-256 before installing.

The build used [Python 3.13.17](https://www.python.org/), Tkinter, and [PyInstaller 6.21.0](https://pyinstaller.org/) on Windows x64, with --onefile --windowed --noupx, a version resource, and embedded build.json, banner.png and icon.ico.
