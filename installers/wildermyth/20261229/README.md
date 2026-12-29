# 와일더미스 (Wildermyth) installer 20261229

[Game and installation guide](https://hangulpatchstudio.com/g/wildermyth) · [Download release ZIP](https://hangulpatchstudio.com/dl/205) · [SHA-256 checksums](SHA256SUMS.txt)

| Artifact | File | SHA-256 |
| --- | --- | --- |
| Release ZIP | `wildermyth-20261229-exe.zip` | `3cbe173e1639bb95f606325f8f165f39ac189cbb96f81bd29ee6cbda1db39726` |
| Windows installer EXE | `wildermyth-20261229/Wildermyth_한글패치설치.exe` | `9d779cb320c40d471b96d55ce1c82bbbece9014d4ac1e8d937e7ce2ed9d43ee9` |

The Windows installer uses PyInstaller 6.21.0 (`--onedir`) with Python 3.13.17. Its runtime and the patch payload sit in the folder next to the executable, so extract the whole ZIP before running it.

## Installer source

The file below matched the installer bytecode.

- [windows/installer.py](windows/installer.py)

[Steam Deck installation script](steam-deck/deck_install.py), copied from `wildermyth-20261229/deck_install.py` in the release ZIP.

Changes since 20261020_02:

- The window fits small screens, so the install and close buttons stay visible.
- When several Steam accounts are present, the installer picks the account that is signed in. Newer Steam versions no longer write `MostRecent` to `loginusers.vdf`, and the previous installer could not add the launch option in that case.
- The installer is now a folder with an executable instead of a single self-extracting file.

## Reports

- [VirusTotal report for the ZIP](https://www.virustotal.com/gui/file/3cbe173e1639bb95f606325f8f165f39ac189cbb96f81bd29ee6cbda1db39726)
- [VirusTotal report for the Windows installer](https://www.virustotal.com/gui/file/9d779cb320c40d471b96d55ce1c82bbbece9014d4ac1e8d937e7ce2ed9d43ee9)
