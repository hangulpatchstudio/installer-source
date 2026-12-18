# Prehistoric Kingdom Korean patch 20261218

This directory contains the Windows wizard and the shared installation engine for the fourth translation review. It excludes the game, translation assets, and third-party binaries.

## Distribution

The Windows ZIP contains the installer and its companion files. The installer needs these files next to it. Verify the whole archive before extracting it, then verify the installer independently.

~~~text
c02e99f732150e200a18c6fb33bdb3ed7c3f1a8f5771a7181374bfae1a60ad16  Prehistoric-Kingdom-20261218.zip
0bc863bb4be13e56b4ff41af7fae7a9ef76a18ada05b44ebabfa35d3b4a89af9  Prehistoric-Kingdom_한글패치적용.exe
~~~

## Build

This release used Windows x64, CPython 3.13.17 with Tkinter and PyInstaller 6.21.0. Keep both .py files together in the same folder. From that folder run

~~~text
python -m PyInstaller --onefile --noconfirm --noupx --windowed --name "Prehistoric-Kingdom_한글패치적용" apply_gui.py
~~~

Build metadata and local environment differences can change a rebuilt executable's hash. The published hashes identify the distributed files only.

## Behavior and dependencies

- The embedded deck_install.py module also runs as a standalone Python 3 installer for the Windows build under Proton. The engine checks file hashes before installing, writes an ownership record, and removes patch files on request. It does not download files. The Decky host manages the Proton launch option.
- The managed Korean plugin shipped separately in the archive has SHA-256 e066541458ae3855efe89351a615f05aea7b69f51794f9e1f471cd8a442e72d6.
- [BepInEx 5.4.23.5, Windows x64](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.5) and its bundled dependencies are external to the installer. The included loader archive has SHA-256 82f9878551030f54657792c0740d9d51a09500eeae1fba21106b0c441e6732c4. Its license is in bepinex/LICENSE.txt.
- [Nanum Gothic](https://hangeul.naver.com/font) is in the external font bundle. See LICENSES/nanumgothic-OFL.txt in the ZIP.
- [CPython](https://www.python.org/) and Tcl/Tk are included by [PyInstaller](https://pyinstaller.org/).

## Download and verification

- [Official Windows ZIP](https://hangulpatchstudio.com/dl/187)
- [VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/c02e99f732150e200a18c6fb33bdb3ed7c3f1a8f5771a7181374bfae1a60ad16)
- [VirusTotal report for the Windows installer](https://www.virustotal.com/gui/file/0bc863bb4be13e56b4ff41af7fae7a9ef76a18ada05b44ebabfa35d3b4a89af9)
