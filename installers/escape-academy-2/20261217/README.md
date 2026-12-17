# Escape Academy 2 Back 2 School Korean patch 20261217

The Windows wizard uses installer.py and engine.py. The Steam Deck entry point is deck_install.py, assembled from engine.py and deck_adapter.py. Both paths install the same runtime_payload.zip from the official release. Use the default channel for Steam on Windows and Steam Deck via Proton. The wizard also recognizes the Windows Xbox app installation.

The original build used CPython 3.13.17 for Windows and PyInstaller 6.21.0 with a single windowed executable, administrator manifest, engine as a hidden import, optimization level 0, no UPX, and the banner and icon as data. The proprietary artwork and runtime payload are excluded from this source tree. The hashes in SHA256SUMS.txt cover the entire published ZIP and the installer extracted from it. The installer was checked without execution by comparing the bundled Python code objects with both compiled sources.

The separate runtime payload uses [BepInEx IL2CPP 6.0.0-be.791](https://github.com/BepInEx/BepInEx/commit/b782da4ac54e1072d2857f4a2f77c80c3ef08005), [Unity Doorstop 4.6.0](https://github.com/NeighTools/UnityDoorstop), and [.NET 6.0.7](https://dotnet.microsoft.com/en-us/download/dotnet/6.0). Steam build 27450222 uses Unity 6000.0.64f1. These components and the game are not part of this installer source directory.

[Release page](https://hangulpatchstudio.com/g/escape-academy-2) · [Python](https://www.python.org/) · [PyInstaller](https://pyinstaller.org/)

[Download EscapeAcademy2_Korean_20261217.zip](https://hangulpatchstudio.com/dl/181) · [VirusTotal report](https://www.virustotal.com/gui/file/3448322281f45370de17c13c956232f6d5bd349ff1961efd4ba70236c6f36121)

~~~text
3448322281f45370de17c13c956232f6d5bd349ff1961efd4ba70236c6f36121  EscapeAcademy2_Korean_20261217.zip
9ba1b54df97f24bb1a883634104a0b0977f54645d265e1011456c88175127521  EscapeAcademy2_Korean_Setup.exe
~~~
