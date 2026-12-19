# Tiny Rogues Korean patch for Steam alpha · 20261220

This installer targets **Steam branch alpha**, build 27520478 (0.3.0-alpha v3). The standard edition has a separate patch.
[Release ZIP](https://hangulpatchstudio.com/dl/188) · [Game page](https://hangulpatchstudio.com/g/tiny-rogues)

## SHA-256

```text
5465a61eb3d44d0b468050260d1f4fe2722757a5acb8e823dc873ecadaea759b  tiny-rogues-alpha-20261220.zip
293d12c4f8b4348bb5f3dfcd366d526bb73adafb690f0030ad71f89fe5343ece  TinyRogues_Alpha_Korean_Setup.exe
```

At publication [VirusTotal for the ZIP](https://www.virustotal.com/gui/file/5465a61eb3d44d0b468050260d1f4fe2722757a5acb8e823dc873ecadaea759b) reported 4 detections among 60 verdicts. [The Windows installer](https://www.virustotal.com/gui/file/293d12c4f8b4348bb5f3dfcd366d526bb73adafb690f0030ad71f89fe5343ece) had 5 among 69, including Microsoft. The cause is unconfirmed. Keep security protections enabled and stop installation if your antivirus blocks it.

## Build and verification

Windows x64, Python 3.13.17, PyInstaller 6.21.0 with hooks 2026.8. The installer was built in the source directory using the following options.

```
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name TinyRogues_Alpha_Korean_Setup --add-data banner.png:. installer.py
```

The two Python modules are the exact inputs to this build. Their compiled code objects were checked against the boot archive and embedded PYZ. The included Steam Deck script is byte-identical to the copy in the ZIP and uses the Python standard library. The original banner, translated materials, font, loader and generated interop data are excluded from this source repository. The installer verifies the adjacent runtime_payload.zip against SHA-256 `8295bf102c4b29aed75a0d51aeef2a5472955a8fb6375ad0fd62568e561fcab4` and verifies each file in its manifest. The installer checks the Steam branch when its manifest exists and the English language table before writing. Uninstall via the same installer before switching branches.

Components include [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.21.0), Python with Tcl/Tk, [BepInEx Unity IL2CPP win-x64 6.0.0-be.785](https://builds.bepinex.dev/projects/bepinex_be) (6abdba47, .NET runtime 6.0.7), interop files generated for Unity 2022.3.62f2, the custom TR.Ko plugin and [NeoDunggeunmo 1.601](https://github.com/neodgm/neodgm) under OFL. Hashes identify the published files. Independent builds may differ.
