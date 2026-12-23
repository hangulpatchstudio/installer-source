"""레카(REKA) 한글패치 설치 엔진. PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다.

본보기: casualtiesunknown/release_build/engine.py(파일마다 주인을 가리고, 중간에 끊겨도 되돌린다).
게임 원본은 바꾸지 않는다. BepInEx 6 IL2CPP와 우리 플러그인 폴더만 넣고 해시로 기록해 제거 때 우리 것만 지운다.
게임이 업데이트되면 BepInEx가 첫 실행 때 interop을 새로 만든다. 그 자리(GENERATED)는 내용이 기록과 달라도 우리 것으로 본다.
"""
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile

APPID = 1737870
EXE = "Reka.exe"
DATA = "GameAssembly.dll"
INFO = "Reka_Data/app.info"
STATE = ".hps-reka"
RECORD = STATE + "/installed.json"
TRANSACTION = STATE + "/transaction"
ORIGINAL = STATE + "/original"
PLUGIN = "BepInEx/plugins/RekaKorean/"
CFG = "BepInEx/config/BepInEx.cfg"
LANGUAGE = ".reka-korean/language.json"
KOREAN = "Korean"
LAUNCH = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'
LOADER = {"winhttp.dll", "doorstop_config.ini", ".doorstop_version", CFG}
GENERATED = ("BepInEx/interop/", "BepInEx/unity-libs/")
LOADER_DIRS = ("BepInEx/core/", "dotnet/", *GENERATED)
RUNTIME = re.compile(r"BepInEx/(cache/.+|LogOutput\.log(\.\d+)?|ErrorLog\.log)")
UPDATED = "게임이 이 한글패치를 만든 뒤에 업데이트됐습니다. 처음 실행할 때 새 버전에 맞춰 준비하느라 화면이 뜨기까지 1분쯤 걸립니다. 끄지 말고 기다려 주세요."


def sha_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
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


def loader_file(rel):
    return rel in LOADER or rel.startswith(LOADER_DIRS)


def allowed(rel):
    return loader_file(rel) or rel.startswith(PLUGIN)


def kept_path(rel):
    """다른 모드의 파일을 우리 파일로 바꾼 동안 원래 것을 두는 자리."""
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
        raise ValueError("Reka.exe가 있는 스팀 게임 폴더를 선택해 주세요.")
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
        handle = kernel.CreateMutexW(None, False, "Local\\HPS-Reka-" + key)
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
    for rel, digest in result["replaced"].items():
        if rel not in result["files"] or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("보관한 파일의 기록이 손상되었습니다.")
    for rel in result["dirs"]:
        safe(game, rel)
        if PurePosixPath(rel).parts[0] not in ("BepInEx", "dotnet"):
            raise ValueError("설치 폴더 기록이 올바르지 않습니다.")
    return result


def move(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, dest)


def prune(game, dirs):
    for rel in sorted(set(dirs), key=lambda s: len(PurePosixPath(s).parts), reverse=True):
        directory = safe(game, rel)
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def recover(game):
    """끊긴 작업을 되돌리고 임시 폴더를 비운다. 끝난 작업이면 비우기만 한다."""
    tx = safe(game, TRANSACTION)
    if not tx.exists():
        return
    journal = tx / "journal.json"
    if journal.exists() and not (tx / "committed").exists():
        entries = json.loads(journal.read_text("utf-8"))
        for i, (rel, had) in reversed(list(enumerate(entries["paths"]))):
            if (rel != RECORD and not allowed(rel) and not RUNTIME.fullmatch(rel)
                    and not re.fullmatch(re.escape(ORIGINAL) + "/[0-9a-f]{32}", rel)):
                raise ValueError("복구 기록에 알 수 없는 파일이 있습니다.")
            path = safe(game, rel)
            backup = safe(game, f"{TRANSACTION}/backup/{i}")
            if backup.is_file():
                move(backup, path)
            elif not had:
                path.unlink(missing_ok=True)
        prune(game, entries["new_dirs"])
    # 이 작업이 만든 파일만 지운다.
    for foldername in ("backup", "stage"):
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


def commit(game, changes, new_dirs, fail_after=None):
    """바꿀 파일을 하나씩 옮긴다. 묶음이 커서(약 290MB) 복사하지 않고 같은 드라이브 안에서 이름만 바꾼다."""
    tx = safe(game, TRANSACTION)
    backups = tx / "backup"
    backups.mkdir()
    paths = [(rel, safe(game, rel).exists()) for rel in changes]
    tmp = tx / "journal.tmp"
    tmp.write_text(json.dumps({"paths": paths, "new_dirs": sorted(new_dirs)}), "utf-8")
    os.replace(tmp, tx / "journal.json")
    for i, (rel, had) in enumerate(paths):
        dest = safe(game, rel)
        if had:
            move(dest, backups / str(i))
        source = changes[rel]
        if source is not None and source.parent == tx / "stage":
            move(source, dest)
        elif source is not None:
            # 보관해 둔 원래 파일. 끝까지 성공해야 보관본을 지우므로 복사한다.
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        if fail_after == i + 1:
            raise OSError("모의 쓰기 오류")
    (tx / "committed").touch()


def new_parents(game, rels):
    result = set()
    for rel in rels:
        for p in PurePosixPath(rel).parents:
            if p.parts and not safe(game, p.as_posix()).exists():
                result.add(p.as_posix())
    return result


def merged_config(data, ours):
    """남의 설정이면 게임 업데이트 때 연결 파일을 새로 만들게만 하고, 우리 설정이면 표준 세 값을 맞춘다."""
    values = {"UpdateInteropAssemblies": "true"}
    if ours:
        values.update(PreloadIL2CPPInteropAssemblies="false",
                      UnityBaseLibrariesSource="https://unity.bepinex.dev/libraries/{VERSION}.zip")
    text = original = data.decode("utf-8-sig")
    for key, value in values.items():
        line = f"{key} = {value}"
        text, hits = re.subn(rf"(?m)^{key}[ \t]*=[^\r\n]*", lambda _: line, text)
        if not hits:
            text, hits = re.subn(r"(?m)^\[IL2CPP\][^\r\n]*", lambda m: m[0] + "\n" + line, text, count=1)
        if not hits:
            text += f"\n[IL2CPP]\n{line}\n"
    return data if text == original else text.encode("utf-8")


def install(game, payload, log=print, fail_after=None, *, deck_override=None, tick=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        old = read_record(game)
        known = "appid" in old
        fresh = old.get("fresh_loader", not (game / "BepInEx").exists() and not (game / "winhttp.dll").exists())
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
                    if tick:
                        tick(i / len(wanted))
                    if not allowed(rel) or not re.fullmatch("[0-9a-f]{64}", digest):
                        raise ValueError("허용하지 않는 설치 파일입니다. " + rel)
                    dest = safe(game, rel)
                    current = sha_file(dest) if dest.exists() else None
                    previous = old["files"].get(rel)
                    nextfile = stage / str(i)
                    regenerated = known and rel.startswith(GENERATED) and (fresh or previous is not None)
                    config = rel == CFG and current is not None and (rel in replaced or current not in (digest, previous))
                    if config:
                        data = merged_config(dest.read_bytes(), previous is not None and rel not in replaced)
                        nextfile.write_bytes(data)
                        digest = sha_file(nextfile)
                        if previous is None and digest == current:
                            continue
                    if current is not None and current not in (digest, previous) and not regenerated \
                            and not (config and previous is not None):
                        # 한글패치가 먼저다. 다른 모드의 것은 보관했다가 제거할 때 되돌린다.
                        copy = stage / str(len(wanted) + 1 + i)
                        shutil.copyfile(dest, copy)
                        changes[kept_path(rel)] = copy
                        replaced[rel] = current
                    if current is None or previous is not None or rel in replaced or regenerated:
                        owned[rel] = digest
                    if current != digest:
                        if not config:
                            with bundle.open(rel) as source, nextfile.open("wb") as target:
                                shutil.copyfileobj(source, target, 1024 * 1024)
                            if sha_file(nextfile) != digest:
                                raise ValueError("설치 파일 해시가 일치하지 않습니다. " + rel)
                        changes[rel] = nextfile
            for rel, previous in old["files"].items():
                if rel in wanted:
                    continue
                # 이번 버전이 쓰지 않는 파일은 원래대로 돌린다. 사용자가 고친 것은 둔다.
                dest = safe(game, rel)
                original = safe(game, kept_path(rel)) if replaced.pop(rel, None) else None
                if dest.exists() and (sha_file(dest) == previous or rel.startswith(GENERATED)):
                    changes[rel] = original if original and original.is_file() else None
                if original:
                    changes[kept_path(rel)] = None
            if known and fresh:
                # 게임 업데이트 뒤 새로 생긴 연결 파일은 이번 묶음과 짝이 맞지 않는다.
                for rel in generated_files(game):
                    if rel not in wanted:
                        changes[rel] = None
            dirs = new_parents(game, owned)
            result = {"appid": APPID, "version": manifest["version"], "variant": manifest["variant"],
                      "stage": manifest["stage"], "files": owned, "replaced": replaced, "fresh_loader": fresh,
                      "dirs": sorted(set(old["dirs"]) | dirs)}
            # 실행 옵션이 원래 있었는지는 처음 설치할 때 한 번만 적는다. 업데이트 때는 이미 우리가 더한 값이 보인다.
            if known:
                result["keep_user_override"] = old["keep_user_override"]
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
        if sha_file(game / DATA) != manifest["game_assembly"]:
            log(UPDATED)
        return result


def generated_files(game):
    return [p.relative_to(game).as_posix() for folder in GENERATED
            for p in safe(game, folder.rstrip("/")).rglob("*") if p.is_file()]


def uninstall(game, log=print, fail_after=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        old = read_record(game)
        if not safe(game, RECORD).exists():
            return []
        others = False
        for rel in ("BepInEx/plugins", "BepInEx/patchers"):
            folder = safe(game, rel)
            if folder.exists():
                others |= any(p.suffix.casefold() == ".dll" and p.relative_to(game).as_posix() not in old["files"]
                              for p in folder.rglob("*"))
        # 뒤에 더한 모드가 우리 로더로 돌고 있으면 로더를 남긴다. 원래 있던 로더는 통째로 되돌린다.
        shared = others and old["fresh_loader"]
        clean = old["fresh_loader"] and not others
        changes, kept = {}, []
        for rel, previous in old["files"].items():
            dest = safe(game, rel)
            original = safe(game, kept_path(rel)) if rel in old["replaced"] else None
            ours = rel.startswith(GENERATED) or (clean and rel == CFG)
            if dest.exists() and not ours and not (shared and loader_file(rel)) and sha_file(dest) != previous:
                kept.append(rel)
            elif original and original.is_file():
                changes[rel] = original
            elif dest.exists() and not (shared and loader_file(rel)):
                changes[rel] = None
            if original:
                changes[kept_path(rel)] = None
        if clean:
            for rel in generated_files(game):
                changes[rel] = None
            for p in safe(game, "BepInEx").rglob("*"):
                rel = p.relative_to(game).as_posix()
                if RUNTIME.fullmatch(rel) and p.is_file():
                    changes[rel] = None
        changes[RECORD] = None
        safe(game, TRANSACTION).mkdir(parents=True)
        try:
            commit(game, changes, set(), fail_after)
        finally:
            recover(game)
        extra = {"BepInEx/config", "BepInEx/cache", "BepInEx/patchers"} if clean else set()
        prune(game, set(old["dirs"]) | extra)
        restore_language(game, log)
        if kept:
            log(f"설치 뒤에 바뀐 파일 {len(kept)}개는 그대로 두었습니다.")
        if shared:
            log("다른 모드가 쓰고 있어 모드 실행 도구(BepInEx)는 남겨 두었습니다.")
        if old["replaced"]:
            log("보관해 둔 다른 모드 파일을 되돌렸습니다.")
        log("한글패치를 제거했습니다.")
        return kept


def restore_language(game, log):
    """게임 언어가 한국어로 저장돼 있으면 설치 전 값으로 돌린다. 사용자가 뒤에 고른 언어는 두고, 저장된 값이 없었으면 지운다."""
    state = safe(game, LANGUAGE)
    if not state.is_file():
        return
    try:
        saved = json.loads(state.read_text("utf-8")).get("saved") or ""
        saved = "" if saved == KOREAN else saved
        if os.name == "nt":
            company, product = (game / INFO).read_text("utf-8").splitlines()[:2]
            changed = registry_language(rf"Software\{company}\{product}", saved)
        else:
            changed = wine_language(game.parents[1] / f"compatdata/{APPID}/pfx/user.reg", saved)
        if changed:
            log("게임 언어를 설치 전 값으로 되돌렸습니다.")
    except (OSError, ValueError):
        log("게임 언어를 되돌리지 못했습니다. 게임 설정에서 언어를 골라 주세요.")
    state.unlink()
    prune(game, [PurePosixPath(LANGUAGE).parent.as_posix()])


def registry_language(key, saved):
    import winreg
    try:
        opened = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, access=winreg.KEY_READ | winreg.KEY_WRITE)
    except FileNotFoundError:
        return False
    changed = False
    with opened:
        for name in [winreg.EnumValue(opened, i)[0] for i in range(winreg.QueryInfoKey(opened)[1])]:
            if re.fullmatch(r"I2 Language_h\d+", name):
                value, kind = winreg.QueryValueEx(opened, name)
                if kind == winreg.REG_BINARY and value.rstrip(b"\0") == KOREAN.encode():
                    if saved:
                        winreg.SetValueEx(opened, name, 0, kind, saved.encode() + b"\0")
                    else:
                        winreg.DeleteValue(opened, name)
                    changed = True
    return changed


def wine_language(path, saved):
    """Proton 접두사의 user.reg를 고친다. 이 접두사는 이 게임만 쓴다. 파일 주인이 바뀌지 않게 제자리에 쓴다."""
    if not path.is_file():
        return False
    data = path.read_bytes()

    def swap(match):
        value = bytes.fromhex(re.sub(rb"[^0-9a-f]", b"", match[2]).decode())
        if value.rstrip(b"\0") != KOREAN.encode():
            return match[0]
        return match[1] + (saved.encode() + b"\0").hex(",").encode() + b"\n" if saved else b""
    fixed = re.sub(rb'(?m)^("I2 Language_h\d+"=hex:)((?:[0-9a-f,]|\\\n[ \t]*)*)\n', swap, data)
    if fixed != data:
        with path.open("r+b") as stream:
            stream.write(fixed)
            stream.truncate()
    return fixed != data


# 스팀덱 규약(deck/CONTRACT_DECK_SCRIPT.md). build.py가 engine.py 뒤에 이어 붙여 deck_install.py 한 파일로 만든다.
def read_steam_keys(file):
    """스팀 설정 파일(텍스트 KeyValues)을 읽는다."""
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
    """플러그인이 실행 옵션을 고치기 전에, 사용자가 이미 winhttp=n,b를 쓰고 있었는지 본다. 읽기만 한다.

    받은 경로가 SD 카드 라이브러리일 수 있어 홈의 스팀 폴더도 함께 본다.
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
    lines = []
    try:
        if args.status:
            installed = safe(game, RECORD).is_file()
            blocked = ""
            if not is_game(game):
                blocked = "레카의 스팀 설치 폴더를 확인해 주세요."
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
            print("@hps progress 3 설치 자료 확인", flush=True)
            if sha_file(payload) != manifest["payload_sha256"]:
                raise ValueError("설치 자료가 손상되었습니다. 배포물을 다시 내려받아 주세요.")
            shown = [0]

            def tick(part):
                percent = 5 + int(part * 90)
                if percent >= shown[0] + 5:
                    shown[0] = percent
                    print(f"@hps progress {percent} 한글패치 설치", flush=True)
            receipt = install(game, payload, lines.append, deck_override=previous_override(args.steam_root), tick=tick)
            files = [{"path": rel, "before": receipt["replaced"].get(rel), "after": h, "on_change": "keep",
                      **({"backup": kept_path(rel)} if rel in receipt["replaced"] else {})}
                     for rel, h in receipt["files"].items()]
            print("@hps progress 100 설치 완료", flush=True)
            result = {"ok": True, "version": receipt["version"], "launch_line": LAUNCH,
                      "notes": ["스팀에서 실행하면 한국어로 시작합니다.",
                                "게임이 업데이트된 뒤 처음 실행할 때는 화면이 늦게 뜹니다. 끄지 말고 기다려 주세요.",
                                *(line for line in lines if line != "한글패치를 설치했습니다." and line != UPDATED)],
                      "warnings": [], "receipt": {"markers": [RECORD], "files": files, "cleanup": [RECORD]}}
            if receipt["keep_user_override"]:
                result["launch_keep"] = 'WINEDLLOVERRIDES="winhttp=n,b"'
        else:
            uninstall(game, lines.append)
            result = {"ok": True, "notes": lines[:6], "warnings": []}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        result = {"ok": False, "error": str(exc), "code": "install_failed"}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(deck_main())
