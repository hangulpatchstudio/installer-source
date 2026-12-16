# Queen's Domain Korean patch for Windows and Steam Deck · 20261216

[Official release](https://hangulpatchstudio.com/g/queens-domain) · [Download ZIP](https://hangulpatchstudio.com/dl/179) · [VirusTotal ZIP report](https://www.virustotal.com/gui/file/aeb4bc895ea9c10399d2c8127d4fcd407ff58f8c4d5d12dc8d70fb782d0b8882)

For Steam build 27403092, game 1.01.08a, Korean translation review round 6.

The Windows wizard (installer.py) calls engine.py for installation and removal. The embedded Python bytecode was compared with these sources. The build used CPython 3.13.17, Tkinter and PyInstaller 6.21.0 in one-file windowed mode with the banner and payload bundled as data files. The installer uses its embedded Windows payload. For Steam Deck via Proton, the plugin uses deck_install.py and the outer payload.zip with the Deck language restoration fix. Both paths install the same Korean translation and title credit.

The Deck entry point uses Python 3 standard libraries. The runtime uses [UE4SS v3.0.1-1212-gd4aebbf0](https://github.com/UE4SS-RE/RE-UE4SS) and [Hahmlet](https://github.com/google/fonts/tree/main/ofl/hahmlet). The payload, artwork and game assets are outside this source snapshot. These scripts alone cannot recreate the release ZIP.

## SHA-256

    aeb4bc895ea9c10399d2c8127d4fcd407ff58f8c4d5d12dc8d70fb782d0b8882  QueensDomain_Korean_20261216.zip
    6239bf69ccff72d7912f24c9382a14994df8c1ec3726aaf3b7f02212b502e118  QueensDomain_Korean_Setup.exe
