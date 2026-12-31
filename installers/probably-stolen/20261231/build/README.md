# Windows installer build

[`installer.spec`](installer.spec) is the saved release PyInstaller configuration with paths adapted for this repository. It bundles the [installer entry point](../windows/installer.py) and the [installation and removal engine](../windows/engine.py). The one-file Windows GUI build requests administrator privileges through its executable manifest.

## Build inputs

The [official ZIP](https://hangulpatchstudio.com/dl/210) contains `payload.zip` and `ProbablyStolen_한글패치설치.exe`. The shipped EXE also contains the files below. Place the listed inputs in a local directory and verify their SHA-256 values. You can extract the resources from the shipped EXE with [`pyi-archive_viewer`](https://pyinstaller.org/en/v6.21.0/advanced-topics.html#using-pyi-archive-viewer), which reads the embedded archive without launching the installer.

| Input | SHA-256 |
| --- | --- |
| `payload.zip` | `245559d6fa7a9a6e6a96531d713d49a8c561bdd8f59286fdb49d1f5446ee9686` |
| `banner.png` | `70fe10d4b9885f5ed85648d731ec5084f88d8132a152b159aeaaa2b7d402780b` |
| `icon.ico` | `3af9d8db1b301a9dfbcfb35ca1d01c13b7c7b909a1308ee2fd09ecdfaead2a3d` |

## Build the executable

Use CPython 3.13.17 on Windows x64 with Tcl/Tk. Run these commands from the release directory containing `windows` and `build`.

```powershell
python -m pip install pyinstaller==6.21.0 pyinstaller-hooks-contrib==2026.8
$env:HPS_INSTALLER_INPUTS = 'C:\path\to\verified-inputs'
$env:PYTHONHASHSEED = '0'
$env:SOURCE_DATE_EPOCH = '1798686000'
python -m PyInstaller --noconfirm --distpath .\out\dist --workpath .\out\work .\build\installer.spec
```

[`version_info.txt`](version_info.txt) sets the publisher, product, and version fields shown in the file properties. `SOURCE_DATE_EPOCH` fixes the build time to noon (KST) on the release date.

A verification build with these inputs and settings reproduced the official EXE byte for byte.

[SHA256SUMS.txt](../SHA256SUMS.txt) identifies the official published EXE. Compare a locally built EXE to that checksum before claiming byte-for-byte reproduction. Build environment details can affect the resulting bytes.
