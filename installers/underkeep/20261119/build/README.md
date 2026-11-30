# Windows installer build

[`installer.spec`](installer.spec) is the saved release PyInstaller configuration with paths adapted for this repository. It bundles the [installer entry point](../windows/installer.py) and the [installation and removal engine](../windows/engine.py). The one-file Windows GUI build starts with the privileges of the caller.

## Build inputs

The [official ZIP](https://hangulpatchstudio.com/dl/142) contains `payload.zip` and `Underkeep_Korean_Setup.exe`. The shipped EXE also contains the files below. Place the listed inputs in a local directory and verify their SHA-256 values. You can extract the resources from the shipped EXE with [`pyi-archive_viewer`](https://pyinstaller.org/en/v6.21.0/advanced-topics.html#using-pyi-archive-viewer), which reads the embedded archive without launching the installer.

| Input | SHA-256 |
| --- | --- |
| `payload.zip` | `81a96d18c51c8b1961d3a71804f616f88f3c9e14409164e872b54d069bd424be` |
| `steam-header.jpg` | `a065ef45fae562241d8f72247be7e8cb347384b169f5e636967412bf58a98e00` |

## Build the executable

Use CPython 3.13.17 on Windows x64 with Tcl/Tk. Run these commands from the release directory containing `windows` and `build`.

```powershell
python -m pip install pyinstaller==6.21.0 pyinstaller-hooks-contrib==2026.8 Pillow==13.0.0
$env:HPS_INSTALLER_INPUTS = 'C:\path\to\verified-inputs'
python -m PyInstaller --noconfirm --distpath .\out\dist --workpath .\out\work .\build\installer.spec
```

A verification build from this spec matched the official EXE’s embedded installer and engine bytecode, input resources, and Windows privilege setting.

[SHA256SUMS.txt](../SHA256SUMS.txt) identifies the official published EXE. Compare a locally built EXE to that checksum before claiming byte-for-byte reproduction. Build environment details can affect the resulting bytes.
