# 캐시 레인 (Kathy Rain) installer 20261026_02

[Game and installation guide](https://hangulpatchstudio.com/g/kathy-rain) · [Download release ZIP](https://hangulpatchstudio.com/dl/93) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `kathy-rain-20261026_02-exe.zip` | `3bd04afc7b785aedd85d7ae42b5cb0de11230d721945596943cbafa41d074d32` |
| Windows installer EXE | `kathy-rain-20261026_02/KathyRain_한글패치설치.exe` | `cb583a900a8d4baf10e463b68c6361c52388ad1c8c47de8f0b2b0d14f70a6dc9` |

The archive was repackaged on 2026-12-28 under the same version number because Windows Security had started blocking the previous ZIP during download. The translation, fonts and images did not change. The two helper DLLs in `payload.zip` were rebuilt with Microsoft Visual C++.

The Windows installer uses PyInstaller 6.21.0 (`--onedir`) with Python 3.13.17. Its runtime and `payload.zip` now sit next to the executable, so extract the whole ZIP before running it.

## Installer source

The files below matched the installer bytecode.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `kathy-rain-20261026_02/deck_install.py` in the release ZIP.

Changes since the previous archive:

- The installer no longer writes `datafile=KathyRain.ags` to `acsetup.cfg`. Steam Cloud shares that file between devices, and the unpatched game cannot start with that line. Lines left by the previous archive are removed.
- A different game version produces a notice instead of stopping the installation.
- The installer tells the player when saves from the unpatched game are present, because the newer engine cannot load them. It does not modify or delete them.

## Reports

- [VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/3bd04afc7b785aedd85d7ae42b5cb0de11230d721945596943cbafa41d074d32)
- [VirusTotal report for the Windows installer](https://www.virustotal.com/gui/file/cb583a900a8d4baf10e463b68c6361c52388ad1c8c47de8f0b2b0d14f70a6dc9)
