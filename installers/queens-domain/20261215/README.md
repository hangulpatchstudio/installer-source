# Queen's Domain Korean patch for Windows · 20261215

[Official release](https://hangulpatchstudio.com/g/queens-domain) · [Download ZIP](https://hangulpatchstudio.com/dl/177) · [VirusTotal ZIP report](https://www.virustotal.com/gui/file/42977ec91c8da8df38321aa64474a0ddd402322b63eaaa68b877c925b6f383ef)

For Steam build 27377132, game 1.01.08, Korean translation review round 6.

The Windows wizard (installer.py) calls engine.py for installation and removal. The embedded Python bytecode was compared with these sources. The build used CPython 3.13.17, Tkinter and PyInstaller 6.21.0 in one-file windowed mode with the banner and payload bundled as data files. The ZIP also contains the Deck installation entry point.

The Deck entry point uses Python 3 standard libraries. The runtime uses [UE4SS v3.0.1-1212-gd4aebbf0](https://github.com/UE4SS-RE/RE-UE4SS) and [Hahmlet](https://github.com/google/fonts/tree/main/ofl/hahmlet). The payload, artwork and game assets are outside this source snapshot. These scripts alone cannot recreate the release ZIP.

## SHA-256

    42977ec91c8da8df38321aa64474a0ddd402322b63eaaa68b877c925b6f383ef  QueensDomain_Korean_20261215.zip
    37caef7fb1138669174a60a10a5f5261a904019e9ad67b7d2301f0f1ccd2eb07  QueensDomain_Korean_Setup.exe
