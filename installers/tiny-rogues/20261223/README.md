# Tiny Rogues Korean patch for Steam alpha · 20261223

This installer targets **Steam branch alpha**, tested with build 27606871 (0.3.0-alpha v8). The standard edition has a separate patch.
[Release ZIP](https://hangulpatchstudio.com/dl/193) · [Game page](https://hangulpatchstudio.com/g/tiny-rogues)

## SHA-256

```text
71a7db2ba2ff6d9da6c84ccafea363b35edcacd9140e5fb8196f056cafe37fea  tiny-rogues-alpha-20261223.zip
842a7317a68b77955b98264b2ac3996ef8075413b7f9e73b0924ee72864778bc  TinyRogues_Alpha_Korean_Setup.exe
```

At publication [VirusTotal for the ZIP](https://www.virustotal.com/gui/file/71a7db2ba2ff6d9da6c84ccafea363b35edcacd9140e5fb8196f056cafe37fea) reported 3 detections among 61 verdicts. [The Windows installer](https://www.virustotal.com/gui/file/842a7317a68b77955b98264b2ac3996ef8075413b7f9e73b0924ee72864778bc) had 2 detections among 70 verdicts. The cause is unconfirmed. Keep security protections enabled and stop installation if your antivirus blocks it.

## Build and verification

Windows x64, Python 3.13.17, PyInstaller 6.21.0 with hooks 2026.8. The installer was built in the source directory using the following options, with PYTHONHASHSEED=0 and SOURCE_DATE_EPOCH=1797951600.

```
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name TinyRogues_Alpha_Korean_Setup --add-data banner.png:. --version-file version.txt installer.py
```

The two Python modules are the exact inputs to this build. Their compiled code objects were checked against the boot archive and embedded PYZ. The included Steam Deck script is byte-identical to the copy in the ZIP and uses the Python standard library. The original banner, translated materials, font, loader and generated interop data are excluded from this source repository. The installer verifies the adjacent runtime_payload.zip against SHA-256 `8238cd09858fc60d2040ffff356dd4f62ddcb9a9d2945874612a4ff51a4c2791` and verifies each file in its manifest. The installer checks the Steam branch when available. Game build numbers and changes to the English file do not prevent installation. For a changed language file, the plugin matches the current section, key, form and source text. It preserves new or changed entries in English. Structural game changes may still require a patch update. Uninstall via the same installer before switching branches.

Components include [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.21.0), Python with Tcl/Tk, [BepInEx Unity IL2CPP win-x64 6.0.0-be.785](https://builds.bepinex.dev/projects/bepinex_be) (6abdba47, .NET runtime 6.0.7), interop files generated for Unity 2022.3.62f2, the custom TR.Ko plugin and [NeoDunggeunmo 1.601](https://github.com/neodgm/neodgm) under OFL. Hashes identify the published files. Independent builds may differ.
