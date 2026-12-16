"""PC Game Pass detection and first-run cache for Blue Prince."""
from pathlib import Path
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile

IDENTITY = "RawFury.BluePrince"
METADATA = "BLUE PRINCE_Data/il2cpp_data/Metadata/global-metadata.dat"
ARCHIVE = "gamepass_bootstrap.zip"
SETTINGS = {
    "UpdateInteropAssemblies": "true",
    "PreloadIL2CPPInteropAssemblies": "false",
    "UnityBaseLibrariesSource": "https://unity.bepinex.dev/libraries/{VERSION}.zip",
}


def is_xbox(game):
    try:
        identity = ET.parse(game / "MicrosoftGame.Config").find("Identity")
        return identity is not None and identity.get("Name") == IDENTITY
    except (OSError, ET.ParseError):
        return False


def discover():
    if os.name != "nt":
        return []
    import ctypes
    drives = ctypes.windll.kernel32.GetLogicalDrives()
    games = []
    for index in range(26):
        if not drives & (1 << index):
            continue
        drive = Path(f"{chr(65 + index)}:/")
        if ctypes.windll.kernel32.GetDriveTypeW(str(drive)) != 3:
            continue
        root = drive / "XboxGames"
        try:
            data = (drive / ".GamingRoot").read_bytes()
            if data[:4] == b"RGBX":
                name = data[8:].decode("utf-16-le").split("\0")[0].strip("\\/")
                if name and not Path(name).anchor and ".." not in Path(name).parts:
                    root = drive / name
        except (OSError, UnicodeError):
            pass
        for cfg in root.glob("*/Content/MicrosoftGame.Config"):
            if is_xbox(cfg.parent) and (cfg.parent / METADATA).is_file():
                games.append(cfg.parent)
    return games


def cache_path(name):
    return bool(re.fullmatch(r"BepInEx/(?:interop/[\w.\-]+\.(?:dll|db|txt)|unity-libs/[\w.\-]+\.(?:dll|zip))", name))


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def seed_files(game, path, expected):
    if file_hash(path) != expected:
        raise ValueError("게임패스용 설치 자료가 손상되었습니다. ZIP을 다시 풀어 주세요.")
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        files = manifest["files"]
        if len(archive.namelist()) != len(files) + 1 or set(archive.namelist()) != {"manifest.json", *files}:
            raise ValueError("게임패스용 설치 자료 목록이 다릅니다.")
        known_build = all(file_hash(game / name) == manifest["game"][name] for name in ("GameAssembly.dll", METADATA))
        for name, checksum in files.items():
            if not cache_path(name):
                raise ValueError("허용하지 않는 게임 연결 파일입니다.")
            # On a new game build BepInEx generates its own matching wrappers.
            # Existing caches (including those shared with other mods) take precedence.
            if name.startswith("BepInEx/interop/") and not known_build:
                continue
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != checksum:
                raise ValueError("게임 연결 파일의 해시가 다릅니다.")
            yield name, checksum, data


def loader_config(data, restore=None):
    """Edit only our IL2CPP keys. Keep comments and settings owned by other mods."""
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    lines = data.splitlines(keepends=True)
    section = next((i for i, line in enumerate(lines) if line.strip() == b"[IL2CPP]"), None)
    if section is None:
        if restore is not None:
            return data, {}
        if lines and not lines[-1].endswith(b"\n"):
            lines[-1] += newline
        section = len(lines)
        lines.append(b"[IL2CPP]" + newline)
    end = next((i for i in range(section + 1, len(lines)) if lines[i].lstrip().startswith(b"[")), len(lines))
    before = {}
    for key, desired in SETTINGS.items():
        raw = key.encode()
        i = next((n for n in range(section + 1, end) if lines[n].partition(b"=")[0].strip() == raw), None)
        value = lines[i].partition(b"=")[2].strip().decode("utf8") if i is not None else None
        before[key] = value
        if restore is not None:
            if key not in restore or value != desired:
                continue
            desired = restore[key]
        if value == desired:
            continue
        if desired is None:
            del lines[i]
            end -= 1
        elif i is None:
            lines.insert(end, raw + b" = " + desired.encode() + newline)
            end += 1
        else:
            lines[i] = raw + b" = " + desired.encode() + newline
    if restore is not None and end == section + 1:
        del lines[section]
    return b"".join(lines), before
