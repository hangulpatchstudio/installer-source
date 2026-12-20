# Tiny Rogues Korean patch for Steam alpha · 20261220_02

This installer targets **Steam branch alpha**, build 27540427 (0.3.0-alpha v5). The standard edition has a separate patch.
[Release ZIP](https://hangulpatchstudio.com/dl/189) · [Game page](https://hangulpatchstudio.com/g/tiny-rogues)

## SHA-256

```text
576353c88dd8e136867f2addbd2a2b5909bb64aba835aedbb6997111f215d0ea  tiny-rogues-alpha-20261220_02.zip
51abac18872350a9a956980fc55af0f1f2dfc68c7a019cbcf13380b131034230  TinyRogues_Alpha_Korean_Setup.exe
```

At publication [VirusTotal for the ZIP](https://www.virustotal.com/gui/file/576353c88dd8e136867f2addbd2a2b5909bb64aba835aedbb6997111f215d0ea) reported 5 detections among 60 verdicts. [The Windows installer](https://www.virustotal.com/gui/file/51abac18872350a9a956980fc55af0f1f2dfc68c7a019cbcf13380b131034230) had 5 among 69, including Microsoft. The cause is unconfirmed. Keep security protections enabled and stop installation if your antivirus blocks it.

## Build and verification

Windows x64, Python 3.13.17, PyInstaller 6.21.0 with hooks 2026.8. The installer was built in the source directory using the following options.

```
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name TinyRogues_Alpha_Korean_Setup --add-data banner.png:. installer.py
```

The two Python modules are the exact inputs to this build. Their compiled code objects were checked against the boot archive and embedded PYZ. The included Steam Deck script is byte-identical to the copy in the ZIP and uses the Python standard library. The original banner, translated materials, font, loader and generated interop data are excluded from this source repository. The installer verifies the adjacent runtime_payload.zip against SHA-256 `81bda37db19c1117172424fd6b3dd783fe9b7c65faf11611eb395b5bfbc1b7e9` and verifies each file in its manifest. The installer checks the Steam branch when its manifest exists and the English language table before writing. Uninstall via the same installer before switching branches.

Components include [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.21.0), Python with Tcl/Tk, [BepInEx Unity IL2CPP win-x64 6.0.0-be.785](https://builds.bepinex.dev/projects/bepinex_be) (6abdba47, .NET runtime 6.0.7), interop files generated for Unity 2022.3.62f2, the custom TR.Ko plugin and [NeoDunggeunmo 1.601](https://github.com/neodgm/neodgm) under OFL. Hashes identify the published files. Independent builds may differ.
