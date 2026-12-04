# The Guild 1 Remake: Europa 1410 Korean patch installer

Release 20261204, translation review round 7, for game 0.6.0.27943 (Steam build 27122700).

The Windows wizard reads the version and payload hashes from the manifest beside it. The executable is byte-identical to the one in the preceding release. We extracted its entry point and its two Python modules without running it, then compared their compiled code with the sources here, normalizing source paths. The Deck script matches the public ZIP byte for byte.

[Official game page](https://hangulpatchstudio.com/g/the-guild-europa-1410) · [Download release ZIP](https://hangulpatchstudio.com/dl/166) · [ZIP scan](https://www.virustotal.com/gui/file/ff617c9d90a6140c978dd14c2e58a1c29e7040c7a01e2ceddb5f37bdeb373436) · [Installer EXE scan](https://www.virustotal.com/gui/file/da60e9b8c7000b92b4118e29d53ee847c5720f7a14a384c10b3429904629762f)

## SHA-256

```text
ff617c9d90a6140c978dd14c2e58a1c29e7040c7a01e2ceddb5f37bdeb373436  Europa1410-Korean-20261204-exe.zip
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
