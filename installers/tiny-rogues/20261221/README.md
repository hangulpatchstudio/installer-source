# Tiny Rogues Korean patch for Steam alpha · 20261221

This installer targets **Steam branch alpha**, tested with build 27557577 (0.3.0-alpha v6). The standard edition has a separate patch.
[Release ZIP](https://hangulpatchstudio.com/dl/191) · [Game page](https://hangulpatchstudio.com/g/tiny-rogues)

## SHA-256

```text
e472170b1ea21bbc34f50f3fd4af738539ceba21a3088e7d795c6eef31433577  tiny-rogues-alpha-20261221.zip
ec8d118d1b1b18c91e352917c23cdc8b9772d1b6b7d61ceaf27df99020c19288  TinyRogues_Alpha_Korean_Setup.exe
```

At publication [VirusTotal for the ZIP](https://www.virustotal.com/gui/file/e472170b1ea21bbc34f50f3fd4af738539ceba21a3088e7d795c6eef31433577) reported 4 detections among 59 verdicts. [The Windows installer](https://www.virustotal.com/gui/file/ec8d118d1b1b18c91e352917c23cdc8b9772d1b6b7d61ceaf27df99020c19288) had 3 detections among 68 verdicts. The cause is unconfirmed. Keep security protections enabled and stop installation if your antivirus blocks it.

## Build and verification

Windows x64, Python 3.13.17, PyInstaller 6.21.0 with hooks 2026.8. The installer was built in the source directory using the following options.

```
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name TinyRogues_Alpha_Korean_Setup --add-data banner.png:. installer.py
```

The two Python modules are the exact inputs to this build. Their compiled code objects were checked against the boot archive and embedded PYZ. The included Steam Deck script is byte-identical to the copy in the ZIP and uses the Python standard library. The original banner, translated materials, font, loader and generated interop data are excluded from this source repository. The installer verifies the adjacent runtime_payload.zip against SHA-256 `4c64136217bb3229d8399c7b44be51d635a1b6ebdec6196f89c5eead9b600cd8` and verifies each file in its manifest. The installer checks the Steam branch when available. Game build numbers and changes to the English file do not prevent installation. For a changed language file, the plugin matches the current section, key, form and source text. It preserves new or changed entries in English. Structural game changes may still require a patch update. Uninstall via the same installer before switching branches.

Components include [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.21.0), Python with Tcl/Tk, [BepInEx Unity IL2CPP win-x64 6.0.0-be.785](https://builds.bepinex.dev/projects/bepinex_be) (6abdba47, .NET runtime 6.0.7), interop files generated for Unity 2022.3.62f2, the custom TR.Ko plugin and [NeoDunggeunmo 1.601](https://github.com/neodgm/neodgm) under OFL. Hashes identify the published files. Independent builds may differ.
