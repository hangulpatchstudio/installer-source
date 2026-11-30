# Windows installer build

[`installer.spec`](installer.spec) is the saved release PyInstaller configuration with paths adapted for this repository. It bundles the [installer entry point](../windows/installer.py) and the [installation and removal engine](../windows/engine.py). The one-file Windows GUI build requests administrator privileges through its executable manifest.

## Build inputs

The [official ZIP](https://hangulpatchstudio.com/dl/147) contains `payload.zip` and `ProbablyStolen_한글패치설치.exe`. The shipped EXE also contains the files below. Place the listed inputs in a local directory and verify their SHA-256 values. You can extract the resources from the shipped EXE with [`pyi-archive_viewer`](https://pyinstaller.org/en/v6.21.0/advanced-topics.html#using-pyi-archive-viewer), which reads the embedded archive without launching the installer.

| Input | SHA-256 |
| --- | --- |
| `payload.zip` | `78bdff5702b54981f8e12dac4be21413d17396a4dcd61235e354a61ebbcb2330` |
| `banner.png` | `b66ed3e1b9cfb3bbb5249744524c06def25a7467477d824502fca96421bbf63b` |
| `icon.ico` | `054cb743a84385cd345175a070c34da320dc9f413fc4f494c701259e8df27ddb` |

## Build the executable

Use CPython 3.13.17 on Windows x64 with Tcl/Tk. Run these commands from the release directory containing `windows` and `build`.

```powershell
python -m pip install pyinstaller==6.21.0 pyinstaller-hooks-contrib==2026.8
$env:HPS_INSTALLER_INPUTS = 'C:\path\to\verified-inputs'
python -m PyInstaller --noconfirm --distpath .\out\dist --workpath .\out\work .\build\installer.spec
```

A verification build from this spec matched the official EXE’s embedded installer and engine bytecode, input resources, and Windows privilege setting.

[SHA256SUMS.txt](../SHA256SUMS.txt) identifies the official published EXE. Compare a locally built EXE to that checksum before claiming byte-for-byte reproduction. Build environment details can affect the resulting bytes.
