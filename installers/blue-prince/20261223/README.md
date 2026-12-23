# Blue Prince Korean patch installer · 20261223

This directory contains the installation and removal code for the Windows Steam, PC Game Pass and Steam Deck release, Korean translation review round 7.

[Official release page](https://hangulpatchstudio.com/g/blue-prince) · [Download the ZIP](https://hangulpatchstudio.com/dl/192) · [VirusTotal report for the complete ZIP](https://www.virustotal.com/gui/file/bfeba9fa17617d65606a2cc9c85e0c1aa68851787d0f787ce9a2d00f51fcd00d)

[VirusTotal report for the installer](https://www.virustotal.com/gui/file/56ecd08dbdbb59b0b5c778e765d161a03beaf3a33981a791c42be5097f225361)

## Files and verification

The second checksum is for the executable extracted from the ZIP. Hash each file separately with PowerShell's `Get-FileHash -Algorithm SHA256`.

```text
bfeba9fa17617d65606a2cc9c85e0c1aa68851787d0f787ce9a2d00f51fcd00d  BluePrince_Korean_20261223_Release.zip
56ecd08dbdbb59b0b5c778e765d161a03beaf3a33981a791c42be5097f225361  BluePrince_Korean_Setup.exe
```

The Windows wizard (`installer.py`) imports the reversible installation engine (`engine.py`). The Windows Game Pass module (gamepass.py) detects Xbox installations and selects the matching bootstrap cache. Steam Deck uses `deck_install.py` from the outer ZIP. The packaged entry point and engine were compared with these sources as recursively normalized CPython code objects, ignoring only source paths. The packaged Deck script was compared byte for byte.

## Build

The Windows build used CPython 3.13.17, Tkinter, PyInstaller 6.21.0 and pyinstaller-hooks-contrib 2026.8. The entry point was packaged with `--onefile --windowed --uac-admin`, an application icon, and the banner and icon as data. The versioned payload sits beside the executable after extraction. This directory provides the installer's own code for inspection. The separate patch payload and artwork are distributed in the official ZIP.

The runtime uses [BepInEx 6.0.0-be.791](https://github.com/BepInEx/BepInEx) and [UnityDoorstop 4.6.0](https://github.com/NeighTools/UnityDoorstop). Build tool sources are available from [CPython](https://github.com/python/cpython) and [PyInstaller](https://github.com/pyinstaller/pyinstaller).
