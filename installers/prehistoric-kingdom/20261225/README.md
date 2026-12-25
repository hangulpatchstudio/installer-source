# Prehistoric Kingdom Korean patch 20261225

This directory contains the Windows wizard and the shared installation engine for translation review round 6. It excludes the game, translation assets, and third-party binaries.

## Distribution

The Windows ZIP contains the installer and its companion files. The installer needs these files next to it. Verify the whole archive before extracting it, then verify the installer independently.

~~~text
578609e5a449b740fea57a4198588ed4779fd54cc2cb8b86a05d0e818022d575  Prehistoric-Kingdom-20261225.zip
aa7f4aa0d1e4aefead7520cdb15ab400622aed202b4615f4d1e8d22b6d8c7265  Prehistoric-Kingdom_한글패치적용.exe
~~~

## Build

This release used Windows x64, CPython 3.13.17 with Tkinter and PyInstaller 6.21.0. Keep both .py files and icon.ico together in the same folder. PYTHONHASHSEED was 0 and SOURCE_DATE_EPOCH was 1798124400. From that folder run

~~~text
python -m PyInstaller --onefile --noconfirm --noupx --windowed --icon icon.ico --name "Prehistoric-Kingdom_한글패치적용" apply_gui.py
~~~

Build metadata and local environment differences can change a rebuilt executable's hash. The published hashes identify the distributed files only.

## Behavior and dependencies

- The embedded deck_install.py module also runs as a standalone Python 3 installer for the Windows build under Proton. The engine checks file hashes before installing, writes an ownership record, and removes patch files on request. It does not download files. The Decky host manages the Proton launch option.
- The managed Korean plugin shipped separately in the archive has SHA-256 43174d4e1cacb3c7a27b0e5895fcc63960518bc8f3560388117150bdc8a11ccc.
- [BepInEx 5.4.23.5, Windows x64](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.5) and its bundled dependencies are external to the installer. The included loader archive has SHA-256 82f9878551030f54657792c0740d9d51a09500eeae1fba21106b0c441e6732c4. Its license is in bepinex/LICENSE.txt.
- [Nanum Gothic](https://hangeul.naver.com/font) is in the external font bundle. See LICENSES/nanumgothic-OFL.txt in the ZIP.
- [CPython](https://www.python.org/) and Tcl/Tk are included by [PyInstaller](https://pyinstaller.org/).

## Download and verification

- [Official Windows ZIP](https://hangulpatchstudio.com/dl/200)
- [VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/578609e5a449b740fea57a4198588ed4779fd54cc2cb8b86a05d0e818022d575)
- [VirusTotal report for the Windows installer](https://www.virustotal.com/gui/file/aa7f4aa0d1e4aefead7520cdb15ab400622aed202b4615f4d1e8d22b6d8c7265)
