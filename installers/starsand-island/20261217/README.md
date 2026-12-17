# 스타샌드 아일랜드 (Starsand Island) installer 20261217

[Installation guide](https://hangulpatchstudio.com/g/starsand-island) · [Official ZIP](https://hangulpatchstudio.com/dl/182) · [GitHub release file](https://github.com/hangulpatchstudio/starsand-island/releases/download/20261217/starsand-island-20261217-exe.zip) · [SHA-256 checksums](SHA256SUMS.txt)

| File | SHA-256 |
| --- | --- |
| `starsand-island-20261217-exe.zip` | `39d8c4d6c8b252db875405c61decad7b0e8a81087da068e87303d1a2dca8ddc2` |
| `starsand-island-20261217/StarsandIsland_한글패치설치.exe` | `92f90f0774e282960a854d53f8124765ea9c5f593f52ea3564d1c0549f35951a` |

[VirusTotal report for the release ZIP](https://www.virustotal.com/gui/file/39d8c4d6c8b252db875405c61decad7b0e8a81087da068e87303d1a2dca8ddc2)

## What the installer does

This release targets Steam build 27461052. The game now provides a language key for the interrupted quest notice. The Windows wizard installs the official MOD language pack under LocalLow, records its changes to conflicting language packs and settings, and restores them on removal. Installing this version does not patch the game's metadata.

- [Windows wizard and install engine](windows/installer.py)
- [Compatibility module for uninstalling legacy versions](windows/code_patch.py). The old replacement routine is unused during installation.
- [Proton install script](steam-deck/deck_install.py). This is included in the ZIP for compatibility. Hardware testing on Steam Deck was outside this release.

## Build and verification

The Windows x64 build used [CPython 3.13.17](https://www.python.org/) with tkinter and [Tcl/Tk 8.6.15](https://www.tcl-lang.org/), [PyInstaller 6.21.0](https://pypi.org/project/pyinstaller/6.21.0/) and [pyinstaller-hooks-contrib 2026.8](https://pypi.org/project/pyinstaller-hooks-contrib/2026.8/). The command below uses the release data files alongside the two Windows modules.

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "StarsandIsland_한글패치설치" --icon icon.ico --add-data "banner.png;." --add-data "manifest.json;." --add-data "icon.ico;." installer.py
```

We downloaded both public ZIPs and checked the ZIP and EXE hashes. Without executing the EXE, we compared the embedded entry point and the archived compatibility module with the code objects compiled from these sources. Both matched. We also checked the bundled banner, icon and manifest against the build inputs, and the Proton script against the file in the ZIP. Game art, translations and fonts are excluded from this source record.
