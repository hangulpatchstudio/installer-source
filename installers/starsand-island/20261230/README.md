# 스타샌드 아일랜드 (Starsand Island) installer 20261230

[Installation guide](https://hangulpatchstudio.com/g/starsand-island) · [SHA-256 checksums](SHA256SUMS.txt)

| File | SHA-256 |
| --- | --- |
| `starsand-island-20261230-exe.zip` | `b87040da2215142891341e59a12754792ae286c14444d25dc15cfa8f88d61f5a` |
| `starsand-island-20261230/StarsandIsland_한글패치설치.exe` | `87550e5e1bb9e4feb744eb52bb890fa90e7ac10f6112f2c4fbef108e30a604b4` |

[VirusTotal report for the release ZIP](https://www.virustotal.com/gui/file/b87040da2215142891341e59a12754792ae286c14444d25dc15cfa8f88d61f5a)

[Official installer ZIP](https://hangulpatchstudio.com/dl/207) · [GitHub installer ZIP](https://github.com/hangulpatchstudio/starsand-island/releases/download/20261230-207/starsand-island-20261230-exe-207.zip) (15,756,959 bytes, mirrored as `starsand-island-20261230-exe-207.zip`).

On 2026-12-30, VirusTotal reported 0/68 for the ZIP and [4/69 for the embedded EXE](https://www.virustotal.com/gui/file/87550e5e1bb9e4feb744eb52bb890fa90e7ac10f6112f2c4fbef108e30a604b4). Microsoft flagged `Trojan:Win32/Wacatac.C!ml`, Bkav `W32.Malware.9BAB8EA7`, APEX `Malicious` and Cylance `Unsafe`. The local Windows download check passed with real-time protection enabled. Whether these detections are false positives remains undetermined. Keep protection enabled and stop if Windows issues a warning.

## What the installer does

This release targets Steam build 27757019. The game provides a language key for the interrupted quest notice. The Windows wizard installs the official MOD language pack under LocalLow, records its changes to conflicting language packs and settings, and restores them on removal. Installing this version does not patch the game's metadata.

- [Windows wizard and install engine](windows/installer.py)
- [Compatibility module for uninstalling legacy versions](windows/code_patch.py). The old replacement routine is unused during installation.
- [Proton install script](steam-deck/deck_install.py). This is included in the ZIP for compatibility. Hardware testing on Steam Deck was outside this release.

## Build and verification

The Windows x64 build used [CPython 3.13.17](https://www.python.org/) with tkinter and [Tcl/Tk 8.6.15](https://www.tcl-lang.org/), [PyInstaller 6.21.0](https://pypi.org/project/pyinstaller/6.21.0/) and [pyinstaller-hooks-contrib 2026.8](https://pypi.org/project/pyinstaller-hooks-contrib/2026.8/). The command below uses the release data files alongside the two Windows modules.

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "StarsandIsland_한글패치설치" --icon icon.ico --add-data "banner.png;." --add-data "manifest.json;." --add-data "icon.ico;." installer.py
```

Without executing the EXE, we compared the embedded entry point and the archived compatibility module with the code objects compiled from these sources. Both matched. We also checked the bundled banner, icon and manifest against the build inputs, and the Proton script against the file in the ZIP. Game art, translations and fonts are excluded from this source record.

[Installer scan report](https://www.virustotal.com/gui/file/87550e5e1bb9e4feb744eb52bb890fa90e7ac10f6112f2c4fbef108e30a604b4).

## Earlier manual package (archive only, #206)

[Official download page](https://hangulpatchstudio.com/g/starsand-island) · [Official ZIP](https://hangulpatchstudio.com/dl/206) · [GitHub ZIP](https://github.com/hangulpatchstudio/starsand-island/releases/download/20261230/starsand-island-20261230-exe.zip) · [SHA-256 checksums](SHA256SUMS.txt)

The earlier manual package contains **no Windows installer or other Windows executable**. On Windows, extract the outer archive and import the intact `HPS-STARSAND-ISLAND-KOREAN.mod.zip` through the game's language settings. Enable mods and select [M] 한국어. The game loads the translations and fonts through its official MOD format.

| File | SHA-256 | VirusTotal |
|---|---|---|
| `starsand-island-20261230-mod.zip` | `481fa076a70f5f0327c6d3b5d82bbab98642e7b634714f290afaaab26c0219a7` | [ZIP report](https://www.virustotal.com/gui/file/481fa076a70f5f0327c6d3b5d82bbab98642e7b634714f290afaaab26c0219a7) |
| `starsand-island-20261230/HPS-STARSAND-ISLAND-KOREAN.mod.zip` | `5d9835f46ea2f4dc98f6a8eea06f5de961c9c3c48dfe938abf8450adbd01d6ba` | [Language pack report](https://www.virustotal.com/gui/file/5d9835f46ea2f4dc98f6a8eea06f5de961c9c3c48dfe938abf8450adbd01d6ba) |
| [deck_install.py](steam-deck/deck_install.py) | `ffa88cf7b61be1b49b7655021dd5fe39ac6a55ef8f34fbcc4f0d0ebf7f6bd474` | Included in the outer ZIP |

### Manual package verification

Steam build 27757019, game update 1.12.7125. The pack contains 123,103 entries and includes the original NEXON Bazzi font (© NEXON Korea Corporation). The MOD contains seven JSON files and two fonts. The release archive was assembled with Python 3.13.17 and its standard zipfile library, storing the MOD intact and deflating the guide, font notice, manifest and script. No Windows installer build tools were used to produce this archive.

The earlier manual package mirror uses the historical Windows channel suffix `-exe.zip`. Its archive has the same SHA-256 as `starsand-island-20261230-mod.zip` and contains no EXE.

The only installation script is the Python standard-library helper included for plugin compatibility. The file here is byte-for-byte identical to the one in the ZIP and the script from release 20261217. The helper was checked using a simulated prefix. This release targets Steam on Windows. No Steam Deck hardware test was performed. Translation and game assets are excluded from this source directory.
