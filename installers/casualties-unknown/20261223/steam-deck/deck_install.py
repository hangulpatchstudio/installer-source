"""캐쥬얼티스 언노운 installer shared by the Windows wizard and the Steam Deck adapter.

Adapted from the hash/ownership rules in amazingwizard/installer/engine.py.
This is the Windows Steam build, including on Proton. All writes stay inside the
selected game. A journal also lets the next attempt recover interrupted writes.
"""
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

APPID = 4576490
EXE = "CasualtiesUnknown.exe"
DATA = "CasualtiesUnknown_Data/Managed/Assembly-CSharp.dll"
STATE = ".hps-casualties-unknown"
RECORD = STATE + "/installed.json"
TRANSACTION = STATE + "/transaction"
ORIGINAL = STATE + "/original"
MODULES = ("CU",)
LOADER = {"winhttp.dll", "doorstop_config.ini", ".doorstop_version", "BepInEx/LICENSE_BepInEx.txt"}
LAUNCH = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'
GENERATED = {"BepInEx/cache/chainloader_typeloader.dat", "BepInEx/cache/harmony_interop_cache.dat",
             "BepInEx/config/BepInEx.cfg", "BepInEx/LogOutput.log",
             *("BepInEx/LogOutput.log." + str(i) for i in range(1, 6))}


def sha_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else sha_stream(stream)


def sha_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def safe(game, rel):
    name = PurePosixPath(rel)
    if (not name.parts or name.as_posix() != rel or name.is_absolute() or ":" in rel
            or "\\" in rel or ".." in name.parts or any(p.rstrip(" .") != p for p in name.parts)):
        raise ValueError("배포 파일 경로를 확인해 주세요.")
    dest = game.joinpath(*name.parts)
    if dest.resolve() != dest or not dest.is_relative_to(game):
        raise ValueError("게임 폴더에 연결된 경로가 있어 작업을 중지했습니다. " + rel)
    return dest


def allowed(rel):
    return (rel in LOADER or rel.startswith("BepInEx/core/")
            or any(rel.startswith(f"BepInEx/plugins/{mod}/") for mod in MODULES))


def kept_path(rel):
    """Where a file that belongs to another mod waits while ours is in its place."""
    return ORIGINAL + "/" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:32]


def is_game(game):
    return (game / EXE).is_file() and (game / DATA).is_file()


def running(game):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes as w

        class Proc(ctypes.Structure):
            _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                        ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                        ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
                        ("exe", w.WCHAR * 260)]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
        kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
        kernel.CloseHandle.argtypes = [w.HANDLE]
        kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        kernel.OpenProcess.restype = w.HANDLE
        kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Proc)]
        kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
        if snapshot == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            item = Proc()
            item.size = ctypes.sizeof(item)
            entry = kernel.Process32FirstW(snapshot, ctypes.byref(item))
            while entry:
                if item.exe.casefold() == EXE.casefold():
                    process = kernel.OpenProcess(0x1000, False, item.pid)
                    if not process:
                        return True
                    try:
                        path = ctypes.create_unicode_buffer(32768)
                        length = w.DWORD(len(path))
                        if not kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(length)):
                            return True
                        if Path(path.value).resolve() == game / EXE:
                            return True
                    finally:
                        kernel.CloseHandle(process)
                entry = kernel.Process32NextW(snapshot, ctypes.byref(item))
            return False
        finally:
            kernel.CloseHandle(snapshot)
    for cmdline in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if any(arg.replace(b"\\", b"/").rsplit(b"/", 1)[-1].lower() == EXE.lower().encode()
                   for arg in cmdline.read_bytes().split(b"\0")):
                return True
        except OSError:
            continue
    return False


@contextmanager
def exclusive(game):
    if not is_game(game):
        raise ValueError("CasualtiesUnknown.exe가 있는 스팀 게임 폴더를 선택해 주세요.")
    if running(game):
        raise ValueError("게임을 종료하고 다시 시도해 주세요.")
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        key = hashlib.sha256(str(game).casefold().encode()).hexdigest()
        handle = kernel.CreateMutexW(None, False, "Local\\HPS-CasualtiesUnknown-" + key)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if ctypes.get_last_error() == 183:
                raise ValueError("다른 설치 작업이 진행 중입니다.")
            yield
        finally:
            kernel.CloseHandle(handle)
    else:
        import fcntl
        handle = os.open(game, os.O_RDONLY)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(handle)


def read_record(game):
    path = safe(game, RECORD)
    if not path.exists():
        return {"files": {}, "dirs": [], "replaced": {}}
    result = json.loads(path.read_text("utf-8"))
    if result.get("appid") != APPID:
        raise ValueError("설치 기록이 이 게임의 기록과 일치하지 않습니다.")
    for rel, digest in result["files"].items():
        safe(game, rel)
        if not allowed(rel) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("한글패치 설치 기록이 손상되었습니다.")
    for rel, digest in result.setdefault("replaced", {}).items():
        if rel not in result["files"] or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("보관한 파일의 기록이 손상되었습니다.")
    for rel in result["dirs"]:
        safe(game, rel)
        if rel != "BepInEx" and not rel.startswith("BepInEx/"):
            raise ValueError("설치 폴더 기록이 올바르지 않습니다.")
    return result


def atomic_copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".hps-", dir=dest.parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        shutil.copyfile(source, name)
        os.replace(name, dest)
    finally:
        name.unlink(missing_ok=True)


def prune(game, dirs):
    for rel in sorted(set(dirs), key=lambda s: len(PurePosixPath(s).parts), reverse=True):
        directory = safe(game, rel)
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def recover(game):
    tx = safe(game, TRANSACTION)
    if not tx.exists():
        return
    journal = tx / "journal.json"
    if journal.exists() and not (tx / "committed").exists():
        entries = json.loads(journal.read_text("utf-8"))
        for i, rel in reversed(list(enumerate(entries["paths"]))):
            if (rel != RECORD and not allowed(rel) and rel not in GENERATED
                    and not re.fullmatch(re.escape(ORIGINAL) + "/[0-9a-f]{32}", rel)):
                raise ValueError("복구 기록에 알 수 없는 파일이 있습니다.")
            path = safe(game, rel)
            backup = safe(game, f"{TRANSACTION}/backup/{i}")
            if backup.is_file():
                atomic_copy(backup, path)
            else:
                path.unlink(missing_ok=True)
        prune(game, entries["new_dirs"])
    # Only remove files created by this transaction.
    for foldername in ["backup", "stage"]:
        folder = safe(game, TRANSACTION + "/" + foldername)
        if folder.is_dir():
            for file in folder.iterdir():
                if not file.name.isdecimal() or file.is_symlink() or not file.is_file():
                    raise ValueError("설치 임시 폴더에서 알 수 없는 파일을 발견했습니다.")
                file.unlink()
            folder.rmdir()
    for name in ("committed", "journal.json", "journal.tmp"):
        safe(game, TRANSACTION + "/" + name).unlink(missing_ok=True)
    tx.rmdir()
    prune(game, [ORIGINAL, STATE])


def new_parents(game, rels):
    result = set()
    for rel in rels:
        for p in PurePosixPath(rel).parents:
            if p.parts and p.parts[0] == "BepInEx" and not safe(game, p.as_posix()).exists():
                result.add(p.as_posix())
    return result


def commit(game, changes, new_dirs, fail_after=None):
    tx = safe(game, TRANSACTION)
    paths = list(changes)
    backups = tx / "backup"
    backups.mkdir()
    for i, rel in enumerate(paths):
        dest = safe(game, rel)
        if dest.exists():
            shutil.copyfile(dest, backups / str(i))
    tmp = tx / "journal.tmp"
    tmp.write_text(json.dumps({"paths": paths, "new_dirs": sorted(new_dirs)}), "utf-8")
    os.replace(tmp, tx / "journal.json")
    for i, rel in enumerate(paths, start=1):
        dest = safe(game, rel)
        if changes[rel] is None:
            dest.unlink(missing_ok=True)
        else:
            atomic_copy(changes[rel], dest)
        if fail_after == i:
            raise OSError("모의 쓰기 오류")
    (tx / "committed").touch()


def install(game, payload, log=print, fail_after=None, *, deck_override=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        old = read_record(game)
        tx = safe(game, TRANSACTION)
        changes, owned, replaced = {}, {}, dict(old["replaced"])
        try:
            stage = tx / "stage"
            stage.mkdir(parents=True)
            with zipfile.ZipFile(payload) as bundle:
                manifest = json.loads(bundle.read("manifest.json"))
                wanted = manifest["files"]
                names = bundle.namelist()
                if (manifest["appid"] != APPID or set(names) != {"manifest.json", *wanted}
                        or len({n.casefold() for n in names}) != len(names)):
                    raise ValueError("설치 자료의 파일 목록이 일치하지 않습니다.")
                for i, (rel, digest) in enumerate(wanted.items()):
                    if not allowed(rel) or not re.fullmatch("[0-9a-f]{64}", digest):
                        raise ValueError("허용하지 않는 설치 파일입니다. " + rel)
                    dest = safe(game, rel)
                    current = sha_file(dest) if dest.exists() else None
                    previous = old["files"].get(rel)
                    if current is not None and current not in (digest, previous):
                        # The Korean patch comes first. Another mod's version is kept and returns on removal.
                        copy = stage / str(len(wanted) + 1 + i)
                        shutil.copyfile(dest, copy)
                        changes[kept_path(rel)] = copy
                        replaced[rel] = current
                    if current is None or previous is not None or rel in replaced:
                        owned[rel] = digest
                    if current != digest:
                        nextfile = stage / str(i)
                        with bundle.open(rel) as source, nextfile.open("wb") as target:
                            shutil.copyfileobj(source, target)
                        if sha_file(nextfile) != digest:
                            raise ValueError("설치 파일 해시가 일치하지 않습니다. " + rel)
                        changes[rel] = nextfile
            for rel, previous in old["files"].items():
                if rel in wanted:
                    continue
                # A file this version no longer uses goes back to what it was; later edits stay.
                dest = safe(game, rel)
                original = safe(game, kept_path(rel)) if replaced.pop(rel, None) else None
                if dest.exists() and sha_file(dest) == previous:
                    changes[rel] = original if original and original.is_file() else None
                if original:
                    changes[kept_path(rel)] = None
            dirs = new_parents(game, owned)
            fresh_loader = old.get("fresh_loader", not (game / "BepInEx").exists() and not (game / "winhttp.dll").exists())
            result = {"appid": APPID, "version": manifest["version"], "variant": manifest["variant"],
                      "stage": manifest["stage"], "files": owned, "replaced": replaced, "fresh_loader": fresh_loader,
                      "dirs": sorted(set(old["dirs"]) | dirs)}
            # Capture the user's baseline only once. On updates Steam already
            # contains the override we added. For older receipts use loader
            # ownership to distinguish our installation from a borrowed loader.
            if "keep_user_override" in old:
                result["keep_user_override"] = old["keep_user_override"]
            elif "appid" in old:
                result["keep_user_override"] = "winhttp.dll" not in old["files"] and deck_override is not False
            elif deck_override is not None:
                result["keep_user_override"] = deck_override
            else:
                result["keep_user_override"] = "winhttp.dll" not in owned or "winhttp.dll" in replaced
            recfile = stage / str(len(wanted))
            recfile.write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
            changes[RECORD] = recfile
            commit(game, changes, dirs, fail_after)
        finally:
            recover(game)
        added = len(set(replaced) - set(old["replaced"]))
        if added:
            log(f"다른 모드가 쓰던 파일 {added}개를 보관하고 한글패치 파일로 바꿨습니다. 제거하면 되돌립니다.")
        log("한글패치를 설치했습니다.")
        return result


def generated_by_loader(path):
    if not path.is_file():
        return False
    if path.name == "BepInEx.cfg":
        # Hash the stock 5.4.23.5 settings, ignoring only platform newlines.
        # The stock Windows file contains *both* CRLF and LF in comment blocks.
        # Compare the normalized source to the hash of normalized stock bytes.
        default = "c6d0ed0992df62c51a6a57da3c3347ee988eec3943e25810c4ded6afdd2993f4"
        data = path.read_bytes().replace(b"\r\n", b"\n")
        return hashlib.sha256(data).hexdigest() == default
    if path.name.startswith("LogOutput.log"):
        with path.open("rb") as stream:
            first = stream.readline(1024)
        return b"BepInEx 5.4.23.5 - CasualtiesUnknown" in first
    return path.parent.name == "cache" and path.name in {"chainloader_typeloader.dat", "harmony_interop_cache.dat"}


def uninstall(game, log=print, fail_after=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        old = read_record(game)
        if not safe(game, RECORD).exists():
            return []
        external = False
        for rel in ("BepInEx/plugins", "BepInEx/patchers"):
            folder = safe(game, rel)
            if folder.exists():
                external |= any(p.suffix.casefold() == ".dll" and p.relative_to(game).as_posix() not in old["files"]
                                for p in folder.rglob("*"))
        changes, kept = {}, []
        # Mods installed later run on the loader we added. A loader that was here before returns as a whole.
        borrowed = "winhttp.dll" not in old["files"] or "winhttp.dll" in old["replaced"]
        for rel, previous in old["files"].items():
            dest = safe(game, rel)
            original = safe(game, kept_path(rel)) if rel in old["replaced"] else None
            if dest.exists() and sha_file(dest) != previous:
                kept.append(rel)
            elif original and original.is_file():
                changes[rel] = original
            elif dest.exists():
                if external and not borrowed and (rel in LOADER or rel.startswith("BepInEx/core/")):
                    kept.append(rel)
                else:
                    changes[rel] = None
            if original:
                changes[kept_path(rel)] = None
        cleanup_dirs = set(old["dirs"])
        if old.get("fresh_loader") and not external:
            for rel in sorted(GENERATED):
                dest = safe(game, rel)
                if generated_by_loader(dest):
                    changes[rel] = None
            cleanup_dirs.update({"BepInEx/config", "BepInEx/cache", "BepInEx/patchers"})
        changes[RECORD] = None
        safe(game, TRANSACTION).mkdir(parents=True)
        try:
            commit(game, changes, set(), fail_after)
        finally:
            recover(game)
        prune(game, cleanup_dirs)
        if kept:
            log(f"수정되었거나 다른 모드가 사용하는 파일 {len(kept)}개를 보존했습니다.")
        if old["replaced"]:
            log("보관해 둔 다른 모드 파일을 되돌렸습니다.")
        log("한글패치를 제거했습니다.")
        return kept

# build.py appends this adapter to the shared, standard-library-only engine.
def read_steam_keys(file):
    """Read the text KeyValues format Steam uses for local configuration."""
    root = {}
    stack = [root]
    key = None
    for match in re.finditer(r'//[^\r\n]*|"((?:\\.|[^"\\])*)"|([{}])', file.read_text("utf-8-sig", errors="replace")):
        quoted, brace = match.groups()
        if quoted is not None:
            value = re.sub(r'\\(["\\])', r'\1', quoted)
            if key is None:
                key = value.casefold()
            else:
                stack[-1][key] = value
                key = None
        elif brace == "{":
            if key is None:
                raise ValueError("Steam VDF")
            child = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        elif brace == "}":
            if len(stack) == 1 or key is not None:
                raise ValueError("Steam VDF")
            stack.pop()
    if len(stack) != 1 or key is not None:
        raise ValueError("Steam VDF")
    return root


def previous_override(steam_root):
    """Read only this game's per-user Steam setting, before the plugin edits it.

    The supplied root can be a secondary Steam library. Decky's HOME is the
    Steam user, including when the backend service itself runs as root.
    """
    roots = [Path(steam_root)] if steam_root else []
    if os.name != "nt":
        roots += [Path.home() / ".local/share/Steam", Path.home() / ".steam/steam"]
    for root in dict.fromkeys(roots):
        userdata = root / "userdata"
        if not userdata.is_dir():
            continue
        try:
            profiles = [p for p in userdata.iterdir() if p.name.isdecimal() and p.is_dir()]
            if len(profiles) == 1:
                profile = profiles[0]
            else:
                accounts = read_steam_keys(root / "config/loginusers.vdf")["users"]
                recent = [int(k) & 0xffffffff for k, v in accounts.items()
                          if k.isdecimal() and isinstance(v, dict) and v.get("mostrecent") == "1"]
                if len(recent) != 1:
                    continue
                profile = userdata / str(recent[0])
            data = read_steam_keys(profile / "config/localconfig.vdf")
            apps = data["userlocalconfigstore"]["software"]["valve"]["steam"]["apps"]
            line = apps.get(str(APPID), {}).get("launchoptions", "")
        except (OSError, KeyError, ValueError, TypeError, AttributeError):
            continue
        for match in re.finditer(r'(?:^|\s)WINEDLLOVERRIDES=(?:"([^"]*)"|([^\s]+))', line):
            parts = (match[1] if match[1] is not None else match[2]).split(";")
            if any(part.strip() == "winhttp=n,b" for part in parts):
                return True
        return False
    return None


def deck_main():
    import argparse

    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    for action in ("install", "uninstall", "status"):
        actions.add_argument("--" + action, action="store_true")
    parser.add_argument("--game", required=True)
    parser.add_argument("--steam-root")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--yes", action="store_true")
    args, _ = parser.parse_known_args()
    game = Path(args.game).resolve()
    try:
        if args.status:
            installed = safe(game, RECORD).is_file()
            blocked = ""
            if not is_game(game):
                blocked = "캐쥬얼티스 언노운의 스팀 설치 폴더를 확인해 주세요."
            elif running(game):
                blocked = "게임을 종료한 뒤 다시 시도해 주세요."
            receipt = read_record(game) if installed else {}
            result = {"ok": True, "installed": installed or safe(game, TRANSACTION).is_dir(),
                      "blocked": blocked, "version": receipt.get("version", ""), "code": "", "notes": []}
        elif not args.yes:
            raise ValueError("설치 또는 제거에는 --yes가 필요합니다.")
        elif args.install:
            here = Path(__file__).resolve().parent
            manifest = json.loads((here / "manifest.json").read_text("utf-8"))
            payload = here / "payload.zip"
            if sha_file(payload) != manifest["payload_sha256"]:
                raise ValueError("설치 자료가 손상되었습니다. 배포물을 다시 내려받아 주세요.")
            print("@hps progress 15 설치 자료 확인", flush=True)
            receipt = install(game, payload, deck_override=previous_override(args.steam_root))
            files = [{"path": rel, "before": receipt["replaced"].get(rel), "after": h, "on_change": "keep",
                      **({"backup": kept_path(rel)} if rel in receipt["replaced"] else {})}
                     for rel, h in receipt["files"].items()]
            print("@hps progress 100 설치 완료", flush=True)
            result = {"ok": True, "version": receipt["version"], "launch_line": LAUNCH,
                      "notes": ["스팀에서 실행하면 한국어로 시작합니다."], "warnings": [],
                      "receipt": {"markers": [RECORD], "files": files, "cleanup": [RECORD]}}
            if receipt["keep_user_override"]:
                result["launch_keep"] = 'WINEDLLOVERRIDES="winhttp=n,b"'
        else:
            kept = uninstall(game)
            notes = [f"사용자 수정 또는 다른 모드와 공유하는 파일 {len(kept)}개를 보존했습니다."] if kept else []
            result = {"ok": True, "notes": notes, "warnings": []}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        result = {"ok": False, "error": str(exc), "code": "install_failed"}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(deck_main())
