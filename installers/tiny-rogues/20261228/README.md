# Tiny Rogues Korean patch for Steam alpha · 20261228

This installer targets **Steam branch alpha**, tested with build 27722554 (0.3.0-alpha v12). The standard edition has a separate patch.
[Release ZIP](https://hangulpatchstudio.com/dl/204) · [Game page](https://hangulpatchstudio.com/g/tiny-rogues)

## SHA-256

```text
888ef8a9a2d6d4f44d00a0572c04b77cb87b1b6e89b6f060a514f0c199205d7d  tiny-rogues-alpha-20261228.zip
66f545b53903f0f68f7115f0057e853f00a91265a5594b3f26a750e32a1a3a46  TinyRogues_Alpha_Korean_Setup.exe
```

At publication [VirusTotal for the ZIP](https://www.virustotal.com/gui/file/888ef8a9a2d6d4f44d00a0572c04b77cb87b1b6e89b6f060a514f0c199205d7d) reported 1 detections among 57 verdicts. [The Windows installer](https://www.virustotal.com/gui/file/66f545b53903f0f68f7115f0057e853f00a91265a5594b3f26a750e32a1a3a46) had 3 detections among 67 verdicts. The cause is unconfirmed. Keep security protections enabled and stop installation if your antivirus blocks it.

## Build and verification

Windows x64, Python 3.13.17, PyInstaller 6.21.0 with hooks 2026.8. The installer was built in the source directory using the following options, with PYTHONHASHSEED=0 and SOURCE_DATE_EPOCH=1798383600.

```
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name TinyRogues_Alpha_Korean_Setup --add-data banner.png:. --icon icon.ico installer.py
```

The two Python modules are the exact inputs to this build. Their compiled code objects were checked against the boot archive and embedded PYZ. The included Steam Deck script is byte-identical to the copy in the ZIP and uses the Python standard library. The original banner and icon, translated materials, font, loader and generated interop data are excluded from this source repository. The installer verifies the adjacent runtime_payload.zip against SHA-256 `ce8594ba0d8920763ead0a4d7313f3745d80f97ea27d0bf5c2f05a1878ec36e9` and verifies each file in its manifest. The installer checks the Steam branch when available. Game build numbers and changes to the English file do not prevent installation. For a changed language file, the plugin matches the current section, key, form and source text. It preserves new or changed entries in English. Structural game changes may still require a patch update. Uninstall via the same installer before switching branches.

Components include [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.21.0), Python with Tcl/Tk, [BepInEx Unity IL2CPP win-x64 6.0.0-be.785](https://builds.bepinex.dev/projects/bepinex_be) (6abdba47, .NET runtime 6.0.7), interop files generated for Unity 2022.3.62f2, the custom TR.Ko plugin and [NeoDunggeunmo 1.601](https://github.com/neodgm/neodgm) under OFL. Hashes identify the published files. Independent builds may differ.
