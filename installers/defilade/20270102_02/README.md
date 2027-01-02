# Defilade installer 20270102_02

[Installation guide](https://hangulpatchstudio.com/g/defilade) · [Release ZIP](https://hangulpatchstudio.com/dl/212) · [Checksums](SHA256SUMS.txt)

This is the standard Windows and Steam Deck package for game 0.1.287, Steam build 27839213. The Korean patch uses translation review round 7. The game's own files are not modified.

| File | SHA-256 |
| --- | --- |
| Defilade_Korean_20270102_02.zip | `852b962bed1547468b05e3f99746bc6eaff78632f05b49ca7a0ac9b6bdc3d01c` |
| Defilade_한글패치설치.exe inside the ZIP | `2d3f12dc07a124fa70be9281ab84fbbd11d8884305414425ff55733f2147d53f` |

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/852b962bed1547468b05e3f99746bc6eaff78632f05b49ca7a0ac9b6bdc3d01c) · [VirusTotal report for the EXE](https://www.virustotal.com/gui/file/2d3f12dc07a124fa70be9281ab84fbbd11d8884305414425ff55733f2147d53f)

## What it installs

The installer adds `winmm.dll` and a `HangulPatch` folder next to `Defilade.exe`. `winmm.dll` forwards every call to the Windows library of the same name and asks the game engine to mount the Korean pack from that folder. On Steam Deck the launch option `WINEDLLOVERRIDES="winmm=n,b" %command%` lets Proton load it.

If another mod already placed a `winmm.dll` there, the installer keeps a copy under `.hps-defilade/original` in the game folder and puts it back on uninstall. Saves and game settings are left alone.

## Verification

The Windows wizard [installer.py](windows/installer.py) and [engine.py](windows/engine.py) compiled to the code objects extracted from the release EXE. The [Steam Deck script](steam-deck/deck_install.py) matches the ZIP member byte for byte. Windows reads the embedded `payload.zip`. Steam Deck reads the identical copy in the release ZIP. Both installers verify its SHA-256 before installing.

The build used [Python 3.13.17](https://www.python.org/), Tkinter, and [PyInstaller 6.21.0](https://pyinstaller.org/) on Windows x64, with --onefile --windowed --noupx, a version resource, and embedded build.json, banner.png, icon.ico and payload.zip. Licenses for the bundled Korean fonts are in `HangulPatch/LICENSES`.
