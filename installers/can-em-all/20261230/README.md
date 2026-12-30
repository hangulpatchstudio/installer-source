# 몽땅 캔으로(Can 'Em All) installer 20261230

[Game and installation guide](https://hangulpatchstudio.com/g/can-em-all) · [Download release ZIP](https://hangulpatchstudio.com/dl/209) · [SHA-256 checksums](SHA256SUMS.txt)

This release is for game version 0.1.2, Steam build 27771751.

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `CanEmAll_Korean_20261230.zip` | `c73724e2fef1b5d7132911153617df8c0e2cbba00e69a0bf816799722fe4dfea` |
| Windows installer EXE | `CanEmAll_Korean_Setup.exe` | `c69119ab75e210e6ddb64720259102de88430e6faa38c025e1c8aca6d3be2130` |

[VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/c73724e2fef1b5d7132911153617df8c0e2cbba00e69a0bf816799722fe4dfea) · [VirusTotal report for the EXE](https://www.virustotal.com/gui/file/c69119ab75e210e6ddb64720259102de88430e6faa38c025e1c8aca6d3be2130). Some engines flag these unsigned files. The reports list each result.

## What it installs

The installer adds [BepInEx](https://github.com/BepInEx/BepInEx) 6 (IL2CPP) and one Korean text plugin with its fonts next to `Can 'Em All.exe`. It does not modify the game's own files or saves. On the first launch the plugin selects the game's Korean language option. Uninstalling removes these files and restores the previous language option. If another mod already supplied BepInEx files, the installer saves a copy and puts it back on uninstall.

`runtime_payload.zip` in the release ZIP holds these files. The installer checks its SHA-256, `24c45659f653ed31a09bafde02b399beece37ebc904ab64dd48fa5515c1fc167`, before installing.

## Installer source

The Windows installer was built with Python 3.13.17 and PyInstaller 6 as a single windowed EXE that requests administrator rights. The files below compile to the same bytecode as the code embedded in the release EXE.

- [windows/engine.py](windows/engine.py)
- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `deck_install.py` in the release ZIP.
