"""디필레이드(Defilade) 한글패치 설치 엔진. PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다.

본보기: reka/release_build/engine.py(파일마다 주인을 가리고, 중간에 끊겨도 되돌린다).
게임 원본은 바꾸지 않는다. 게임 폴더에 winmm.dll 과 HangulPatch 폴더만 더하고, 해시로 기록해 제거할 때 우리 것만 지운다.
게임 버전이 달라도 설치한다. 새로 더해지거나 바뀐 문장은 원문으로 나온다.
"""
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import uuid
import zipfile

APPID = 5246700
EXE = "Defilade.exe"
DATA = "Defilade.pck"
STATE = ".hps-defilade"
RECORD = STATE + "/installed.json"
TRANSACTION = STATE + "/transaction"
ORIGINAL = STATE + "/original"
LOADER = "winmm.dll"
FOLDER = "HangulPatch/"
STAMP = FOLDER + "install.txt"      # 설치할 때마다 새 값. 바뀌어 있으면 다시 한국어로 시작한다
LOG = FOLDER + "loader.log"         # 실행 중에 생긴다
OURS = "HangulPatch\\".encode("utf-16-le")   # 우리 winmm.dll 에만 있는 글
USER = "Godot/app_userdata/Defilade"
USER_FILES = ("hangulpatch.cfg", "hangulpatch_draw.zip", "hangulpatch_draw.txt")
LAUNCH = 'WINEDLLOVERRIDES="winmm=n,b" %command%'
UPDATED = "게임이 이 한글패치를 만든 뒤에 업데이트됐습니다. 새로 더해지거나 바뀐 문장은 원문으로 나올 수 있습니다."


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


def allowed(rel):
    return rel == LOADER or rel.startswith(FOLDER)


def kept_path(rel):
    """다른 모드의 파일을 우리 파일로 바꾼 동안 원래 것을 두는 자리."""
    return ORIGINAL + "/" + rel


def ours(path):
    return OURS in path.read_bytes()


def is_game(game):
    return (game / EXE).is_file() and (game / DATA).is_file()


def steam_build(game):
    """스팀이 적어 둔 빌드 번호. 안내에만 쓴다."""
    try:
        text = (game.parents[1] / f"appmanifest_{APPID}.acf").read_text("utf-8", errors="replace")
        return re.search(r'"buildid"\s+"(\d+)"', text)[1]
    except (OSError, IndexError, TypeError):
        return ""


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
        raise ValueError("Defilade.exe가 있는 스팀 게임 폴더를 선택해 주세요.")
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
        handle = kernel.CreateMutexW(None, False, "Local\\HPS-Defilade-" + key)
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
        return {"files": {}, "replaced": {}}
    result = json.loads(path.read_text("utf-8"))
    if result.get("appid") != APPID:
        raise ValueError("설치 기록이 이 게임의 기록과 일치하지 않습니다.")
    for rel, digest in result["files"].items():
        safe(game, rel)
        if not allowed(rel) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("한글패치 설치 기록이 손상되었습니다.")
    if set(result["replaced"]) - {LOADER}:
        raise ValueError("보관한 파일의 기록이 손상되었습니다.")
    return result


def move(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, dest)


def prune(game):
    """비어 있는 우리 폴더를 지운다."""
    for rel in (FOLDER.rstrip("/"), ORIGINAL, STATE):
        top = safe(game, rel)
        if top.is_dir():
            for folder in sorted((p for p in top.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
                if not any(folder.iterdir()):
                    folder.rmdir()
            if not any(top.iterdir()):
                top.rmdir()


def recover(game):
    """끊긴 작업을 되돌리고 임시 폴더를 비운다. 끝난 작업이면 비우기만 한다."""
    tx = safe(game, TRANSACTION)
    if not tx.exists():
        return
    journal = tx / "journal.json"
    if journal.exists() and not (tx / "committed").exists():
        for i, (rel, had) in reversed(list(enumerate(json.loads(journal.read_text("utf-8"))))):
            if rel not in (RECORD, kept_path(LOADER)) and not allowed(rel):
                raise ValueError("복구 기록에 알 수 없는 파일이 있습니다.")
            path = safe(game, rel)
            backup = safe(game, f"{TRANSACTION}/backup/{i}")
            if backup.is_file():
                move(backup, path)
            elif not had:
                path.unlink(missing_ok=True)
    for name in ("backup", "stage"):
        folder = safe(game, TRANSACTION + "/" + name)
        if folder.is_dir():
            for file in folder.iterdir():
                if not file.name.isdecimal() or file.is_symlink() or not file.is_file():
                    raise ValueError("설치 임시 폴더에서 알 수 없는 파일을 발견했습니다.")
                file.unlink()
            folder.rmdir()
    for name in ("committed", "journal.json", "journal.tmp"):
        safe(game, TRANSACTION + "/" + name).unlink(missing_ok=True)
    tx.rmdir()
    prune(game)


def commit(game, changes, fail_after=None):
    """changes: {경로: 놓을 파일 또는 None(지우기)}. 같은 드라이브 안에서 이름만 바꾼다."""
    tx = safe(game, TRANSACTION)
    backups = tx / "backup"
    backups.mkdir(parents=True)
    paths = [(rel, safe(game, rel).exists()) for rel in changes]
    tmp = tx / "journal.tmp"
    tmp.write_text(json.dumps(paths), "utf-8")
    os.replace(tmp, tx / "journal.json")
    for i, (rel, had) in enumerate(paths):
        dest = safe(game, rel)
        if had:
            move(dest, backups / str(i))
        if changes[rel] is not None:
            move(changes[rel], dest)
        if fail_after == i + 1:
            raise OSError("모의 쓰기 오류")
    (tx / "committed").touch()


def install(game, payload, log=print, fail_after=None, *, deck_override=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        old = read_record(game)
        known = "appid" in old
        stage = safe(game, TRANSACTION + "/stage")
        changes, files, replaced = {}, {}, dict(old["replaced"])
        try:
            stage.mkdir(parents=True)

            def staged(rel, data):
                path = stage / str(len(changes))
                path.write_bytes(data)
                changes[rel] = path

            with zipfile.ZipFile(payload) as bundle:
                manifest = json.loads(bundle.read("manifest.json"))
                wanted = manifest["files"]
                names = bundle.namelist()
                if (manifest["appid"] != APPID or set(names) != {"manifest.json", *wanted}
                        or len({n.casefold() for n in names}) != len(names)):
                    raise ValueError("설치 자료의 파일 목록이 일치하지 않습니다.")
                for rel, digest in wanted.items():
                    if not allowed(rel) or rel in (STAMP, LOG):
                        raise ValueError("허용하지 않는 설치 파일입니다. " + rel)
                    data = bundle.read(rel)
                    if hashlib.sha256(data).hexdigest() != digest:
                        raise ValueError("설치 파일 해시가 일치하지 않습니다. " + rel)
                    dest = safe(game, rel)
                    if rel == LOADER and dest.exists() and not ours(dest):
                        # 한글패치가 먼저다. 다른 모드의 것은 보관했다가 제거할 때 되돌린다.
                        replaced[rel] = sha_file(dest)
                        staged(kept_path(rel), dest.read_bytes())
                    files[rel] = digest
                    if not dest.exists() or sha_file(dest) != digest:
                        staged(rel, data)
            for rel in old["files"]:
                if rel not in files and rel != STAMP and safe(game, rel).exists():
                    changes[rel] = None
            stamp = f"{manifest['version']} {uuid.uuid4().hex[:12]}\n".encode()
            files[STAMP] = hashlib.sha256(stamp).hexdigest()
            staged(STAMP, stamp)
            # 실행 옵션이 원래 있었는지는 처음 설치할 때 한 번만 적는다. 업데이트 때는 이미 우리가 더한 값이 보인다.
            keep = old["keep_user_override"] if known else bool(replaced) if deck_override is None else deck_override
            result = {"appid": APPID, "version": manifest["version"], "variant": manifest["variant"], "stage": manifest["stage"],
                      "files": files, "replaced": replaced, "keep_user_override": keep}
            staged(RECORD, json.dumps(result, ensure_ascii=False, indent=1).encode())
            commit(game, changes, fail_after)
        finally:
            recover(game)
        if len(replaced) > len(old["replaced"]):
            log("다른 모드가 쓰던 winmm.dll을 보관하고 한글패치 파일로 바꿨습니다. 제거하면 되돌립니다.")
        log("한글패치를 설치했습니다.")
        if steam_build(game) not in ("", str(manifest["steam_build"])):
            log(UPDATED)
        return result


def uninstall(game, log=print, fail_after=None):
    game = Path(game).resolve()
    with exclusive(game):
        recover(game)
        if not safe(game, RECORD).exists():
            log("설치된 한글패치가 없습니다.")
            return []
        old = read_record(game)
        changes, kept = {}, []
        for rel in (*old["files"], LOG):
            dest = safe(game, rel)
            if not dest.exists():
                continue
            if rel == LOADER and not ours(dest):   # 뒤에 다른 모드가 바꿔 놓았다
                kept.append(rel)
            else:
                changes[rel] = None
        stage = safe(game, TRANSACTION + "/stage")
        stage.mkdir(parents=True)
        try:
            for rel in old["replaced"]:
                original = safe(game, kept_path(rel))
                if original.is_file():
                    if rel not in kept:
                        shutil.copyfile(original, stage / "0")
                        changes[rel] = stage / "0"
                    changes[kept_path(rel)] = None
            changes[RECORD] = None
            commit(game, changes, fail_after)
        finally:
            recover(game)
        prune(game)
        for file in USER_FILES:
            folder = user_folder(game)
            if folder:
                (folder / file).unlink(missing_ok=True)
        if kept:
            log("winmm.dll은 다른 모드가 바꿔 놓아 그대로 두었습니다.")
        elif old["replaced"]:
            log("보관해 둔 다른 모드의 winmm.dll을 되돌렸습니다.")
        log("한글패치를 제거했습니다.")
        return kept


def user_folder(game):
    """게임의 사용자 폴더. 저장 데이터와 설정은 건드리지 않고 우리가 만든 파일만 지운다."""
    if os.name == "nt":
        root = os.environ.get("APPDATA")
        return Path(root) / USER if root else None
    return game.parents[1] / f"compatdata/{APPID}/pfx/drive_c/users/steamuser/AppData/Roaming" / USER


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
    """플러그인이 실행 옵션을 고치기 전에, 사용자가 이미 winmm=n,b를 쓰고 있었는지 본다. 읽기만 한다.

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
            if any(part.strip() == "winmm=n,b" for part in parts):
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
                blocked = "디필레이드의 스팀 설치 폴더를 확인해 주세요."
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
            print("@hps progress 30 한글패치 설치", flush=True)
            receipt = install(game, payload, lines.append, deck_override=previous_override(args.steam_root))
            files = [{"path": rel, "before": receipt["replaced"].get(rel), "after": h, "on_change": "keep",
                      **({"backup": kept_path(rel)} if rel in receipt["replaced"] else {})}
                     for rel, h in receipt["files"].items()]
            print("@hps progress 100 설치 완료", flush=True)
            result = {"ok": True, "version": receipt["version"], "launch_line": LAUNCH,
                      "notes": ["스팀에서 실행하면 한국어로 시작합니다.",
                                *(line for line in lines if line != "한글패치를 설치했습니다.")],
                      "warnings": [], "receipt": {"markers": [RECORD], "files": files, "cleanup": [RECORD, LOG]}}
            if receipt["keep_user_override"]:
                result["launch_keep"] = 'WINEDLLOVERRIDES="winmm=n,b"'
        else:
            uninstall(game, lines.append)
            result = {"ok": True, "notes": lines[:6], "warnings": []}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        result = {"ok": False, "error": str(exc), "code": "install_failed"}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(deck_main())
