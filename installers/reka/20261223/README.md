# REKA installer 20261223

[Installation guide](https://hangulpatchstudio.com/g/reka) · [Release ZIP](https://hangulpatchstudio.com/dl/195) · [Checksums](SHA256SUMS.txt)

This is the standard Windows and Steam Deck package for game 1.1.5, Steam build 27297136. The Korean patch uses translation review round 2. The game's own files are not modified.

| File | SHA-256 |
| --- | --- |
| REKA_Korean_20261223.zip | `aaa4b2122dc0370a39fd8268749fe71c8f504ea9cbce0a091c6ad6937a9a125c` |
| REKA_한글패치설치.exe inside the ZIP | `6b6c46b4b90c308d51b2c06590c51e76dd2520897ed110382af11ae4bf775506` |

VirusTotal reports: [ZIP](https://www.virustotal.com/gui/file/aaa4b2122dc0370a39fd8268749fe71c8f504ea9cbce0a091c6ad6937a9a125c) · [EXE](https://www.virustotal.com/gui/file/6b6c46b4b90c308d51b2c06590c51e76dd2520897ed110382af11ae4bf775506)

## Modified library

`BepInEx/core/Il2CppInterop.Runtime.dll` ([Il2CppInterop](https://github.com/BepInEx/Il2CppInterop), LGPL-3.0) has one change. The second byte signature used to locate `Class::GetDefaultFieldValue` matched an unrelated function in this game and crashed it at startup, so that signature is disabled. [interop-fix](interop-fix/Program.cs) is the .NET 6 console program that made the change. It references `Mono.Cecil.dll` from `BepInEx/core`.

## Verification

The Windows wizard [installer.py](windows/installer.py) and [engine.py](windows/engine.py) compiled to the code objects extracted from the release EXE. The [Steam Deck script](steam-deck/deck_install.py) matches the ZIP member byte for byte. Both installers use the same external payload.zip and verify its SHA-256 before installation.

If another mod already placed a file at the same path, the installer keeps a copy under `.hps-reka/original` in the game folder and puts it back on uninstall.

The build used [Python 3.13.17](https://www.python.org/), Tkinter, and [PyInstaller 6.21.0](https://pyinstaller.org/) on Windows x64, with --onefile --windowed --noupx, a version resource, and embedded build.json, banner.png and icon.ico. The payload contains [BepInEx 6.0.0-be.791](https://github.com/BepInEx/BepInEx) for Windows x64 IL2CPP (LGPL-2.1), and Korean glyphs from Song Myung, Gowun Batang, MaruBuri, Hahmlet, Yeon Sung, East Sea Dokdo and Source Han Sans under the SIL Open Font License. License texts are inside the payload. The [GitHub release](https://github.com/hangulpatchstudio/reka/releases/tag/20261223) offers the same ZIP.
