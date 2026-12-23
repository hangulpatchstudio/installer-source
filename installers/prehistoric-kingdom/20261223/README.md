# Prehistoric Kingdom Korean patch 20261223

This directory contains the Windows wizard and the shared installation engine for translation review round 5. It excludes the game, translation assets, and third-party binaries.

## Distribution

The Windows ZIP contains the installer and its companion files. The installer needs these files next to it. Verify the whole archive before extracting it, then verify the installer independently.

~~~text
6b654c02044f34d9d9a8c23b1dec23a659c1be9553b1360b3135251e3cf68d37  Prehistoric-Kingdom-20261223.zip
153be0dd59e1a59b886f5f009b33540c9da60fbaae31ff2d92b8079d022c3757  Prehistoric-Kingdom_한글패치적용.exe
~~~

## Build

This release used Windows x64, CPython 3.13.17 with Tkinter and PyInstaller 6.21.0. Keep both .py files and icon.ico together in the same folder. PYTHONHASHSEED was 0 and SOURCE_DATE_EPOCH was 1797951600. From that folder run

~~~text
python -m PyInstaller --onefile --noconfirm --noupx --windowed --icon icon.ico --name "Prehistoric-Kingdom_한글패치적용" apply_gui.py
~~~

Build metadata and local environment differences can change a rebuilt executable's hash. The published hashes identify the distributed files only.

## Behavior and dependencies

- The embedded deck_install.py module also runs as a standalone Python 3 installer for the Windows build under Proton. The engine checks file hashes before installing, writes an ownership record, and removes patch files on request. It does not download files. The Decky host manages the Proton launch option.
- The managed Korean plugin shipped separately in the archive has SHA-256 f07f5814ba999e1766cb47510667724bceb7f5fb9e089cfdb45a51ec3335cebc.
- [BepInEx 5.4.23.5, Windows x64](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.5) and its bundled dependencies are external to the installer. The included loader archive has SHA-256 82f9878551030f54657792c0740d9d51a09500eeae1fba21106b0c441e6732c4. Its license is in bepinex/LICENSE.txt.
- [Nanum Gothic](https://hangeul.naver.com/font) is in the external font bundle. See LICENSES/nanumgothic-OFL.txt in the ZIP.
- [CPython](https://www.python.org/) and Tcl/Tk are included by [PyInstaller](https://pyinstaller.org/).

## Download and verification

- [Official Windows ZIP](https://hangulpatchstudio.com/dl/196)
- [VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/6b654c02044f34d9d9a8c23b1dec23a659c1be9553b1360b3135251e3cf68d37)
- [VirusTotal report for the Windows installer](https://www.virustotal.com/gui/file/153be0dd59e1a59b886f5f009b33540c9da60fbaae31ff2d92b8079d022c3757)
