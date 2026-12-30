# Starsand Island Korean language pack · 20261230

[Official download page](https://hangulpatchstudio.com/g/starsand-island) · [Official ZIP](https://hangulpatchstudio.com/dl/206) · [GitHub ZIP](https://github.com/hangulpatchstudio/starsand-island/releases/download/20261230/starsand-island-20261230-exe.zip) · [SHA-256 checksums](SHA256SUMS.txt)

This release contains **no Windows installer or other Windows executable**. On Windows, extract the outer archive and import the intact `HPS-STARSAND-ISLAND-KOREAN.mod.zip` through the game's language settings. Enable mods and select [M] 한국어. The game loads the translations and fonts through its official MOD format.

| File | SHA-256 | VirusTotal |
|---|---|---|
| `starsand-island-20261230-mod.zip` | `481fa076a70f5f0327c6d3b5d82bbab98642e7b634714f290afaaab26c0219a7` | [ZIP report](https://www.virustotal.com/gui/file/481fa076a70f5f0327c6d3b5d82bbab98642e7b634714f290afaaab26c0219a7) |
| `starsand-island-20261230/HPS-STARSAND-ISLAND-KOREAN.mod.zip` | `5d9835f46ea2f4dc98f6a8eea06f5de961c9c3c48dfe938abf8450adbd01d6ba` | [Language pack report](https://www.virustotal.com/gui/file/5d9835f46ea2f4dc98f6a8eea06f5de961c9c3c48dfe938abf8450adbd01d6ba) |
| [deck_install.py](steam-deck/deck_install.py) | `ffa88cf7b61be1b49b7655021dd5fe39ac6a55ef8f34fbcc4f0d0ebf7f6bd474` | Included in the outer ZIP |

## Build and verification

Steam build 27757019, game update 1.12.7125. The pack contains 123,103 entries and includes the original NEXON Bazzi font (© NEXON Korea Corporation). The MOD contains seven JSON files and two fonts. The release archive was assembled with Python 3.13.17 and its standard zipfile library, storing the MOD intact and deflating the guide, font notice, manifest and script. No Windows installer build tools were used to produce this archive.

The GitHub mirror uses the historical Windows channel suffix `-exe.zip`. Its archive has the same SHA-256 as `starsand-island-20261230-mod.zip` and contains no EXE.

The only installation script is the Python standard-library helper included for plugin compatibility. The file here is byte-for-byte identical to the one in the ZIP and the script from release 20261217. The helper was checked using a simulated prefix. This release targets Steam on Windows. No Steam Deck hardware test was performed. Translation and game assets are excluded from this source directory.
