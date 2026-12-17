# Silver Pines Korean patch installer 20261217

This directory contains the source for the Windows setup wizard, its install and removal engine, and the Steam Deck plugin adapter in the 20261217 release for Steam build 27470357.

Download the release ZIP from [HangulPatchStudio](https://hangulpatchstudio.com/dl/184).

| File | SHA-256 |
| --- | --- |
| `silver-pines-20261217.zip` | `f7378a9aa51e23345ac957cabf795e7b21e221db52c9fd2db598c88bc86e2bf0` |
| `SilverPines_한글패치설치.exe` inside the ZIP | `6731fcc6f174b96da934f94b24a6433fb4ed2fd4d3a82b9c10e9fdeda4167c30` |

The Windows setup wizard was built with CPython 3.14.10, Tk 9.0.4 and PyInstaller 6.22.3 on Windows. From the build directory, run `python -m PyInstaller --clean --noconfirm "SilverPines_한글패치설치.spec"` with `banner.png` and `icon.ico` present. The spec produces a windowed, one-file build and leaves automatic administrator elevation disabled. The bundled wizard and engine bytecode were compared with these two Python files. The Deck adapter in the ZIP was compared byte for byte.

The release includes BepInEx 6.0.0-be.789 IL2CPP (6cea286), Unity Doorstop 4.5.0, the .NET 6.0.7 runtime, the Gowun Batang font and Unity 6000.3.15 interop files generated from the supported game build. The release archive supplies the separate runtime payload read by the wizard and Deck adapter. Installer artwork, the Korean translation payload and game assets are excluded from this source directory.
