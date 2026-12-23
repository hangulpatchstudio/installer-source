# The Guild 1 Remake: Europa 1410 Korean patch installer

Release 20261224, translation review round 7, for game 0.6.5.28630 (Steam build 27615037).

The Windows wizard reads the version and payload hashes from the manifest beside it. The executable is byte-identical to the one in the preceding release. We extracted its entry point and its two Python modules without running it, then compared their compiled code with the sources here, normalizing source paths. The Deck script matches the public ZIP byte for byte.

[Official game page](https://hangulpatchstudio.com/g/the-guild-europa-1410) · [Download release ZIP](https://hangulpatchstudio.com/dl/197) · [ZIP scan](https://www.virustotal.com/gui/file/41882edd5f71f221f9a6fcbd95d6c88fb27eb808ce542a4485027f49fb917386) · [Installer EXE scan](https://www.virustotal.com/gui/file/da60e9b8c7000b92b4118e29d53ee847c5720f7a14a384c10b3429904629762f)

## SHA-256

```text
41882edd5f71f221f9a6fcbd95d6c88fb27eb808ce542a4485027f49fb917386  Europa1410-Korean-20261224-exe.zip
da60e9b8c7000b92b4118e29d53ee847c5720f7a14a384c10b3429904629762f  한글패치 설치.exe
```

Hash the downloaded ZIP and the extracted executable individually with PowerShell's `Get-FileHash -Algorithm SHA256`. The EXE is distributed inside the linked ZIP.

## Source and build

- `installer.py` provides the Tkinter wizard, payload verification, installation and removal.
- `language_settings.py` manages and restores the game's language setting. `steam_options.py` handles Steam launch options written by older versions.
- `deck_install.py` implements the optional Deck installer contract using the Python standard library.
- The Windows one-file, windowed build uses CPython 3.13, Tkinter and PyInstaller 6.21.0. The recorded project environment is CPython 3.13.17 with pyinstaller-hooks-contrib 2026.8. The installer reads its banner from the extracted ZIP.

```powershell
python -m PyInstaller --onefile --windowed --name "한글패치 설치" --paths . installer.py
```

Tool sources: [CPython](https://github.com/python/cpython), [Tcl/Tk](https://www.tcl.tk/), [PyInstaller](https://github.com/pyinstaller/pyinstaller), [community hooks](https://github.com/pyinstaller/pyinstaller-hooks-contrib). The patch ZIP separately includes Noto Serif KR and its OFL license.
