# Windows installer build

[`installer.spec`](installer.spec) is the saved release PyInstaller configuration with paths adapted for this repository. It bundles the [installer entry point](../windows/installer.py) and the [installation and removal engine](../windows/engine.py). The one-file Windows GUI build requests administrator privileges through its executable manifest.

## Build inputs

The [official ZIP](https://hangulpatchstudio.com/dl/199) contains `payload.zip` and `ProbablyStolen_한글패치설치.exe`. The shipped EXE also contains the files below. Place the listed inputs in a local directory and verify their SHA-256 values. You can extract the resources from the shipped EXE with [`pyi-archive_viewer`](https://pyinstaller.org/en/v6.21.0/advanced-topics.html#using-pyi-archive-viewer), which reads the embedded archive without launching the installer.

| Input | SHA-256 |
| --- | --- |
| `payload.zip` | `205045d9eab728e9ac9722da0628dd36593ec72e2bc936a71a25ca24f6d2fbf2` |
| `banner.png` | `55e66bbac9953e854aeb1c595ca6ad7cbf380e6ee04444d59f8d5b0334309d23` |
| `icon.ico` | `1c07c63b8171d94eeeaac558fecb32172e0e16bd72f0895b38c206749fb2da9c` |

## Build the executable

Use CPython 3.13.17 on Windows x64 with Tcl/Tk. Run these commands from the release directory containing `windows` and `build`.

```powershell
python -m pip install pyinstaller==6.21.0 pyinstaller-hooks-contrib==2026.8
$env:HPS_INSTALLER_INPUTS = 'C:\path\to\verified-inputs'
$env:PYTHONHASHSEED = '0'
$env:SOURCE_DATE_EPOCH = '1798038000'
python -m PyInstaller --noconfirm --distpath .\out\dist --workpath .\out\work .\build\installer.spec
```

[`version_info.txt`](version_info.txt) sets the publisher, product, and version fields shown in the file properties. `SOURCE_DATE_EPOCH` fixes the build time to midnight (KST) on the release date.

A verification build with these inputs and settings reproduced the official EXE byte for byte.

[SHA256SUMS.txt](../SHA256SUMS.txt) identifies the official published EXE. Compare a locally built EXE to that checksum before claiming byte-for-byte reproduction. Build environment details can affect the resulting bytes.
