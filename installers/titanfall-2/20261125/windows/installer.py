# -*- coding: utf-8 -*-
"""타이탄폴 2 한글패치 설치 마법사 (윈도우).

## 무엇을 하나

한글패치는 Northstar 모드(`HPS.TF2Korean`)다. 설치는 이렇게 한다(모두 게임 폴더 안, 모두 기록해 되돌린다).

1. **Northstar** — 게임 폴더에 없으면 공식 GitHub 최신 릴리스 zip 을 받아 푼다
   (못 받으면 이 exe 옆의 `Northstar.release.*.zip`). 이미 있으면 건드리지 않는다.
2. **한글패치** — `R2Northstar/mods/HPS.TF2Korean` 에 통째로 넣는다(이전 판은 바꿔 끼운다).
3. **enabledmods.json** — 한글패치를 켜고 `Northstar.Custom` 을 끈다
   (RequiredOnClient:true 라 `-vanilla` 에서 멀티 버튼을 잠근다).
4. **자막** — 설치기는 문서 폴더(`profile.cfg`)를 읽지도 쓰지도 않는다. 한글패치 모드가 게임을 처음 켤 때
   `closecaption 1` 을 한 번 넣고 표시 ConVar `hps_tf2kr_cc_init` 을 1 로 바꾼다(게임이 자기 profile.cfg 에 저장한다 —
   사람이 나중에 끄면 다시 켜지 않는다). [자막 켜기]를 끄면 설치한 모드 폴더의 mod.json 에서 그 ConVar 의
   DefaultValue 를 "1" 로 바꿔 넣어 모드가 자막을 건드리지 않게 한다.
   ⚠ 왜 직접 안 고치나 — Windows Defender '제어된 폴더 액세스'(랜섬웨어 방지)를 켠 PC 에서는 서명 없는 설치기가
   문서 폴더에 쓰는 것이 막힌다(2026-09-29 실측: 이벤트 1123, 파이썬에는 FileNotFoundError 로 보였다).
5. **끝 화면** — 스팀 실행 옵션에 붙여 넣을 한 줄(`-northstar -vanilla -noallocconsole`)을 [복사] 단추와 함께 준다.
   속성 창에서 넣으면 스팀을 다시 켤 필요가 없다. 스팀 설정 파일은 건드리지 않는다.
   EA 앱 판(PC 게임패스판도 EA 앱으로 깔린다)은 EA 앱 [관리] → [속성 보기] → [고급 실행 옵션] 안내를 준다.
6. **R2Northstar 쓰기 권한** — 게임 폴더가 일반 사용자에게 쓰기 금지일 때(EA 앱 기본 자리 C:\\Program Files\\EA Games)만
   R2Northstar 한 폴더에 Users 수정 권한을 준다. 안 주면 Northstar 가 기록·모드 합본을 못 써 게임이 꺼진다
   (2026-11-13 게임패스판 실측). 원래 권한 표를 기록해 두고 제거·되돌리기 때 그대로 돌린다(`ensure_profile_writable`).

설치기 exe 는 관리자 권한을 요청한다(PyInstaller `--uac-admin`) — EA 앱 기본 자리는 관리자만 쓸 수 있다.

⚠ 왜 파일(`run_northstar.txt`·`ns_startup_args.txt`)만으로 켜지 않나 — README.md "실행 방식의 근거".
Northstar 는 `-vanilla`·`-noallocconsole` 을 `ns_startup_args.txt` 를 붙이기 **전에** 본다(공식 소스).
파일만으로 켜면 콘솔 창이 뜨고 공식 멀티가 막힌다. 그래서 명령줄(실행 옵션)로만 켠다.
파일 방식은 시험용 `--launch-files` 로만 남겼다.

기록: `게임폴더/hps-tf2-ko-install.json`. 여러 번 설치해도 **처음 상태**를 잃지 않는다.
되돌릴 때 우리가 쓴 그대로면 원래 바이트로 되돌리고, 그 사이 게임이 파일을 다시 썼으면
우리가 바꾼 값만 되돌린다.

## 명령줄 (메인 세션 자동 시험용)

    Titanfall2_한글패치설치.exe --status --json
    Titanfall2_한글패치설치.exe --install --yes [--game <폴더>] [--no-subtitles] [--northstar-zip <zip>] [--json]
    Titanfall2_한글패치설치.exe --install --dry-run
    Titanfall2_한글패치설치.exe --uninstall --yes [--game <폴더>]

로그: %TEMP%\\hps-tf2-ko-install.log · 결과: %TEMP%\\hps-tf2-ko-install-result.json

## 왜 tkinter + 스레드 + 큐인가

받는 사람 PC 에 무엇이 깔려 있는지 모른다. tkinter 는 표준 라이브러리라 exe 가 작다. 파일 작업은
워커 스레드에서 돌리고 워커는 큐에 메시지만 넣는다 — tkinter 위젯은 만든 스레드에서만 만져야 한다.
"""

import argparse
import base64
import ctypes
import hashlib
import json
import os
import queue
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

APP_TITLE = "타이탄폴 2 한글패치 설치"
GAME = "타이탄폴 2"
APPID = "1237970"
GAME_EXE = "Titanfall2.exe"
PROC_NAMES = ("titanfall2.exe", "northstarlauncher.exe")
MOD_NAME = "HPS.TF2Korean"
MOD_ZIP = MOD_NAME + ".zip"
STATE_FILE = "hps-tf2-ko-install.json"
BACKUP_DIR = "hps-tf2-ko-backup"
STAGING_DIR = "hps-tf2-ko-staging"
NS_DIR = "R2Northstar"
MODS_REL = NS_DIR + "/mods"
ENABLED_REL = NS_DIR + "/enabledmods.json"
RUN_FILE = "run_northstar.txt"
ARGS_FILE = "ns_startup_args.txt"
ARG_WORDS = ("-vanilla", "-noallocconsole")
#: 스팀(또는 EA 앱) 실행 옵션에 사람이 붙여 넣는 한 줄. Northstar 는 이 낱말들을 실제 명령줄에서만 본다.
LAUNCH_LINE = "-northstar -vanilla -noallocconsole"
CUSTOM_MOD = "Northstar.Custom"
NS_API = "https://api.github.com/repos/R2Northstar/Northstar/releases/latest"
NS_PAGE = "https://github.com/R2Northstar/Northstar/releases/latest"
NS_ZIP_RE = re.compile(r"^Northstar\.release\.v?(\d+(?:\.\d+)*)\.zip$", re.I)
#: 모드가 자막을 처음 한 번 켰는지 적어 두는 ConVar(mod.json "ConVars", ARCHIVE_PLAYERPROFILE). 기본값 "0" 이면
#: 모드가 첫 실행 때 자막을 켜고 "1" 로 바꾼다. [자막 켜기]를 끄면 설치기가 기본값을 "1" 로 넣는다.
CC_INIT_CVAR = "hps_tf2kr_cc_init"
#: 옛 설치 기록(2026-09-29 이전 시험판이 profile.cfg 를 직접 고친 것)을 제거 때 되돌릴 때만 쓴다.
CC_RE = re.compile(rb'(?m)^(closecaption[ \t]+)"([^"\r\n]*)"')
SCHEMA = 1

FROZEN = getattr(sys, "frozen", False)
#: 배포 폴더 — exe 가 놓인 곳. onefile exe 는 임시 폴더(_MEIPASS)에서 돌기 때문에 __file__ 을 보면 안 된다.
HERE = Path(sys.executable if FROZEN else __file__).resolve().parent
#: exe 안에 같이 싼 것(배너·manifest·아이콘) — onefile 이면 _MEIPASS, 소스로 돌면 이 폴더.
BUNDLE = Path(getattr(sys, "_MEIPASS", HERE))

RUNNING_MSG = "게임이 켜져 있어요. 게임을 끈 다음 다시 눌러 주세요."
NEED_ADMIN_MSG = ("게임 폴더에 파일을 넣을 권한이 없어요.\n"
                  "설치 마법사를 마우스 오른쪽 버튼으로 눌러\n"
                  "'관리자 권한으로 실행'으로 다시 열어 주세요.")
NEED_ADMIN_UNINSTALL_MSG = ("게임 폴더의 파일을 지울 권한이 없어요.\n"
                            "설치 마법사를 관리자 권한으로 다시 열고\n"
                            "[한글패치 지우기]를 한 번 더 눌러 주세요.")
NO_NORTHSTAR_MSG = ("Northstar 를 받지 못했어요. 인터넷 연결을 확인하고 다시 눌러 주세요.\n\n"
                    "그래도 안 되면 아래 주소에서 Northstar.release.v(숫자).zip 을 받아\n"
                    "이 설치 마법사와 같은 폴더에 두고 다시 설치해 주세요.")
NO_PAYLOAD_MSG = ("한글패치 파일(%s)이 설치 마법사 옆에 없어요.\n"
                  "받은 압축 파일을 먼저 전부 풀고, 풀린 폴더에서 다시 실행해 주세요." % MOD_ZIP)


class UserError(RuntimeError):
    """사람에게 그대로 보여 줄 문장을 담은 실패. kind 로 화면이 단추를 고른다(admin / northstar)."""

    def __init__(self, msg, kind=""):
        super().__init__(msg)
        self.kind = kind


# ================================================================ 기록(로그)

_log_lock = threading.Lock()


def log_path() -> Path:
    return Path(os.environ.get("HPS_TF2_LOG") or (Path(tempfile.gettempdir()) / "hps-tf2-ko-install.log"))


def result_path() -> Path:
    return Path(os.environ.get("HPS_TF2_RESULT") or (Path(tempfile.gettempdir()) / "hps-tf2-ko-install-result.json"))


def file_log(msg: str):
    try:
        with _log_lock, open(log_path(), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def make_log(cb=None):
    """사람에게 보이는 줄 — 로그 파일에도 남긴다."""
    def log(msg):
        file_log(msg)
        if cb is not None:
            cb(msg)
    return log


# ================================================================ 작은 도구

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_or_none(p: Path):
    try:
        return Path(p).read_bytes()
    except FileNotFoundError:
        return None


def b64e(b):
    return None if b is None else base64.b64encode(b).decode("ascii")


def b64d(s):
    return None if s is None else base64.b64decode(s)


def write_atomic(p: Path, data: bytes):
    """임시 이름으로 쓴 뒤 바꿔 끼운다 — 반쯤 쓴 파일이 남지 않게."""
    p = Path(p)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".hps-tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        _retry(lambda: os.replace(tmp, p))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _retry(fn, tries=6, wait=0.4):
    """백신·탐색기가 파일을 잠깐 붙잡고 있으면 바꿔 끼우기가 실패한다 — 몇 번 다시 해 본다."""
    for i in range(tries):
        try:
            return fn()
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(wait)


def rmtree_retry(p: Path):
    _retry(lambda: shutil.rmtree(p))


def loads_loose(raw: bytes):
    """JSON — Northstar 처럼 주석과 끝 쉼표를 봐준다."""
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        return json.loads(text)
    except ValueError:
        pass
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


def load_manifest() -> dict:
    for base in (BUNDLE, HERE):
        p = base / "manifest.json"
        if p.is_file():
            try:
                return json.loads(p.read_text("utf-8"))
            except ValueError:
                pass
    return {}


# ================================================================ 경로 찾기

DEFAULT_STEAM = (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam")


def _reg_read(hive_name, sub, name):
    out = []
    try:
        import winreg
    except ImportError:
        return out
    hive = getattr(winreg, hive_name)
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(hive, sub, 0, winreg.KEY_READ | view) as k:
                v = winreg.QueryValueEx(k, name)[0]
                if v and v not in out:
                    out.append(v)
        except OSError:
            pass
    return out


def steam_roots():
    env = os.environ.get("HPS_TF2_STEAM_ROOTS")  # 시험용 — 레지스트리를 안 본다
    if env is not None:
        return [Path(p) for p in env.split(os.pathsep) if p]
    roots = []
    for v in (_reg_read("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
              + _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Valve\Steam", "InstallPath")):
        roots.append(Path(v))
    roots += [Path(p) for p in DEFAULT_STEAM]
    return roots


def steam_libraries():
    """스팀 라이브러리 폴더(그 안에 steamapps 가 있는 곳)들 — 다른 드라이브 라이브러리까지."""
    libs, seen = [], set()

    def add(p):
        try:
            key = os.path.normcase(str(Path(p).resolve()))
            if key not in seen and (Path(p) / "steamapps").is_dir():
                seen.add(key)
                libs.append(Path(p))
        except OSError:
            pass

    for r in steam_roots():
        add(r)
    for lib in list(libs):
        try:
            text = (lib / "steamapps" / "libraryfolders.vdf").read_text("utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r'"path"\s+"([^"]+)"', text):
            add(m.group(1).replace("\\\\", "\\"))
    return libs


def ea_dirs():
    env = os.environ.get("HPS_TF2_EA_DIRS")  # 시험용
    if env is not None:
        return [Path(p) for p in env.split(os.pathsep) if p]
    if os.environ.get("HPS_TF2_STEAM_ROOTS") is not None:
        return []
    return [Path(v) for v in _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Respawn\Titanfall2", "Install Dir")]


def is_game_dir(p) -> bool:
    try:
        return (Path(p) / GAME_EXE).is_file()
    except OSError:
        return False


def normalize_game_dir(p):
    """사람이 고른 폴더 — 게임 폴더 한 단계 위(스팀 라이브러리 등)를 골라도 찾아 준다."""
    if not p:
        return None
    p = Path(p)
    for c in (p, p / "Titanfall2", p / "common" / "Titanfall2", p / "steamapps" / "common" / "Titanfall2"):
        if is_game_dir(c):
            return c
    return None


def _fix_case(p: Path) -> Path:
    """레지스트리의 스팀 경로는 소문자(c:/program files (x86)/steam)라 화면에 그대로 내면 어색하다 —
    실제 폴더 이름의 대소문자로 맞춘다(링크를 풀지는 않는다)."""
    try:
        parts = Path(p).parts
        head = parts[0]
        cur = Path(head.upper() if re.match(r"^[A-Za-z]:\\?$", head) else head)
        for part in parts[1:]:
            try:
                names = {n.lower(): n for n in os.listdir(cur)}
            except OSError:
                return Path(p)
            cur = cur / names.get(part.lower(), part)
        return cur
    except Exception:
        return Path(p)


def find_games():
    """[{path, source}] — 스팀 라이브러리 전부 + EA 앱."""
    out, seen = [], set()

    def add(p, source):
        try:
            key = os.path.normcase(str(Path(p).resolve()))
        except OSError:
            return
        if key in seen or not is_game_dir(p):
            return
        seen.add(key)
        out.append({"path": str(_fix_case(Path(p))), "source": source})

    for lib in steam_libraries():
        sa = lib / "steamapps"
        names = []
        try:
            m = re.search(r'"installdir"\s+"([^"]+)"', (sa / ("appmanifest_%s.acf" % APPID)).read_text("utf-8", errors="replace"))
            if m:
                names.append(m.group(1))
        except OSError:
            pass
        names.append("Titanfall2")
        for n in names:
            add(sa / "common" / n, "스팀")
    for d in ea_dirs():
        add(d, "EA 앱")
    return out


def running_game() -> str:
    """켜져 있는 게임 프로세스 이름. 없으면 ''."""
    if os.environ.get("HPS_TF2_NO_PROC_CHECK"):  # 시험용
        return ""
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace",
                             creationflags=0x08000000, timeout=20).stdout  # CREATE_NO_WINDOW — 콘솔이 번쩍이지 않게
    except Exception:
        return ""
    for line in out.splitlines():
        name = line.split('","')[0].strip().strip('"').lower()
        if name in PROC_NAMES:
            return name
    return ""


def can_write(game: Path) -> bool:
    """게임 폴더에 파일을 만들 수 있나 — 실제로 쓰지 않고 권한만 묻는다(FILE_ADD_FILE|FILE_ADD_SUBDIRECTORY)."""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = ctypes.c_void_p
        k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                    ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k32.CreateFileW(str(game), 0x0002 | 0x0004, 0x7, None, 3, 0x02000000, None)
        if h is None or h == ctypes.c_void_p(-1).value:
            return False
        k32.CloseHandle(h)
        return True
    except Exception:
        return os.access(str(game), os.W_OK)


# ================================================================ R2Northstar 쓰기 권한 (EA 앱·게임패스판)
#
# Northstar 는 게임을 돌리며 R2Northstar 안에 쓴다 — logs/(기록), runtime/compiled/(모드 합본 — 못 만들면
# 예외로 게임이 꺼진다), enabledmods.json, save_data/ (NorthstarLauncher logging.cpp·modmanager.cpp).
# 게임은 일반 사용자 권한으로 켜진다. 스팀 폴더는 스팀이 사용자에게 쓰기 권한을 주지만, EA 앱 기본 자리
# C:\Program Files\EA Games\Titanfall2 (PC 게임패스판도 EA 앱이 여기에 깐다)는 사용자에게 읽기·실행뿐이다.
# 그러면 Northstar 가 "Failed creating log file! Make sure the profile directory is writable." 창을 띄우고
# 게임이 꺼진다(2026-11-13 게임패스판 실측). 그래서 일반 사용자가 못 쓰는 폴더일 때만 R2Northstar 한 폴더에
# Users(S-1-5-32-545) 수정 권한을 주고, 원래 권한 표를 기록해 제거·되돌리기 때 그대로 돌린다.

USERS_SID = "S-1-5-32-545"
_ADD_BITS = 0x0002 | 0x0004  # FILE_ADD_FILE | FILE_ADD_SUBDIRECTORY (파일이면 WRITE_DATA | APPEND_DATA)


def _win():
    """(advapi32, kernel32) — 쓸 함수의 인자 꼴을 맞춰 둔다."""
    from ctypes import wintypes as W
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = W.HANDLE
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.argtypes = [W.HANDLE]
    adv.OpenProcessToken.argtypes = [W.HANDLE, W.DWORD, ctypes.POINTER(W.HANDLE)]
    adv.GetTokenInformation.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD)]
    adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    adv.ConvertStringSidToSidW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p)]
    adv.GetNamedSecurityInfoW.argtypes = [ctypes.c_wchar_p, ctypes.c_int, W.DWORD, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    adv.GetNamedSecurityInfoW.restype = W.DWORD
    adv.SetNamedSecurityInfoW.argtypes = [ctypes.c_wchar_p, ctypes.c_int, W.DWORD, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.c_void_p]
    adv.SetNamedSecurityInfoW.restype = W.DWORD
    adv.AccessCheck.argtypes = [ctypes.c_void_p, W.HANDLE, W.DWORD, ctypes.c_void_p, ctypes.c_void_p,
                                ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD), ctypes.POINTER(W.BOOL)]
    adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ctypes.c_void_p, W.DWORD, W.DWORD, ctypes.POINTER(ctypes.c_wchar_p), ctypes.c_void_p]
    adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        ctypes.c_wchar_p, W.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    adv.GetSecurityDescriptorDacl.argtypes = [ctypes.c_void_p, ctypes.POINTER(W.BOOL), ctypes.POINTER(ctypes.c_void_p),
                                              ctypes.POINTER(W.BOOL)]
    adv.GetAclInformation.argtypes = [ctypes.c_void_p, ctypes.c_void_p, W.DWORD, ctypes.c_int]
    adv.GetAce.argtypes = [ctypes.c_void_p, W.DWORD, ctypes.POINTER(ctypes.c_void_p)]
    adv.EqualSid.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    return adv, k32


def _process_token(adv, k32):
    from ctypes import wintypes as W
    tok = W.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(tok)):  # TOKEN_QUERY
        raise OSError("OpenProcessToken 실패: %d" % ctypes.get_last_error())
    return tok


def _token_user_sid_string():
    """지금 프로세스 사용자의 SID 문자열(기록·진단용)."""
    from ctypes import wintypes as W
    adv, k32 = _win()
    tok = _process_token(adv, k32)
    try:
        need = W.DWORD()
        adv.GetTokenInformation(tok, 1, None, 0, ctypes.byref(need))  # TokenUser
        buf = ctypes.create_string_buffer(need.value or 256)
        if not adv.GetTokenInformation(tok, 1, buf, len(buf), ctypes.byref(need)):
            return None
        s = ctypes.c_wchar_p()
        if not adv.ConvertSidToStringSidW(ctypes.c_void_p.from_buffer(buf).value, ctypes.byref(s)):
            return None
        try:
            return s.value
        finally:
            k32.LocalFree(s)
    finally:
        k32.CloseHandle(tok)


def _limited_linked_token(adv, k32):
    """관리자 권한으로 올린 프로세스면, 같은 계정의 일반 권한 토큰(UAC 연결 토큰)을 준다 — 게임은 그 권한으로 켜진다.
    올리지 않았거나(이미 일반 권한) UAC 가 꺼져 있으면 None — 그때는 지금 권한이 곧 게임의 권한이다."""
    from ctypes import wintypes as W
    tok = _process_token(adv, k32)
    try:
        et, ret = W.DWORD(), W.DWORD()
        if not adv.GetTokenInformation(tok, 18, ctypes.byref(et), 4, ctypes.byref(ret)):  # TokenElevationType
            return None
        if et.value != 2:  # TokenElevationTypeFull 일 때만 연결 토큰이 일반 권한판이다
            return None
        lt = W.HANDLE()
        if not adv.GetTokenInformation(tok, 19, ctypes.byref(lt), ctypes.sizeof(lt), ctypes.byref(ret)):  # TokenLinkedToken
            return None
        return lt
    finally:
        k32.CloseHandle(tok)


class _GENERIC_MAPPING(ctypes.Structure):
    _fields_ = [("r", ctypes.c_uint32), ("w", ctypes.c_uint32), ("x", ctypes.c_uint32), ("a", ctypes.c_uint32)]


def users_can_write(path):
    """게임을 켜는 사람(일반 권한)이 이 폴더 안에 파일·폴더를 만들 수 있나 → True / False / None(못 알아봄).
    관리자 권한으로 올린 설치기에서는 UAC 연결 토큰(같은 계정의 일반 권한)으로 Windows 의 AccessCheck 에 묻는다 —
    그룹·OWNER RIGHTS·거부 항목까지 Windows 가 그대로 따진다. 올리지 않았으면 지금 권한으로 열어 본다."""
    from ctypes import wintypes as W
    try:
        adv, k32 = _win()
        lt = _limited_linked_token(adv, k32)
    except (OSError, AttributeError) as e:
        file_log("권한 확인 준비 실패: %r" % e)
        return None
    if lt is None:
        return can_write(Path(path))
    psd = ctypes.c_void_p()
    try:
        rc = adv.GetNamedSecurityInfoW(str(path), 1, 0x1 | 0x2 | 0x4, None, None, None, None, ctypes.byref(psd))
        if rc != 0:
            file_log("권한 표를 못 읽음 %s: %d" % (path, rc))
            return None
        gm = _GENERIC_MAPPING(0x120089, 0x120116, 0x1200A0, 0x1F01FF)  # 파일 GENERIC_READ/WRITE/EXECUTE/ALL
        ps = ctypes.create_string_buffer(256)
        psl, granted, status = W.DWORD(256), W.DWORD(), W.BOOL()
        if not adv.AccessCheck(psd, lt, _ADD_BITS, ctypes.byref(gm), ps, ctypes.byref(psl), ctypes.byref(granted),
                               ctypes.byref(status)):
            file_log("AccessCheck 실패 %s: %d" % (path, ctypes.get_last_error()))
            return None
        return bool(status.value)
    finally:
        if psd.value:
            k32.LocalFree(psd)
        k32.CloseHandle(lt)


def _sids_can_add(path, sids) -> bool:
    """(시험·진단용) 권한 표에 이 SID 들 가운데 하나에게 파일·폴더 만들기를 허락하는 항목이 이 폴더에 걸려 있나.
    그룹 소속·거부 항목은 따지지 않는다 — 실제 판정은 users_can_write 가 한다."""
    adv, k32 = _win()
    want = []
    for s in sids:
        p = ctypes.c_void_p()
        if adv.ConvertStringSidToSidW(s, ctypes.byref(p)):
            want.append(p)
    dacl, psd = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        if adv.GetNamedSecurityInfoW(str(path), 1, 0x4, None, None, ctypes.byref(dacl), None, ctypes.byref(psd)) != 0:
            raise OSError("권한 표를 못 읽음: %s" % path)
        if not dacl.value:
            return True
        info = (ctypes.c_uint32 * 3)()
        adv.GetAclInformation(dacl, info, ctypes.sizeof(info), 2)  # AclSizeInformation → AceCount
        for i in range(info[0]):
            ace = ctypes.c_void_p()
            if not adv.GetAce(dacl, i, ctypes.byref(ace)):
                continue
            typ, flags = ctypes.c_ubyte.from_address(ace.value).value, ctypes.c_ubyte.from_address(ace.value + 1).value
            mask = ctypes.c_uint32.from_address(ace.value + 4).value
            if typ == 0 and not flags & 0x08 and mask & _ADD_BITS == _ADD_BITS:
                if any(adv.EqualSid(ace.value + 8, w) for w in want):
                    return True
        return False
    finally:
        if psd.value:
            k32.LocalFree(psd)
        for w in want:
            k32.LocalFree(w)


def acl_save(path) -> str:
    """폴더 한 개의 권한 표(DACL)를 SDDL 문자열로 받는다. 예: 'D:PAI(A;OICI;FA;;;SY)…'"""
    adv, k32 = _win()
    psd = ctypes.c_void_p()
    rc = adv.GetNamedSecurityInfoW(str(path), 1, 0x4, None, None, None, None, ctypes.byref(psd))
    if rc != 0:
        raise OSError("권한 표를 못 읽음(%d): %s" % (rc, path))
    try:
        s = ctypes.c_wchar_p()
        if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(psd, 1, 0x4, ctypes.byref(s), None):
            raise OSError("권한 표를 글자로 못 바꿈(%d): %s" % (ctypes.get_last_error(), path))
        try:
            return s.value
        finally:
            k32.LocalFree(s)
    finally:
        k32.LocalFree(psd)


def acl_restore(path, sddl: str):
    """acl_save 로 받은 권한 표를 그 폴더에 되돌린다. 폴더 주인이면 일반 권한으로도 된다(WRITE_DAC).
    물려받는 항목은 Windows 가 부모에서 다시 계산하고, 하위 폴더·파일에도 다시 물려준다(SetNamedSecurityInfo)."""
    from ctypes import wintypes as W
    adv, k32 = _win()
    psd = ctypes.c_void_p()
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(psd), None):
        raise OSError("기록한 권한 표가 깨짐(%d)" % ctypes.get_last_error())
    try:
        present, defaulted, dacl = W.BOOL(), W.BOOL(), ctypes.c_void_p()
        if not adv.GetSecurityDescriptorDacl(psd, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)):
            raise OSError("권한 표를 못 읽음(%d)" % ctypes.get_last_error())
        flags = sddl[2:sddl.find("(")] if sddl.startswith("D:") and "(" in sddl else ""
        si = 0x4 | (0x80000000 if "P" in flags else 0x20000000)  # PROTECTED / UNPROTECTED_DACL_SECURITY_INFORMATION
        rc = adv.SetNamedSecurityInfoW(str(path), 1, si, None, None, dacl, None)
        if rc != 0:
            raise OSError("권한 표를 못 되돌림(%d): %s" % (rc, path))
    finally:
        k32.LocalFree(psd)


def _icacls(args):
    """icacls 를 부른다 → (끝값, 출력). 창을 띄우지 않는다."""
    r = subprocess.run(["icacls"] + [str(a) for a in args], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = (r.stdout + r.stderr).decode("mbcs" if os.name == "nt" else "utf-8", "replace").strip()
    return r.returncode, out


def ensure_profile_writable(game: Path, st: dict, journal, log) -> str:
    """R2Northstar 에 게임(일반 권한)이 쓸 수 있게 한다. → "ok"(원래 됨) · "granted"(이번에 줌) · "kept"(지난 설치가 준 그대로)
    · "unknown"(못 알아봐 그대로 둠). 원래 권한 표는 처음 줄 때 한 번만 기록한다(다시 설치해도 처음 상태를 잃지 않는다)."""
    d = Path(game) / NS_DIR
    rec = st.get("profile_acl")
    can = users_can_write(d)
    if can is None:
        file_log("R2Northstar 권한을 확인하지 못해 그대로 둠")
        return "unknown"
    if can:
        return "kept" if rec else "ok"
    saved = acl_save(d)
    rc, out = _icacls([d, "/grant", "*%s:(OI)(CI)M" % USERS_SID, "/q"])
    if rc != 0:
        raise OSError("R2Northstar 폴더에 쓰기 권한을 주지 못함(%d): %s" % (rc, out))
    journal.acl(d, saved)
    if not rec:
        st["profile_acl"] = {"dir": NS_DIR, "sid": USERS_SID, "saved_sddl": saved}
    file_log("R2Northstar 에 Users 수정 권한을 줌 (원래 %s)" % saved)
    if users_can_write(d) is False:
        raise OSError("R2Northstar 에 권한을 줬는데도 일반 사용자가 쓸 수 없음(거부 항목이 있는 듯)")
    log("게임 폴더가 일반 사용자에게 쓰기 금지라, Northstar 가 기록을 쓰는 R2Northstar 폴더에만 쓰기 권한을 줬어요.")
    return "granted"


# ================================================================ 모드·Northstar 살피기

def read_mod(folder: Path):
    try:
        d = loads_loose((Path(folder) / "mod.json").read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not d.get("Name"):
        return None
    return {"name": str(d["Name"]), "version": str(d.get("Version", "")),
            "required": d.get("RequiredOnClient") is True, "folder": Path(folder).name}


def list_mods(game: Path):
    md = Path(game) / MODS_REL
    out = []
    if md.is_dir():
        for f in sorted(md.iterdir(), key=lambda x: x.name.lower()):
            if f.is_dir():
                m = read_mod(f)
                if m:
                    out.append(m)
    return out


def northstar_info(game: Path) -> dict:
    game = Path(game)
    present = (game / NS_DIR / "Northstar.dll").is_file() or (game / "Northstar.dll").is_file()
    proxy = (game / "bin" / "x64_retail" / "wsock32.dll").is_file()
    m = read_mod(game / MODS_REL / "Northstar.Client")
    return {"present": present, "proxy": proxy, "version": m["version"] if m else ""}


def load_state(game: Path):
    p = Path(game) / STATE_FILE
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None


# ================================================================ 압축 파일

def safe_members(zf: zipfile.ZipFile, prefix=""):
    """(항목, 상대경로) — 게임 폴더 밖으로 나가는 이름(Zip Slip)은 버린다."""
    for info in zf.infolist():
        name = (info.filename or "").replace("\\", "/")
        if not name.startswith(prefix):
            continue
        rel = name[len(prefix):]
        if not rel or rel.endswith("/"):
            continue
        if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
            file_log("압축 안의 이상한 이름을 건너뜀: %r" % name)
            continue
        parts = [x for x in rel.split("/") if x not in ("", ".")]
        if not parts or ".." in parts or any(":" in x for x in parts):
            file_log("압축 안의 이상한 이름을 건너뜀: %r" % name)
            continue
        yield info, "/".join(parts)


def payload_path(override=None) -> Path:
    return Path(override) if override else HERE / MOD_ZIP


def check_payload(path: Path, man: dict):
    """(zip 안 접두어, 모드 버전, sha256). 문제가 있으면 UserError."""
    path = Path(path)
    if not path.is_file():
        raise UserError(NO_PAYLOAD_MSG)
    sha = sha256_file(path)
    want = man.get("mod_sha256")
    damaged = UserError("한글패치 파일이 손상됐어요. 사이트에서 다시 받아 주세요.")
    if want and sha != want:
        raise damaged
    try:
        with zipfile.ZipFile(path) as z:
            names = [n.replace("\\", "/") for n in z.namelist()]
            if MOD_NAME + "/mod.json" in names:
                prefix = MOD_NAME + "/"
            elif "mod.json" in names:
                prefix = ""
            else:
                tops = [n for n in names if n.endswith("/mod.json") and n.count("/") == 1]
                if not tops:
                    raise damaged
                prefix = tops[0][:-len("mod.json")]
            d = loads_loose(z.read(prefix + "mod.json"))
    except (zipfile.BadZipFile, ValueError, KeyError, OSError):
        raise damaged
    if not isinstance(d, dict) or d.get("Name") != MOD_NAME or not d.get("Version"):
        raise damaged
    return prefix, str(d["Version"]), sha


def inspect_northstar_zip(path: Path) -> dict:
    """공식 Northstar 릴리스 zip 인지 본다 — NorthstarLauncher.exe + R2Northstar/Northstar.dll + wsock32 프록시."""
    path = Path(path)
    bad = UserError("이 파일은 Northstar 압축 파일이 아니거나 일부가 빠져 있어요:\n%s" % path.name)
    try:
        with zipfile.ZipFile(path) as zf:
            names = [n.replace("\\", "/") for n in zf.namelist()]
            low = {n.lower(): n for n in names}
            launchers = sorted((n for n in names if n.split("/")[-1].lower() == "northstarlauncher.exe"), key=len)
            if not launchers:
                raise bad
            prefix = launchers[0][:-len("NorthstarLauncher.exe")]
            for need in ("R2Northstar/Northstar.dll", "bin/x64_retail/wsock32.dll"):
                if (prefix + need).lower() not in low:
                    raise bad
            ver = ""
            m = NS_ZIP_RE.match(path.name)
            if m:
                ver = m.group(1)
            else:
                key = (prefix + "R2Northstar/mods/Northstar.Client/mod.json").lower()
                if key in low:
                    try:
                        ver = str(loads_loose(zf.read(low[key])).get("Version", ""))
                    except (ValueError, AttributeError):
                        pass
    except (zipfile.BadZipFile, OSError):
        raise UserError("Northstar 압축 파일이 깨져 있어요. 다시 받아 주세요:\n%s" % path.name)
    return {"prefix": prefix, "version": ver}


def _ver_key(name):
    m = NS_ZIP_RE.match(name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def local_northstar_zip():
    try:
        c = [p for p in HERE.iterdir() if p.is_file() and NS_ZIP_RE.match(p.name)]
    except OSError:
        return None
    c.sort(key=lambda p: _ver_key(p.name), reverse=True)
    return c[0] if c else None


def _http(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "HangulPatchStudio-TF2-Korean-Installer",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 (https 고정, 시험 때만 로컬 주소)


def latest_release():
    url = os.environ.get("HPS_TF2_NS_API") or NS_API
    with _http(url, 20) as r:
        d = json.loads(r.read().decode("utf-8"))
    for a in d.get("assets") or []:
        if NS_ZIP_RE.match(a.get("name", "")):
            dg = a.get("digest") or ""
            return {"tag": d.get("tag_name", ""), "name": a["name"], "url": a["browser_download_url"],
                    "size": int(a.get("size") or 0), "sha256": dg.split(":", 1)[1].lower() if dg.startswith("sha256:") else ""}
    raise RuntimeError("최신 릴리스에 Northstar.release zip 이 없음")


def download(info, log, progress=None) -> Path:
    dst = Path(tempfile.gettempdir()) / ("hps-tf2-" + info["name"])
    if dst.is_file() and info["sha256"] and sha256_file(dst) == info["sha256"]:
        file_log("지난번에 받아 둔 파일을 다시 씀: %s" % dst)
        return dst
    part = dst.with_name(dst.name + ".part")
    h = hashlib.sha256()
    done, last = 0, -1
    with _http(info["url"], 60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if total:
                pct = done * 100 // total
                if pct != last:
                    last = pct
                    if progress:
                        progress(done / total)
                    if pct % 25 == 0 and pct:
                        log("  받는 중 %d%%" % pct)
    if info["sha256"] and h.hexdigest() != info["sha256"]:
        part.unlink()
        raise UserError("받은 Northstar 파일이 공식 파일과 달라요.\n잠시 뒤 다시 설치해 주세요.")
    os.replace(part, dst)
    return dst


def obtain_northstar(opts, log, progress=None):
    """(zip 경로, 어디서 왔나, 다 쓰고 지울 임시 파일인가)."""
    if opts.get("northstar_zip"):
        p = Path(opts["northstar_zip"])
        if not p.is_file():
            raise UserError("지정한 Northstar 파일이 없어요:\n%s" % p)
        return p, "지정한 파일 " + p.name, False
    if opts.get("download", True):
        try:
            info = latest_release()
            log("Northstar 를 공식 GitHub 에서 받는 중이에요 (%s, 약 %dMB)..." % (info["tag"], max(1, round(info["size"] / 1_000_000))))
            p = download(info, log, progress)
            return p, "GitHub " + info["tag"], True
        except UserError:
            raise
        except Exception as e:  # 인터넷 없음·GitHub 막힘 → 옆에 둔 zip 으로
            file_log("Northstar 받기 실패: %r\n%s" % (e, traceback.format_exc()))
    local = local_northstar_zip()
    if local is not None:
        log("인터넷에서 받지 못해서 옆에 둔 Northstar 압축 파일을 써요 (%s)." % local.name)
        return local, "옆에 둔 파일 " + local.name, False
    raise UserError(NO_NORTHSTAR_MSG, kind="northstar")


# ================================================================ 되돌리기 장부

class Journal:
    """설치 중 실패하면 거꾸로 되돌린다."""

    def __init__(self):
        self.ops = []

    def wrote(self, path, before):
        self.ops.append(("file", Path(path), before))

    def placed(self, path):
        self.ops.append(("placed", Path(path)))

    def placed_dir(self, path):
        self.ops.append(("placed_dir", Path(path)))

    def moved(self, src, dst):
        self.ops.append(("moved", Path(src), Path(dst)))

    def mkdir(self, path):
        self.ops.append(("mkdir", Path(path)))

    def acl(self, path, saved):
        self.ops.append(("acl", Path(path), saved))

    def rollback(self) -> int:
        """되돌린 일의 수(0 이면 이번에 바꾼 것이 없었다)."""
        n = len(self.ops)
        for op in reversed(self.ops):
            try:
                if op[0] == "file":
                    if op[2] is None:
                        if op[1].exists():
                            op[1].unlink()
                    else:
                        write_atomic(op[1], op[2])
                elif op[0] == "placed":
                    if op[1].exists():
                        op[1].unlink()
                elif op[0] == "placed_dir":
                    if op[1].exists():
                        rmtree_retry(op[1])
                elif op[0] == "moved":
                    if op[2].exists() and not op[1].exists():
                        _retry(lambda: os.replace(op[2], op[1]))
                elif op[0] == "mkdir":
                    op[1].rmdir()
                elif op[0] == "acl":
                    if op[1].exists():
                        acl_restore(op[1], op[2])
            except OSError as e:
                file_log("되돌리기 실패 %s: %r" % (op, e))
        self.ops = []
        return n


def ensure_dirs(game: Path, rel_dir, journal: Journal, created: list):
    cur = Path(game)
    for part in Path(rel_dir).parts:
        cur = cur / part
        if not cur.exists():
            cur.mkdir()
            journal.mkdir(cur)
            created.append(cur.relative_to(game).as_posix())
        elif not cur.is_dir():
            raise UserError("게임 폴더에 폴더 대신 같은 이름의 파일이 있어요:\n%s" % cur)


def is_link(p) -> bool:
    """심볼릭 링크·정션(윈도우 mklink /J)인가. 정리할 때 이런 것은 따라 들어가지도, 지우지도 않는다 —
    윈도우는 정션에 rmdir 하면 연결이 지워지고, rglob 은 정션 안(게임 폴더 밖일 수 있다)까지 들어간다."""
    try:
        st = os.lstat(str(p))
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT


def walk_nolink(root: Path):
    """root 아래를 링크·정션을 따라가지 않고 훑는다 → (폴더 목록, 파일·링크 목록)."""
    dirs, leaves, stack = [], [], [Path(root)]
    while stack:
        d = stack.pop()
        try:
            entries = list(os.scandir(str(d)))
        except OSError:
            continue
        for e in entries:
            p = Path(e.path)
            if is_link(p):
                leaves.append(p)
            elif e.is_dir(follow_symlinks=False):
                dirs.append(p)
                stack.append(p)
            else:
                leaves.append(p)
    return dirs, leaves


def remove_dirs(game: Path, rels):
    """우리가 만든 폴더 — 비어 있을 때만, 깊은 것부터 지운다(그 자리가 링크·정션으로 바뀌었으면 안 건드린다)."""
    for rel in sorted(set(rels), key=lambda r: r.count("/"), reverse=True):
        d = Path(game) / rel
        if is_link(d):
            continue
        try:
            d.rmdir()
        except OSError:
            pass


def prune_empty(root: Path):
    """root 아래 빈 폴더를 깊은 것부터 지운다(root 도 비면). 파일은 안 지우고, 링크·정션은 따라가지도 지우지도 않는다."""
    if not root.is_dir() or is_link(root):
        return
    dirs, _ = walk_nolink(root)
    for d in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass
    try:
        root.rmdir()
    except OSError:
        pass


def cleanup_staging(game: Path):
    p = Path(game) / STAGING_DIR
    if p.exists():
        try:
            rmtree_retry(p)
        except OSError as e:
            file_log("임시 폴더를 못 지움 %s: %r" % (p, e))


def touch(st: dict, key: str, path_str: str, raw_now):
    """이 파일을 처음 바꿀 때의 모습을 기록한다. 이미 기록이 있으면 처음 모습은 그대로 두고,
    그 사이 누가(게임이) 파일을 다시 썼는지만 표시한다(되돌릴 때 바이트 복원 대신 값만 되돌리게)."""
    rec = st.get(key)
    if rec is None:
        rec = {"path": path_str, "existed": raw_now is not None, "before_b64": b64e(raw_now),
               "written_sha256": None, "pristine": True}
        st[key] = rec
    elif rec.get("written_sha256") and (raw_now is None or sha256_bytes(raw_now) != rec["written_sha256"]):
        rec["pristine"] = False
    return rec


# ================================================================ 설치 단계

def place_northstar(game: Path, zpath: Path, info: dict, journal: Journal, progress=None, prev=None) -> dict:
    """zip 을 게임 폴더에 푼다. prev 는 지난번에 **우리가** 넣은 Northstar 기록(다시 넣는 경우).

    겹치는 파일이 우리가 지난번에 넣은 그 파일(sha256 같음)이면 사람의 원래 파일이 아니므로 백업하지 않는다
    — 백업하면 제거할 때 '원래 파일' 로 되돌려 Northstar 가 남는다. 설치가 실패하면 되살리도록 임시 폴더로만 옮긴다."""
    files, backups, created = [], [], []
    prev = prev or {}
    ours = {f["path"].lower(): f.get("sha256") for f in prev.get("files") or [] if isinstance(f, dict)}
    old_dir = game / STAGING_DIR / "ns-old"
    with zipfile.ZipFile(zpath) as zf:
        members = list(safe_members(zf, info["prefix"]))
        total = sum(i.file_size for i, _ in members) or 1
        done, last = 0, -1
        for i, rel in members:
            dst = game / rel
            ensure_dirs(game, Path(rel).parent, journal, created)
            if dst.is_dir():
                raise UserError("게임 폴더에 파일 대신 같은 이름의 폴더가 있어요:\n%s" % dst)
            if dst.exists():
                want = ours.get(rel.lower())
                if want and sha256_file(dst) == want:
                    # 지난번에 우리가 넣은 파일 — 백업하지 않는다(실패하면 되살리게 임시 폴더로만).
                    tmp_old = old_dir / rel
                    tmp_old.parent.mkdir(parents=True, exist_ok=True)
                    _retry(lambda: os.replace(dst, tmp_old))
                    journal.moved(dst, tmp_old)
                else:
                    # 사람의 원래 파일은 지우지 않고 옆에 옮겨 둔다(지울 때 되돌린다). 같은 자리의 백업이 이미 있으면
                    # 덮지 않고 새 이름으로 — 무엇도 잃지 않게.
                    bk = game / BACKUP_DIR / rel
                    if bk.exists():
                        bk = bk.with_name(bk.name + ".%d" % int(time.time() * 1000))
                    bk.parent.mkdir(parents=True, exist_ok=True)
                    _retry(lambda: os.replace(dst, bk))
                    journal.moved(dst, bk)
                    backups.append({"path": rel, "backup": bk.relative_to(game).as_posix()})
            tmp = dst.with_name(dst.name + ".hps-new")
            h = hashlib.sha256()
            try:
                with zf.open(i) as src, open(tmp, "wb") as out:
                    for chunk in iter(lambda: src.read(1 << 20), b""):
                        out.write(chunk)
                        h.update(chunk)
                _retry(lambda: os.replace(tmp, dst))
            finally:
                if tmp.exists():
                    tmp.unlink()
            journal.placed(dst)
            files.append({"path": rel, "sha256": h.hexdigest()})
            done += i.file_size
            pct = done * 100 // total
            if progress and pct != last:
                last = pct
                progress(done / total)
    return {"installed_by_us": True, "version": info["version"], "files": files, "backups": backups, "dirs_created": created}


def place_mod(game: Path, payload: Path, prefix: str, journal: Journal, created: list):
    stage_root = game / STAGING_DIR / "mod"
    stage = stage_root / MOD_NAME
    stage.mkdir(parents=True)
    with zipfile.ZipFile(payload) as zf:
        for i, rel in safe_members(zf, prefix):
            out = stage / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(i) as src, open(out, "wb") as f:
                shutil.copyfileobj(src, f, 1 << 20)
    if not (stage / "mod.json").is_file():
        raise UserError("한글패치 파일이 손상됐어요. 사이트에서 다시 받아 주세요.")
    ensure_dirs(game, MODS_REL, journal, created)
    dst = game / MODS_REL / MOD_NAME
    if dst.exists():
        old = game / STAGING_DIR / "old-mod"
        _retry(lambda: os.replace(dst, old))
        journal.moved(dst, old)
    _retry(lambda: os.replace(stage, dst))
    journal.placed_dir(dst)


def _json_style(raw):
    """(들여쓰기, 줄바꿈, 끝 줄바꿈 여부) — 원래 파일 모양을 따른다(탭 들여쓰기 포함). 없으면 Northstar(PrettyWriter) 모양."""
    if not raw:
        return 4, "\n", False
    text = raw.decode("utf-8", errors="replace")
    m = re.search(r"\n([ \t]+)\S", text)  # 첫 번째로 들여 쓴 줄 = 한 단계
    indent = (m.group(1) if "\t" in m.group(1) else len(m.group(1))) if m else 4
    return indent, ("\r\n" if "\r\n" in text else "\n"), text.endswith("\n")


def _dump_json(obj, raw_style) -> bytes:
    indent, nl, trail = _json_style(raw_style)
    s = json.dumps(obj, ensure_ascii=False, indent=indent)
    if nl != "\n":
        s = s.replace("\n", nl)
    bom = b"\xef\xbb\xbf" if raw_style and raw_style.startswith(b"\xef\xbb\xbf") else b""
    return bom + (s + (nl if trail else "")).encode("utf-8")


def caption_autoenable(mod_dir: Path, enable: bool) -> str:
    """모드가 게임을 처음 켤 때 자막을 한 번 켜게 둘지. 문서 폴더(profile.cfg)는 건드리지 않는다.

    켜기: 아무것도 안 한다(모드의 mod.json 기본값 "0" 그대로 — 모드가 첫 실행 때 켠다) → 'auto'.
    끄기: mod.json 의 ConVars 에서 hps_tf2kr_cc_init 의 DefaultValue 를 "1" 로(이미 켠 것으로 친다) → 'off'.
    그 ConVar 가 없는 옛 모드면 모드가 자막을 안 건드리므로 아무것도 안 한다 → 'unsupported'.
    mod.json 은 JSON 으로 읽고 쓰되 나머지 내용·순서·들여쓰기·줄바꿈을 그대로 둔다. 모드 폴더는 제거 때 통째로
    지우므로 따로 되돌릴 기록은 없다."""
    p = Path(mod_dir) / "mod.json"
    raw, doc, ent = _read_cc(p)
    if ent is None:
        file_log("mod.json 에 %s 가 없음 — 모드가 자막을 켜지 않는 판" % CC_INIT_CVAR)
        return "unsupported"
    if enable:
        return "auto"
    if ent.get("DefaultValue") != "1":
        ent["DefaultValue"] = "1"
        write_atomic(p, _dump_json(doc, raw))
    return "off"


def _read_cc(p: Path):
    """(mod.json 바이트, JSON, hps_tf2kr_cc_init 항목 또는 None)."""
    raw = Path(p).read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        doc = loads_loose(raw)
    cv = doc.get("ConVars") if isinstance(doc, dict) else None
    ent = next((c for c in cv if isinstance(c, dict) and c.get("Name") == CC_INIT_CVAR), None) if isinstance(cv, list) else None
    return raw, doc, ent


def caption_state(mod_dir: Path):
    """설치된 모드가 첫 실행 때 자막을 켜나 — 'auto' | 'off' | 'unsupported' | None(모드 없음·못 읽음). 읽기만."""
    try:
        _, _, ent = _read_cc(Path(mod_dir) / "mod.json")
    except (OSError, ValueError):
        return None
    if ent is None:
        return "unsupported"
    return "off" if str(ent.get("DefaultValue")) == "1" else "auto"


_ABSENT = object()


def update_enabledmods(game: Path, mod_version: str, st: dict, journal: Journal, log, warnings=None):
    p = game / ENABLED_REL
    raw = read_or_none(p)
    doc = None
    if raw is not None:
        try:
            doc = loads_loose(raw)
        except ValueError:
            doc = None
    valid = (isinstance(doc, dict) and isinstance(doc.get("Version"), int)
             and not isinstance(doc.get("Version"), bool) and doc["Version"] >= 1)
    mods = list_mods(game)
    if valid:
        new = json.loads(json.dumps(doc))
    else:
        # 파일이 없으면 Northstar 가 첫 실행 때 전부 켠 채로 만든다 — 미리 만들어 둔다.
        # 옛 꼴({"모드": true})이면 그 값을 이어받는다.
        old = doc if isinstance(doc, dict) else {}
        new = {"Version": 1}
        for m in mods:
            if m["version"]:
                en = old.get(m["name"]) if isinstance(old.get(m["name"]), bool) else True
                new.setdefault(m["name"], {})[m["version"]] = en
    custom_before = {}
    for m in mods:
        if m["name"] != CUSTOM_MOD or not m["version"]:
            continue
        obj = new.get(CUSTOM_MOD)
        if not isinstance(obj, dict):
            obj = {}
            new[CUSTOM_MOD] = obj
        cur = obj.get(m["version"])
        if cur is not False:
            custom_before[m["version"]] = cur if isinstance(cur, bool) else None
            obj[m["version"]] = False
    others = [m["name"] for m in mods if m["required"] and m["name"] not in (CUSTOM_MOD, MOD_NAME)
              and (new.get(m["name"]) or {}).get(m["version"]) is not False]
    if others:
        file_log("참고: 멀티 버튼을 잠글 수 있는 다른 모드(RequiredOnClient)가 켜져 있음: %s" % ", ".join(others))
        if warnings is not None:
            warnings.append("켜져 있는 다른 모드(%s) 때문에 멀티 버튼이 잠길 수 있어요.\n"
                            "멀티가 안 눌리면 게임 메인 화면의 모드(Mods) 메뉴에서 그 모드를 꺼 주세요." % ", ".join(others))
    ours_prev = new.get(MOD_NAME, _ABSENT) if valid else _ABSENT
    new[MOD_NAME] = {mod_version: True}
    if raw is not None and valid and new == doc:
        file_log("enabledmods.json: 바꿀 것 없음")
        return
    data = _dump_json(new, raw if valid else None)
    journal.wrote(p, raw)
    write_atomic(p, data)
    rec = touch(st, "enabledmods", ENABLED_REL, raw)
    rec["written_sha256"] = sha256_bytes(data)
    cb = rec.setdefault("custom_before", {})
    for v, b in custom_before.items():
        cb.setdefault(v, b)
    if "ours_had" not in rec:
        rec["ours_had"] = ours_prev is not _ABSENT
        rec["ours_before"] = None if ours_prev is _ABSENT else ours_prev
    if custom_before:
        log("공식 멀티를 막는 Northstar.Custom 모드를 껐어요.")


def set_run_file(game: Path, st: dict, journal: Journal):
    p = game / RUN_FILE
    raw = read_or_none(p)
    if raw is not None and not raw.startswith(b"0"):
        file_log("run_northstar.txt 는 이미 켜져 있음: %r" % raw[:20])
        return
    data = b"1"
    journal.wrote(p, raw)
    write_atomic(p, data)
    rec = touch(st, "run_northstar", RUN_FILE, raw)
    rec["written_sha256"] = sha256_bytes(data)


def merged_args(raw):
    """(새 바이트, 더한 낱말). 이미 다 있으면 (None, [])."""
    text = (raw or b"").decode("latin-1")  # 바이트를 그대로 되살릴 수 있는 디코딩
    tokens = text.split()
    add = [w for w in ARG_WORDS if w not in tokens]
    if not add:
        return None, []
    body = text.rstrip()
    tail = text[len(body):]
    return ((body + " " if body else "") + " ".join(add) + tail).encode("latin-1"), add


def strip_words(text: str, words) -> str:
    """우리가 더한 낱말만 (앞 공백째) 뺀다 — 마지막으로 나온 것 하나씩."""
    for w in words:
        ms = list(re.finditer(r"[ \t]*(?<!\S)" + re.escape(w) + r"(?!\S)", text))
        if ms:
            m = ms[-1]
            text = text[:m.start()] + text[m.end():]
    return text


def set_args_file(game: Path, st: dict, journal: Journal):
    p = game / ARGS_FILE
    raw = read_or_none(p)
    if raw and "-northstar" in raw.decode("latin-1").split():
        file_log("주의: ns_startup_args.txt 에 -northstar 가 들어 있음(Northstar 가 켤 때마다 경고 창을 띄운다). 사람 낱말이라 그대로 둠.")
    data, add = merged_args(raw)
    if data is None:
        file_log("ns_startup_args.txt: 이미 %s 가 다 있음" % " ".join(ARG_WORDS))
        return
    journal.wrote(p, raw)
    write_atomic(p, data)
    rec = touch(st, "startup_args", ARGS_FILE, raw)
    rec["written_sha256"] = sha256_bytes(data)
    added = rec.setdefault("added", [])
    for w in add:
        if w not in added:
            added.append(w)


def plan(game, opts=None) -> dict:
    """설치하면 무엇을 할지 — 아무것도 바꾸지 않는다(준비 화면·--dry-run)."""
    opts = opts or {}
    game = Path(game)
    ns = northstar_info(game)
    st = load_state(game)
    files_mode = bool(opts.get("launch_files"))
    args_raw = read_or_none(game / ARGS_FILE)
    new_args, add = merged_args(args_raw)
    run_raw = read_or_none(game / RUN_FILE)
    mods = list_mods(game)
    custom = [m for m in mods if m["name"] == CUSTOM_MOD]
    local = local_northstar_zip()
    if ns["present"]:
        ns_action = "keep"
    elif opts.get("northstar_zip"):
        ns_action = "given"
    elif opts.get("download", True):
        ns_action = "download"
    else:
        ns_action = "local" if local else "missing"
    return {
        "game": str(game),
        "northstar": {"action": ns_action, "present": ns["present"], "version": ns["version"], "proxy": ns["proxy"],
                      "ours": bool(st and (st.get("northstar") or {}).get("installed_by_us")),
                      "local_zip": local.name if local else None},
        "mod": {"installed": (game / MODS_REL / MOD_NAME).is_dir(), "state_version": (st or {}).get("version")},
        "custom_mod": [m["version"] for m in custom],
        "launch": {"mode": "files" if files_mode else "steam-option", "line": LAUNCH_LINE},
        "run_northstar": {"now": None if run_raw is None else run_raw.decode("latin-1"),
                          "will_write": files_mode and (run_raw is None or run_raw.startswith(b"0"))},
        "startup_args": {"now": None if args_raw is None else args_raw.decode("latin-1"),
                         "after": ((new_args or args_raw or b"") if files_mode else (args_raw or b"")).decode("latin-1"),
                         "add": add if files_mode else []},
        # 문서 폴더는 보지 않는다 — 켜기면 모드가 첫 실행 때 켜고, 끄기면 모드 mod.json 의 기본값만 바꾼다.
        "subtitles": {"want": bool(opts.get("subtitles", True)),
                      "how": "mod-first-run" if opts.get("subtitles", True) else "mod-default-off"},
        "writable": can_write(game),
        # 게임(일반 권한)이 R2Northstar 에 쓸 수 있나 — 아직 없으면 물려줄 게임 폴더를 본다. False 면 설치 때 그 폴더에만 권한을 준다.
        "profile_writable": users_can_write(game / NS_DIR if (game / NS_DIR).is_dir() else game),
        "running": running_game(),
    }


def install(game, opts=None, log=print, progress=None) -> dict:
    """설치. 실패하면 이번에 바꾼 것을 모두 되돌리고 예외를 올린다(예외의 hps_rolled_back = 되돌린 일의 수)."""
    opts = opts or {}
    game = Path(game)
    if not is_game_dir(game):
        raise UserError("이 폴더에는 타이탄폴 2 가 없어요.\n(Titanfall2.exe 를 찾지 못했어요)\n%s" % game)
    man = load_manifest()
    payload = payload_path(opts.get("payload"))
    prefix, mod_version, mod_sha = check_payload(payload, man)
    if running_game():
        raise UserError(RUNNING_MSG)
    if not can_write(game):
        raise UserError(NEED_ADMIN_MSG, kind="admin")
    file_log("=== 설치 시작 game=%s version=%s opts=%s" % (game, man.get("version"), {k: v for k, v in opts.items()}))
    cleanup_staging(game)
    prev = load_state(game)
    st = json.loads(json.dumps(prev)) if prev else {}
    journal = Journal()
    dl_temp = None
    warnings = []
    result = {"ok": False, "game": str(game)}
    try:
        ns = northstar_info(game)
        prev_ns = st.get("northstar") or {}
        if ns["present"]:
            ver = ns["version"] or prev_ns.get("version", "")
            if prev_ns.get("installed_by_us"):
                log("Northstar 는 지난번에 넣은 것을 그대로 써요%s." % (" (%s)" % ver if ver else ""))
            else:
                st["northstar"] = {"installed_by_us": False, "version": ns["version"]}
                log("Northstar 가 이미 있어요%s. 그대로 써요." % (" (%s)" % ver if ver else ""))
            if not ns["proxy"]:
                warnings.append("게임 폴더의 Northstar 가 오래된 버전이라, 스팀으로 켜면 한글패치가 안 켜져요.\n"
                                "Northstar 를 새 버전으로 바꾼 뒤 이 마법사를 한 번 더 실행해 주세요.")
                file_log("주의: bin/x64_retail/wsock32.dll(Northstar 프록시)이 없음")
            result["northstar"] = {"action": "keep", "version": ns["version"]}
        else:
            zpath, source, is_temp = obtain_northstar(opts, log, progress)
            if is_temp:
                dl_temp = zpath
            info = inspect_northstar_zip(zpath)
            log("Northstar 를 게임 폴더에 넣는 중이에요 (%s)..." % info["version"])
            ours = prev_ns if prev_ns.get("installed_by_us") else None
            rec = place_northstar(game, zpath, info, journal, progress, prev=ours)
            if progress:
                progress(None)
            rec["source"] = source
            rec["zip_sha256"] = sha256_file(zpath)
            if ours:
                # 지난번에 넣은 Northstar 가 사라져서 다시 넣는 경우 — 처음 옮겨 둔 원래 파일 기록과
                # 이번 zip 에 없는 옛 파일 기록을 잇는다(지울 때 둘 다 해시로 확인하고 지운다).
                rec["backups"] = list(ours.get("backups") or []) + rec["backups"]
                now_paths = {f["path"].lower() for f in rec["files"]}
                rec["files"] = rec["files"] + [f for f in ours.get("files") or []
                                               if isinstance(f, dict) and f["path"].lower() not in now_paths]
                rec["dirs_created"] = sorted(set(ours.get("dirs_created") or []) | set(rec["dirs_created"]))
            st["northstar"] = rec
            log("Northstar 를 넣었어요 (%s)." % info["version"])
            result["northstar"] = {"action": "installed", "version": info["version"], "source": source,
                                   "files": len(rec["files"]), "backups": len(rec["backups"])}
        created = st.setdefault("dirs_created", [])
        place_mod(game, payload, prefix, journal, created)
        sub = caption_autoenable(game / MODS_REL / MOD_NAME, bool(opts.get("subtitles", True)))
        st["mod"] = {"dir": MODS_REL + "/" + MOD_NAME, "version": mod_version, "sha256": mod_sha, "subtitles": sub}
        log("한글패치를 넣었어요.")
        if sub == "auto":
            log("게임을 처음 켤 때 자막이 켜져요.")
        elif sub == "off":
            log("자막은 게임 설정 그대로 둬요.")
        update_enabledmods(game, mod_version, st, journal, log, warnings)
        profile = ensure_profile_writable(game, st, journal, log)
        if opts.get("launch_files"):
            # 시험용: 실행 옵션 없이 파일로 켠다. -vanilla·-noallocconsole 은 이렇게는 안 먹는다(README).
            set_run_file(game, st, journal)
            set_args_file(game, st, journal)
            log("(시험용) run_northstar.txt·ns_startup_args.txt 를 썼어요.")
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        st.update({"schema": SCHEMA, "game": str(game), "version": man.get("version", ""),
                   "tr_round": man.get("tr_round"), "installed_at": now})
        st.setdefault("first_installed_at", now)
        sp = game / STATE_FILE
        journal.wrote(sp, read_or_none(sp))
        write_atomic(sp, json.dumps(st, ensure_ascii=False, indent=1).encode("utf-8"))
    except BaseException as e:
        file_log("설치 실패 — 되돌림: %r\n%s" % (e, traceback.format_exc()))
        n = journal.rollback()
        try:
            e.hps_rolled_back = n
        except Exception:
            pass
        cleanup_staging(game)
        prune_empty(game / BACKUP_DIR)
        raise
    cleanup_staging(game)
    prune_empty(game / BACKUP_DIR)
    if dl_temp is not None:
        try:
            dl_temp.unlink()
        except OSError:
            pass
    for w in warnings:
        file_log("알림: " + w.replace("\n", " "))
    result.update({"ok": True, "subtitles": sub, "mod_version": mod_version, "version": man.get("version", ""),
                   "state": str(game / STATE_FILE), "warnings": warnings, "profile_acl": profile,
                   "launch": {"mode": "files" if opts.get("launch_files") else "steam-option", "line": LAUNCH_LINE}})
    file_log("=== 설치 끝 %s" % json.dumps(result, ensure_ascii=False))
    return result


# ================================================================ 제거

def _undo_file(path: Path, rec: dict, semantic):
    """우리가 쓴 그대로면 원래 바이트로, 아니면 semantic(현재 바이트) → 새 바이트(None=지움)."""
    cur = read_or_none(path)
    if cur is None:
        return "gone"
    if rec.get("pristine", True) and rec.get("written_sha256") and sha256_bytes(cur) == rec["written_sha256"]:
        if rec.get("existed"):
            write_atomic(path, b64d(rec.get("before_b64")) or b"")
        else:
            path.unlink()
        return "restored"
    new = semantic(cur)
    if new is None:
        path.unlink()
        return "removed"
    if new != cur:
        write_atomic(path, new)
        return "reverted"
    return "unchanged"


def _semantic_enabledmods(rec):
    def fn(cur):
        try:
            doc = loads_loose(cur)
        except ValueError:
            return cur
        if not isinstance(doc, dict):
            return cur
        if rec.get("ours_had"):
            doc[MOD_NAME] = rec.get("ours_before")
        else:
            doc.pop(MOD_NAME, None)
        obj = doc.get(CUSTOM_MOD)
        if isinstance(obj, dict):
            for ver, before in (rec.get("custom_before") or {}).items():
                if obj.get(ver) is False:  # 그 사이 사람이 켰으면 건드리지 않는다
                    if before is None:
                        obj.pop(ver, None)
                    else:
                        obj[ver] = before
            if not obj:
                doc.pop(CUSTOM_MOD, None)
        return _dump_json(doc, cur)
    return fn


def _semantic_args(rec):
    def fn(cur):
        text = strip_words(cur.decode("latin-1"), rec.get("added") or [])
        if not rec.get("existed") and not text.strip():
            return None
        return text.encode("latin-1")
    return fn


def _semantic_subtitles(rec):
    def fn(cur):
        m = CC_RE.search(cur)
        if not m or m.group(2) != b"1":
            return cur  # 사람이 그 사이 바꿨다
        before = rec.get("cc_before")
        if before is None:
            end = cur.find(b"\n", m.end())
            end = len(cur) if end < 0 else end + 1
            return cur[:m.start()] + cur[end:]
        return cur[:m.start(2)] + before.encode("latin-1") + cur[m.end(2):]
    return fn


def remove_northstar(game: Path, rec: dict, log) -> bool:
    files = rec.get("files") or []
    key = next((f for f in files if f["path"].lower() == "r2northstar/northstar.dll"), None)
    if key is not None:
        p = game / key["path"]
        if p.is_file() and sha256_file(p) != key["sha256"]:
            log("Northstar 가 그 사이 다른 버전으로 바뀌어 있어서 그대로 뒀어요.")
            return False
    left = 0
    for f in reversed(files):
        p = game / f["path"]
        try:
            if p.is_file():
                if sha256_file(p) == f["sha256"]:
                    p.unlink()
                else:
                    left += 1
                    file_log("바뀐 파일이라 남김: %s" % f["path"])
        except OSError as e:
            left += 1
            file_log("못 지움 %s: %r" % (f["path"], e))
    for b in rec.get("backups") or []:  # 같은 자리 백업이 둘이면 먼저 것(처음 설치 전 파일)이 돌아간다
        src, dst = game / b["backup"], game / b["path"]
        try:
            if src.is_file() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dst)
            elif src.is_file():
                file_log("같은 자리에 이미 파일이 있어 백업은 그대로 둠: %s" % b["backup"])
        except OSError as e:
            file_log("원래 파일을 못 되돌림 %s: %r" % (b["path"], e))
    remove_dirs(game, rec.get("dirs_created") or [])
    log("설치 마법사가 넣은 Northstar 를 지웠어요." + (" (그 사이 바뀐 파일 %d개는 남겼어요)" % left if left else ""))
    return True


#: Northstar 가 게임을 돌리는 동안 R2Northstar 안에 스스로 만드는 것 — NorthstarLauncher 소스(mods/modmanager.cpp
#: LoadMods·ExportModsConfigurationToFile)와 2026-09-27~29 이 PC 실측(build/ingame/fresh-snapshot, 제거 뒤 남은 23개).
#:   logs/            nslog<시각>.txt · 튕겼을 때 nsdump<시각>.dmp — 이름이 이 꼴인 파일만 지운다
#:   runtime/         compiled/(모드 병합본 — Northstar 가 켤 때마다 지우고 다시 만든다) · remote/(서버에서 저절로 받는 모드 —
#:                    다시 받으면 된다)만 통째로 지운다. serialized_io/ 는 Northstar 에 딸린 플러그인이 **모드가 저장한 자료**
#:                    (BPSaveFile — R2Northstar/NorthstarPlugins serialized_io)를 두는 곳이라 빈 폴더만 치우고 파일이 있으면 남긴다
#:   packages/        Thunderstore 모드 자리. Northstar 가 빈 채로 만든다 — 안에 무엇이 있으면 사람이 넣은 것이라 남긴다
#:   enabledmods.json 모드 켜기·끄기. Northstar 가 켤 때마다 다시 쓴다(우리가 만든 것은 앞 단계에서 이미 지운다)
#: 링크·정션(사람이 mods/ 에 걸어 둔 개발 폴더 등)은 따라 들어가지도, 지우지도 않고 남긴 것으로 알린다.
#: NorthstarLauncher logging.cpp·crashhandler.cpp 가 짓는 이름 그대로("nslog%Y-%m-%d %H-%M-%S.txt" · "nsdump….dmp")만 — 비슷한 이름의 사람 파일은 남긴다
NS_LOG_RE = re.compile(r"^(nslog\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}\.txt|nsdump\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}\.dmp)$", re.I)
NS_RUNTIME_DIR = "runtime"
NS_RUNTIME_CACHE = ("compiled", "remote")
#: 남긴 것을 알릴 때 한 단계 더 들어가서 이름을 대는 폴더(mods/Some.Mod · runtime/serialized_io 처럼)
NS_GROUP_DIRS = ("mods", "packages", "plugins", "logs", "runtime")


def created_r2northstar(ns_rec) -> bool:
    """R2Northstar 폴더를 우리가(Northstar 를 풀면서) 만들었나. 설치 전부터 있던 폴더면 그 안을 치우지 않는다."""
    return any(str(d).replace("\\", "/").strip("/").lower() == NS_DIR.lower() for d in (ns_rec or {}).get("dirs_created") or [])


def sweep_northstar_leftovers(game: Path) -> dict:
    """우리가 깐 Northstar 를 지운 뒤 R2Northstar 에 남은 것 중 **Northstar 가 게임을 돌리며 스스로 만든 것만** 지운다.
    그 밖의 것(사람이 넣은 모드·플러그인·저장 자료·알 수 없는 파일)은 그대로 두고 무엇을 남겼는지 돌려준다.
    다 치워지면 R2Northstar 폴더도 없어진다(빈 폴더만 지운다).

    → {"deleted": 지운 파일 수, "kept": [R2Northstar 안 상대 경로(mods/Some.Mod · save_data …)], "gone": 폴더가 없어졌나}"""
    root = Path(game) / NS_DIR
    out = {"deleted": 0, "kept": [], "gone": not root.exists() and not is_link(root)}
    if not root.is_dir() or is_link(root):
        return out
    rt = root / NS_RUNTIME_DIR
    if rt.is_dir() and not is_link(rt):
        for name in NS_RUNTIME_CACHE:
            c = rt / name
            if not c.is_dir() or is_link(c):
                continue
            n = len(walk_nolink(c)[1])
            try:
                rmtree_retry(c)
                out["deleted"] += n
            except OSError as e:
                file_log("Northstar 작업 폴더(runtime/%s)를 못 지움: %r" % (name, e))
    logs = root / "logs"
    if logs.is_dir() and not is_link(logs):
        for f in sorted(logs.iterdir()):
            if NS_LOG_RE.match(f.name) and f.is_file() and not is_link(f):
                try:
                    f.unlink()
                    out["deleted"] += 1
                except OSError as e:
                    file_log("Northstar 기록을 못 지움 %s: %r" % (f.name, e))
    en = root / "enabledmods.json"
    if en.is_file() and not is_link(en):
        try:
            en.unlink()
            out["deleted"] += 1
        except OSError as e:
            file_log("enabledmods.json 을 못 지움: %r" % e)
    prune_empty(root)  # 빈 packages/·logs/·mods/·plugins/·runtime/serialized_io 와, 다 비었으면 R2Northstar 자신
    kept = set()
    if root.exists():
        for p in walk_nolink(root)[1]:
            parts = p.relative_to(root).parts
            kept.add("/".join(parts[:2]) if len(parts) > 1 and parts[0].lower() in NS_GROUP_DIRS else parts[0])
    out["kept"] = sorted(kept, key=str.lower)
    out["gone"] = not root.exists()
    file_log("R2Northstar 치우기: %s" % json.dumps(out, ensure_ascii=False))
    return out


def kept_text(kept, limit=3) -> str:
    """남긴 것 이름 — 많으면 앞 몇 개만."""
    kept = list(kept or [])
    return ", ".join(kept[:limit]) + (" 외 %d개" % (len(kept) - limit) if len(kept) > limit else "")


def plan_uninstall(game) -> dict:
    game = Path(game)
    st = load_state(game) or {}
    ns = st.get("northstar") or {}
    return {"game": str(game), "state": bool(st), "mod_dir": (game / MODS_REL / MOD_NAME).is_dir(),
            "northstar_ours": bool(ns.get("installed_by_us")),
            # 우리가 깐 Northstar 를 지우면 R2Northstar 안의 Northstar 실행 흔적(로그·병합본)도 치운다 — 폴더를 우리가 만들었을 때만
            "sweep_r2northstar": bool(ns.get("installed_by_us")) and created_r2northstar(ns),
            "records": [k for k in ("enabledmods", "run_northstar", "startup_args", "subtitles", "profile_acl") if k in st],
            "running": running_game()}


def uninstall(game, log=print) -> dict:
    """제거. 도중에 멈춰도 다시 돌리면 이어서 지운다(기록 파일은 맨 끝에 지운다)."""
    game = Path(game)
    if running_game():
        raise UserError(RUNNING_MSG)
    if not can_write(game):
        raise UserError(NEED_ADMIN_UNINSTALL_MSG, kind="admin")
    file_log("=== 제거 시작 game=%s" % game)
    st = load_state(game)
    out = {"ok": True, "game": str(game)}
    moddir = game / MODS_REL / MOD_NAME
    if moddir.exists():
        rmtree_retry(moddir)
        log("한글패치를 지웠어요.")
        out["mod"] = "removed"
    if st is None:
        if "mod" not in out:
            log("지울 한글패치가 없었어요.")
        cleanup_staging(game)
        return out
    ns = st.get("northstar") or {}
    ns_removed = False
    if ns.get("installed_by_us"):
        ns_removed = remove_northstar(game, ns, log)
        out["northstar"] = "removed" if ns_removed else "kept"
    else:
        out["northstar"] = "untouched"
    # Northstar 를 통째로 지웠으면, 우리가 새로 만든 Northstar 설정 파일은 그 사이 게임이 고쳐 썼더라도 지운다
    # (Northstar 가 없으면 읽을 곳이 없는 파일이다). 원래 있던 파일은 값만 되돌린다.
    for key, rel, sem in (("enabledmods", ENABLED_REL, _semantic_enabledmods),
                          ("startup_args", ARGS_FILE, _semantic_args),
                          ("run_northstar", RUN_FILE, lambda r: (lambda cur: cur))):
        rec = st.get(key)
        if not rec:
            continue
        p = game / rel
        if ns_removed and not rec.get("existed"):
            if p.exists():
                p.unlink()
            out[key] = "removed"
        else:
            out[key] = _undo_file(p, rec, sem(rec))
    if st.get("enabledmods"):
        log("모드 켜기·끄기를 설치 전으로 돌렸어요.")
    if st.get("run_northstar") or st.get("startup_args"):
        log("(시험용으로 썼던 run_northstar.txt·ns_startup_args.txt 도 설치 전으로 돌렸어요.)")
    # 옛 설치 기록만: 2026-09-29 이전 시험판은 문서 폴더의 profile.cfg 를 직접 고쳤다. 지금 설치기는 이 기록을 만들지
    # 않는다(모드가 첫 실행 때 켠다). 기록이 있을 때만 그 파일을 예전처럼 되돌린다(막혀도 제거는 끝까지 한다).
    rec = st.get("subtitles")
    if rec:
        try:
            out["subtitles"] = _undo_file(Path(rec["path"]), rec, _semantic_subtitles(rec))
            if out["subtitles"] in ("restored", "reverted", "removed"):
                log("자막 설정을 설치 전으로 돌렸어요.")
        except OSError as e:
            out["subtitles"] = "failed"
            file_log("자막 설정을 못 되돌림: %r" % e)
    remove_dirs(game, (ns.get("dirs_created") or [] if ns_removed else []) + (st.get("dirs_created") or []))
    # 우리가 깐 Northstar 를 지웠고 R2Northstar 도 우리가 만든 폴더면, Northstar 가 게임을 돌리며 만든 것(로그·병합본·빈 폴더)도
    # 치운다 — 그래야 폴더가 남지 않는다. 사람이 넣은 모드·파일은 남기고 알린다. 원래 있던 Northstar 는 여기 오지 않는다.
    if ns_removed and created_r2northstar(ns):
        lo = sweep_northstar_leftovers(game)
        out["leftovers"] = lo
        if lo["kept"]:
            log("R2Northstar 폴더에 따로 넣으신 것(%s)이 있어서 그 폴더는 남겨 뒀어요." % kept_text(lo["kept"]))
        elif lo["deleted"]:
            log("게임을 켤 때 Northstar 가 만든 파일(기록 등)도 지웠어요.")
    # R2Northstar 에 준 쓰기 권한 — 폴더가 남아 있으면(원래 있던 Northstar · 따로 넣은 것) 설치 전 권한 표로 되돌린다.
    acl = st.get("profile_acl")
    if acl:
        d = game / (acl.get("dir") or NS_DIR)
        if d.is_dir():
            try:
                acl_restore(d, acl.get("saved_sddl") or "")
                out["profile_acl"] = "restored"
                log("R2Northstar 폴더 권한도 설치 전으로 돌렸어요.")
            except OSError as e:
                out["profile_acl"] = "failed"
                file_log("R2Northstar 권한을 못 되돌림: %r" % e)
        else:
            out["profile_acl"] = "gone"
    prune_empty(game / BACKUP_DIR)
    cleanup_staging(game)
    (game / STATE_FILE).unlink()
    file_log("=== 제거 끝 %s" % json.dumps(out, ensure_ascii=False))
    return out


def is_installed(game) -> bool:
    """이 게임 폴더에 한글패치(설치 기록이나 모드 폴더)가 있나."""
    if not game:
        return False
    try:
        return load_state(Path(game)) is not None or (Path(game) / MODS_REL / MOD_NAME).is_dir()
    except OSError:
        return False


def status() -> dict:
    games = []
    for g in find_games():
        p = Path(g["path"])
        st = load_state(p) or {}
        games.append({**g, "northstar": northstar_info(p), "installed": (p / MODS_REL / MOD_NAME).is_dir(),
                      "subtitles": caption_state(p / MODS_REL / MOD_NAME),
                      "state_version": st.get("version"), "northstar_ours": bool((st.get("northstar") or {}).get("installed_by_us")),
                      "run_northstar": (read_or_none(p / RUN_FILE) or b"").decode("latin-1") if (p / RUN_FILE).is_file() else None,
                      "startup_args": (read_or_none(p / ARGS_FILE) or b"").decode("latin-1") if (p / ARGS_FILE).is_file() else None})
    man = load_manifest()
    return {"games": games, "running": running_game(), "manifest": man,
            "payload": str(payload_path()), "payload_exists": payload_path().is_file(),
            "local_northstar_zip": (local_northstar_zip() or Path("")).name or None, "log": str(log_path()),
            "launch_line": LAUNCH_LINE}


def set_clipboard(text) -> bool:
    """윈도우 클립보드에 글자를 올린다. 성공하면 True.

    tkinter 의 clipboard_append 는 지연 렌더링이라 창을 닫으면 복사한 내용도 사라진다(bpo-40452).
    스튜디오 마법사(hangulpatchstudio/build/wizard.py _set_clipboard)와 같은 Win32 호출을 쓴다."""
    try:
        from ctypes import wintypes
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except (OSError, AttributeError, ImportError):
        return False
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.restype = ctypes.c_void_p
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    buf = ctypes.create_unicode_buffer(text)
    size = ctypes.sizeof(buf)
    try:
        handle = k32.GlobalAlloc(0x0002, size)  # GMEM_MOVEABLE
        if not handle:
            return False
        ptr = k32.GlobalLock(handle)
        if not ptr:
            k32.GlobalFree(handle)
            return False
        ctypes.memmove(ptr, buf, size)
        k32.GlobalUnlock(handle)
        if not u32.OpenClipboard(None):
            k32.GlobalFree(handle)
            return False
        try:
            u32.EmptyClipboard()
            if not u32.SetClipboardData(13, handle):  # CF_UNICODETEXT
                k32.GlobalFree(handle)
                return False
        finally:
            u32.CloseClipboard()
    except OSError:
        return False
    return True


# ================================================================ 화면

import tkinter as tk  # noqa: E402  (위 함수들은 화면 없이도 시험할 수 있게 먼저 둔다)
from tkinter import filedialog, messagebox, ttk  # noqa: E402

WIN_W = 660
WIN_H = 650
C_BG = "#f7f6f3"
C_PANEL = "#ffffff"
C_TEXT = "#23262b"
C_MUTED = "#6b6f76"
C_ACCENT = "#b8461e"
C_ACCENT_DARK = "#973816"
C_LINE = "#dedbd3"
C_WARN = "#b3261e"
C_OK = "#2f7d3a"


def relaunch_admin(game) -> bool:
    """관리자 권한으로 다시 연다. 고른 게임 폴더만 넘긴다(설치기는 문서 폴더를 쓰지 않으므로 계정이 바뀌어도 상관없다)."""
    params = [] if FROZEN else [str(Path(__file__).resolve())]
    if game:
        params += ["--game", str(game)]
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, subprocess.list2cmdline(params), str(HERE), 1)
        return r > 32
    except Exception:
        return False


class Wizard:
    def __init__(self, root, preset_game=None):
        self.root = root
        self.man = load_manifest()
        self.events = queue.Queue()
        self.busy = False
        self.screen = ""
        self.last_plan = None
        self.subtitles = tk.BooleanVar(value=True)
        self.steps = ["intro", "game", "ready", "done"]
        self.games = find_games()
        self.choice = tk.StringVar(value="")
        g = normalize_game_dir(preset_game) if preset_game else None
        if g is not None and os.path.normcase(str(g)) not in [os.path.normcase(x["path"]) for x in self.games]:
            self.games.insert(0, {"path": str(g), "source": "직접 고른 폴더"})
        if g is not None:
            self.choice.set(str(g))
        elif self.games:
            # 한글패치가 들어 있는 게임을 먼저 고른다 — 두 번째 설치본에 깔았어도 [한글패치 지우기]가 보이게.
            have = [x for x in self.games if is_installed(x["path"])]
            self.choice.set((have or self.games)[0]["path"])
        self.choice.trace_add("write", lambda *a: self._on_choice())
        root.title(APP_TITLE)
        root.configure(bg=C_BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        try:
            root.iconbitmap(default=str(BUNDLE / "icon.ico"))
        except Exception:
            pass

        import tkinter.font as tkfont
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=max(10, base.cget("size")))
        self.f_body = base.copy()
        self.f_title = base.copy(); self.f_title.configure(size=base.cget("size") + 5, weight="bold")
        self.f_small = base.copy(); self.f_small.configure(size=max(9, base.cget("size") - 1))
        self.f_bold = base.copy(); self.f_bold.configure(weight="bold")
        self.f_mono = tkfont.Font(root=root, family="Consolas", size=base.cget("size") + 1)

        st = ttk.Style(root)
        st.theme_use("clam")
        st.configure(".", background=C_BG, foreground=C_TEXT, font=self.f_body)
        st.configure("TFrame", background=C_BG)
        st.configure("TLabel", background=C_BG, foreground=C_TEXT)
        st.configure("TCheckbutton", background=C_BG, foreground=C_TEXT)
        st.map("TCheckbutton", background=[("active", C_BG)], indicatorcolor=[("selected", C_ACCENT), ("!selected", C_PANEL)])
        st.configure("TRadiobutton", background=C_BG, foreground=C_TEXT)
        st.map("TRadiobutton", background=[("active", C_BG)], indicatorcolor=[("selected", C_ACCENT), ("!selected", C_PANEL)])
        st.configure("TSeparator", background=C_LINE)
        st.configure("TButton", padding=(10, 5))
        st.configure("Accent.TButton", background=C_ACCENT, foreground="#ffffff", bordercolor=C_ACCENT_DARK)
        st.map("Accent.TButton", background=[("disabled", "#d9b8aa"), ("active", C_ACCENT_DARK)],
               foreground=[("disabled", "#f6ece8")])
        st.configure("Horizontal.TProgressbar", background=C_ACCENT, troughcolor=C_LINE, bordercolor=C_LINE)

        # 창이 낮으면(화면 배율이 크거나 작은 화면 — 작업 규칙 15) 배너(660×201)를 절반으로, 더 낮으면 빼서
        # 본문을 살린다. 단추 줄은 아래에서 먼저 자리를 잡으므로 어떤 높이에서도 보인다.
        self.banner_img = None
        fit_h = getattr(root, "_hps_fit_h", WIN_H)
        try:
            if fit_h >= 600:
                self.banner_img = tk.PhotoImage(master=root, file=str(BUNDLE / "banner.png"))
            elif fit_h >= 470:
                self.banner_img = tk.PhotoImage(master=root, file=str(BUNDLE / "banner.png")).subsample(2)
            if self.banner_img is not None:
                tk.Label(root, image=self.banner_img, bd=0, bg=C_BG).pack(fill="x")
        except Exception:
            pass
        # 배너를 뺄 만큼 낮은 창이면 줄 사이 간격도 줄인다(촘촘 모드) — 853×448(720p 150%)에서도 본문이 안 잘리게.
        self.compact = fit_h < 470
        c = self.compact
        outer = ttk.Frame(root, padding=(20, 8 if c else 14, 20, 8 if c else 12))
        outer.pack(fill="both", expand=True)
        self.head = ttk.Frame(outer); self.head.pack(fill="x"); self.head.columnconfigure(0, weight=1)
        ttk.Separator(outer).pack(fill="x", pady=(8 if c else 12, 0))
        # 아래 단추 줄을 본문보다 먼저 자리 잡게 한다 — 본문이 길어도 단추가 창 밖으로 밀려나지 않게.
        self.foot = ttk.Frame(outer, padding=(0, 8 if c else 10, 0, 0)); self.foot.pack(side="bottom", fill="x")
        ttk.Separator(outer).pack(side="bottom", fill="x")
        self.body = ttk.Frame(outer, padding=(0, 8 if c else 14, 0, 4 if c else 8)); self.body.pack(fill="both", expand=True)
        self.show_intro()
        root.after(80, self.poll)

    # ---------------------------------------------------------------- 부품
    def game(self):
        return Path(self.choice.get()) if self.choice.get() else None

    def game_source(self):
        cur = os.path.normcase(self.choice.get() or "")
        for x in self.games:
            if os.path.normcase(x["path"]) == cur:
                return x["source"]
        return ""

    def clear(self, w):
        for c in w.winfo_children():
            c.destroy()

    def header(self, key, title, sub=""):
        self.screen = key
        self.clear(self.head)
        ttk.Label(self.head, text=title, font=self.f_title).grid(row=0, column=0, sticky="w")
        if key in self.steps:
            ttk.Label(self.head, text="%d / %d 단계" % (self.steps.index(key) + 1, len(self.steps)),
                      font=self.f_small, foreground=C_MUTED).grid(row=0, column=1, sticky="e")
        if sub:
            ttk.Label(self.head, text=sub, font=self.f_small, foreground=C_MUTED, wraplength=WIN_W - 60,
                      justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(5, 0))

    def buttons(self, specs, left=None):
        self.clear(self.foot)
        made = []
        if left:
            b = ttk.Button(self.foot, text=left[0], command=left[1]); b.pack(side="left"); made.append(b)
        self.root.unbind("<Return>")
        for text, cmd, primary in reversed(specs):
            b = ttk.Button(self.foot, text=text, command=cmd, width=12, style="Accent.TButton" if primary else "TButton")
            b.pack(side="right", padx=(8, 0))
            if cmd is None:
                b.state(["disabled"])
            elif primary:
                b.focus_set()
                self.root.bind("<Return>", lambda e, c=cmd: c())
            made.append(b)
        return made

    def gap(self, pady):
        """촘촘 모드면 줄 사이 간격을 반으로."""
        if not getattr(self, "compact", False):
            return pady
        if isinstance(pady, tuple):
            return tuple(v // 2 for v in pady)
        return pady // 2

    def label(self, parent, text, pady=0, **kw):
        pady = self.gap(pady)
        kw.setdefault("wraplength", WIN_W - 60)
        kw.setdefault("justify", "left")
        kw = {k: v for k, v in kw.items() if v is not None}
        lab = ttk.Label(parent, text=text, **kw)
        lab.pack(anchor="w", pady=pady)
        return lab

    def copy_row(self, parent, text, button="복사", pady=(8, 0)):
        """읽기 전용 칸 + [복사]. 칸의 글자는 긁어서 복사할 수도 있다."""
        row = ttk.Frame(parent); row.pack(fill="x", pady=self.gap(pady))
        var = tk.StringVar(value=text)
        ent = tk.Entry(row, textvariable=var, font=self.f_mono, relief="flat", bd=0, readonlybackground=C_PANEL,
                       fg=C_TEXT, highlightthickness=1, highlightbackground=C_LINE, state="readonly")
        ent.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        note = ttk.Label(parent, text="", font=self.f_small)

        def do_copy():
            if set_clipboard(text):
                note.configure(text="복사했어요. 붙여 넣을 칸에서 Ctrl+V 를 누르면 돼요.", foreground=C_OK)
            else:
                note.configure(text="복사하지 못했어요. 위 칸의 글자를 마우스로 긁어 복사해 주세요.", foreground=C_WARN)
            note.pack(anchor="w", pady=(4, 0), after=row)
        ttk.Button(row, text=button, command=do_copy).pack(side="right")
        return row

    def _on_choice(self):
        if self.screen == "game":
            self._game_buttons()

    # ---------------------------------------------------------------- 1단계
    def show_intro(self):
        m = self.man
        self.header("intro", APP_TITLE, "아래 내용을 보고 [다음]을 눌러 주세요.")
        self.clear(self.body)
        grid = ttk.Frame(self.body); grid.pack(fill="x"); grid.columnconfigure(1, weight=1)
        rnd = m.get("tr_round") or 0
        rows = [("게임", GAME),
                ("번역 상태", "%d차 검수" % rnd if rnd else "초벌 번역"),
                ("배포 번호", m.get("version") or "기록 없음"),
                ("만든 곳", "한글패치 스튜디오 (hangulpatchstudio.com)")]
        for i, (k, v) in enumerate(rows):
            ttk.Label(grid, text=k, foreground=C_MUTED, font=self.f_small).grid(row=i, column=0, sticky="w", pady=self.gap(3), padx=(0, 16))
            ttk.Label(grid, text=v, font=self.f_bold if i == 0 else self.f_body).grid(row=i, column=1, sticky="w", pady=self.gap(3))
        ttk.Separator(self.body).pack(fill="x", pady=self.gap(14))
        self.label(self.body, "게임 속 글자와 대사 자막을 한글로 바꿔요.\n"
                              "한글은 Northstar 로 입혀요. Northstar 는 타이탄폴 2 에\n"
                              "모드를 넣을 수 있게 해 주는 무료 공개 프로그램이에요.")
        left = None
        g = self.game()
        if is_installed(g):
            st = load_state(g) or {}
            now_ver = st.get("version") or ""
            new_ver = m.get("version") or ""
            if now_ver:
                txt = "지금 들어 있는 한글패치: %s\n[다음]을 누르면 위 배포 번호(%s)로 바꿔 넣어요." % (now_ver, new_ver)
            else:
                txt = "이 게임에는 한글패치가 이미 들어 있어요.\n[다음]을 누르면 위 배포 번호(%s)로 바꿔 넣어요." % new_ver
            self.label(self.body, txt, foreground=C_ACCENT_DARK, pady=(10, 0))
            left = ("한글패치 지우기", self.ask_uninstall)
        payload_ok = payload_path().is_file()
        if not payload_ok:
            self.label(self.body, NO_PAYLOAD_MSG, foreground=C_WARN, font=self.f_bold, pady=(10, 0))
        else:
            self.label(self.body, "게임이 켜져 있다면 먼저 꺼 주세요.", foreground=C_MUTED, font=self.f_small, pady=(10, 0))
        self.buttons([("취소", self.close, False), ("다음 >", self.show_game if payload_ok else None, True)], left=left)

    # ---------------------------------------------------------------- 2단계
    def show_game(self):
        self.header("game", "게임 폴더", "한글패치를 넣을 게임을 확인해 주세요.")
        self.clear(self.body)
        if not self.games:
            self.label(self.body, "게임 폴더를 찾지 못했어요.", font=self.f_bold, foreground=C_WARN)
            self.label(self.body, "[폴더 고르기]를 눌러 Titanfall2.exe 가 들어 있는 폴더를 골라 주세요.",
                       foreground=C_MUTED, font=self.f_small, pady=(4, 0))
        elif len(self.games) == 1:
            g = self.games[0]
            self.choice.set(g["path"])
            self.label(self.body, "게임을 찾았어요. (%s)" % g["source"], font=self.f_bold)
            self.label(self.body, g["path"], foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        else:
            self.label(self.body, "게임이 여러 곳에 있어요. 한글패치를 넣을 게임을 골라 주세요.", font=self.f_bold)
            for g in self.games:
                ttk.Radiobutton(self.body, text=g["source"], value=g["path"], variable=self.choice).pack(anchor="w", pady=(8, 0))
                self.label(self.body, g["path"], foreground=C_MUTED, font=self.f_small, padding=(22, 0, 0, 0),
                           wraplength=WIN_W - 90)
        row = ttk.Frame(self.body); row.pack(fill="x", pady=self.gap((14, 0)))
        ttk.Button(row, text="폴더 고르기" if not self.games else "다른 폴더 고르기", command=self.pick_folder).pack(side="left")
        self._game_buttons()

    def _game_buttons(self):
        g = self.game()
        left = ("한글패치 지우기", self.ask_uninstall) if is_installed(g) else None
        self.buttons([("< 이전", self.show_intro, False), ("다음 >", self.show_ready if g else None, True)], left=left)

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root, title="Titanfall2.exe 가 있는 폴더를 골라 주세요", mustexist=True)
        if not d:
            return
        g = normalize_game_dir(d)
        if g is None:
            messagebox.showwarning(APP_TITLE, "그 폴더에는 Titanfall2.exe 가 없어요.\n게임이 설치된 폴더를 골라 주세요.")
            return
        if os.path.normcase(str(g)) not in [os.path.normcase(x["path"]) for x in self.games]:
            self.games.append({"path": str(g), "source": "직접 고른 폴더"})
        self.choice.set(str(g))
        self.show_game()

    # ---------------------------------------------------------------- 3단계
    def show_ready(self):
        g = self.game()
        try:
            p = plan(g, {"subtitles": True})
        except Exception as e:
            file_log("준비 화면 실패: %s" % traceback.format_exc())
            messagebox.showerror(APP_TITLE, "게임 폴더를 살펴보다 문제가 생겼어요.\n%s" % e)
            return
        self.last_plan = p
        self.header("ready", "설치 준비가 됐어요", "[설치]를 누르면 아래 일을 해요.")
        self.clear(self.body)
        # 권한이 없으면 맨 위에 알리고, 다시 여는 단추는 아래 단추 줄에 둔다 — 창이 낮아(작업 규칙 15) 본문 끝이 잘려도 보이게.
        ok = bool(p["writable"])
        if not ok:
            self.label(self.body, "이 폴더에 파일을 넣으려면 관리자 권한이 필요해요. 아래 [관리자로 열기]를 눌러 주세요.",
                       foreground=C_WARN, font=self.f_bold, pady=(0, 8))
        ns = p["northstar"]
        if ns["present"]:
            self.label(self.body, "· Northstar 는 이미 있어요%s. 그대로 써요." % (" (%s)" % ns["version"] if ns["version"] else ""))
            if p["custom_mod"]:
                self.label(self.body, "  공식 멀티를 막는 Northstar.Custom 모드만 꺼 둬요. (한글패치를 지우면 다시 켜져요)",
                           foreground=C_MUTED, font=self.f_small, pady=(2, 0))
            if not ns["proxy"]:
                self.label(self.body, "  오래된 Northstar 라서 스팀으로 켜면 한글패치가 안 켜질 수 있어요.\n"
                                      "  Northstar 를 새 버전으로 바꾼 뒤 설치해 주세요.",
                           foreground=C_WARN, font=self.f_small, pady=(2, 0))
        else:
            self.label(self.body, "· Northstar 최신 버전을 공식 배포처(GitHub)에서 받아 넣어요. (약 110MB)")
            if ns["local_zip"]:
                self.label(self.body, "  인터넷이 안 되면 옆에 둔 Northstar 압축 파일을 써요.",
                           foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        self.label(self.body, "· 한글패치를 넣어요.", pady=(6, 0))
        if p.get("profile_writable") is False:
            self.label(self.body, "· 이 게임 폴더는 일반 사용자가 쓸 수 없는 곳이라, Northstar 가 기록을 쓰는\n"
                                  "  R2Northstar 폴더에만 쓰기 권한을 줘요. (한글패치를 지우면 원래대로 돌려요)", pady=(6, 0))
        where = "EA 앱 고급 실행 옵션" if self.game_source() == "EA 앱" else "스팀 실행 옵션"
        self.label(self.body, "· 설치가 끝나면 %s에 붙여 넣을 한 줄을 알려 드려요." % where, pady=(6, 0))
        # 자막은 모드가 게임을 처음 켤 때 켠다 — 설치기는 게임 설정 파일(문서 폴더)을 보지 않으므로 늘 같은 선택지다.
        ttk.Checkbutton(self.body, variable=self.subtitles, text="자막 켜기 (권장)").pack(anchor="w", pady=self.gap((10, 0)))
        self.label(self.body, "게임을 처음 켤 때 자막을 켜 둬요. 나중에 게임 설정에서 끌 수 있어요.",
                   foreground=C_MUTED, font=self.f_small, padding=(22, 0, 0, 0))
        self.label(self.body, "%s 켜 둔 채로 설치해도 돼요." % ("EA 앱은" if self.game_source() == "EA 앱" else "스팀은"),
                   foreground=C_MUTED, font=self.f_small, pady=(14, 0))
        if ok:
            self.buttons([("< 이전", self.show_game, False), ("설치", self.start_install, True)])
        else:
            self.buttons([("< 이전", self.show_game, False), ("관리자로 열기", self.elevate, True)])

    def elevate(self):
        if relaunch_admin(self.game()):
            self.root.destroy()
        else:
            messagebox.showwarning(APP_TITLE, "관리자 권한으로 열지 못했어요.\n설치 마법사를 마우스 오른쪽 버튼으로 눌러\n'관리자 권한으로 실행'을 골라 주세요.")

    # ---------------------------------------------------------------- 진행 (단계로 세지 않는다)
    def show_progress(self, title, sub="잠깐이면 끝나요. 창을 닫지 말아 주세요."):
        self.header("progress", title, sub)
        self.clear(self.body)
        self.pb = ttk.Progressbar(self.body, mode="indeterminate", length=WIN_W - 60, maximum=1000)
        self.pb.pack(fill="x"); self.pb.start(12)
        self.pb_mode = "indeterminate"
        wrap = ttk.Frame(self.body); wrap.pack(fill="both", expand=True, pady=(12, 0))
        self.logbox = tk.Text(wrap, height=8, wrap="word", font=self.f_small, relief="flat", bd=0,
                              bg=C_PANEL, fg=C_TEXT, highlightthickness=1, highlightbackground=C_LINE,
                              padx=8, pady=6, state="disabled")
        self.logbox.pack(fill="both", expand=True)
        self.buttons([("닫기", None, False)])

    def set_progress(self, frac):
        pb = getattr(self, "pb", None)
        if pb is None or not pb.winfo_exists():
            return
        if frac is None:
            if self.pb_mode != "indeterminate":
                pb.configure(mode="indeterminate"); pb.start(12); self.pb_mode = "indeterminate"
            return
        if self.pb_mode != "determinate":
            pb.stop(); pb.configure(mode="determinate"); self.pb_mode = "determinate"
        pb["value"] = int(frac * 1000)

    def start_install(self):
        if self.busy:
            return
        if running_game():
            messagebox.showwarning(APP_TITLE, RUNNING_MSG)
            return
        self.busy = True
        game = self.game()
        opts = {"subtitles": bool(self.subtitles.get())}
        downloading = ((self.last_plan or {}).get("northstar") or {}).get("action") == "download"
        self.show_progress("설치하는 중이에요",
                           "인터넷에서 Northstar 를 받느라 몇 분 걸릴 수 있어요. 창을 닫지 말아 주세요." if downloading
                           else "잠깐이면 끝나요. 창을 닫지 말아 주세요.")
        log = make_log(lambda s: self.events.put(("log", s)))

        def work():
            try:
                res = install(game, opts, log=log, progress=lambda f: self.events.put(("progress", f)))
                self.events.put(("done", True, "", res))
            except UserError as e:
                self.events.put(("done", False, str(e), {"kind": e.kind, "rolled_back": getattr(e, "hps_rolled_back", 0)}))
            except Exception as e:
                file_log(traceback.format_exc())
                self.events.put(("done", False, "생각지 못한 문제가 생겼어요.\n%s" % e,
                                 {"kind": "", "rolled_back": getattr(e, "hps_rolled_back", 0)}))
        threading.Thread(target=work, daemon=True).start()

    def ask_uninstall(self):
        g = self.game()
        if not messagebox.askyesno(APP_TITLE, "한글패치를 지우고 설치 전처럼 되돌릴까요?\n(설치 마법사가 넣은 Northstar 와 바꾼 설정도 되돌려요)"):
            return
        if running_game():
            messagebox.showwarning(APP_TITLE, RUNNING_MSG)
            return
        if not can_write(g):
            if messagebox.askyesno(APP_TITLE, "게임 폴더의 파일을 지우려면 관리자 권한이 필요해요.\n"
                                              "관리자 권한으로 다시 열까요?\n"
                                              "(다시 열리면 [한글패치 지우기]를 한 번 더 눌러 주세요)"):
                self.elevate()
            return
        self.busy = True
        self.show_progress("한글패치를 지우는 중이에요")
        log = make_log(lambda s: self.events.put(("log", s)))

        def work():
            try:
                res = uninstall(g, log=log)
                self.events.put(("removed", True, "", res))
            except UserError as e:
                self.events.put(("removed", False, str(e), {"kind": e.kind}))
            except Exception as e:
                file_log(traceback.format_exc())
                self.events.put(("removed", False, "생각지 못한 문제가 생겼어요.\n%s" % e, {"kind": ""}))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "log":
                    box = getattr(self, "logbox", None)
                    if box is not None and box.winfo_exists():
                        box.configure(state="normal"); box.insert("end", ev[1] + "\n"); box.see("end"); box.configure(state="disabled")
                elif ev[0] == "progress":
                    self.set_progress(ev[1])
                elif ev[0] in ("done", "removed"):
                    self.busy = False
                    self.show_done(ev[0], ev[1], ev[2], ev[3])
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def open_log(self):
        try:
            os.startfile(str(log_path()))  # noqa: S606
        except Exception:
            messagebox.showinfo(APP_TITLE, str(log_path()))

    def open_ns_page(self):
        try:
            import webbrowser
            webbrowser.open(NS_PAGE)
        except Exception:
            messagebox.showinfo(APP_TITLE, NS_PAGE)

    # ---------------------------------------------------------------- 4단계
    def show_done(self, kind, ok, msg, res):
        res = res or {}
        if kind == "removed":
            self.show_removed(ok, msg, res)
            return
        if not ok:
            self.header("done", "설치하지 못했어요")
            self.clear(self.body)
            self.label(self.body, msg, foreground=C_WARN)
            if res.get("kind") == "northstar":
                self.copy_row(self.body, NS_PAGE, button="주소 복사", pady=(10, 0))
                ttk.Button(self.body, text="받는 곳 열기", command=self.open_ns_page).pack(anchor="w", pady=(8, 0))
            elif res.get("kind") == "admin":
                ttk.Button(self.body, text="관리자 권한으로 다시 열기", command=self.elevate).pack(anchor="w", pady=(10, 0))
            tail = "문제가 계속되면 사이트의 버그 제보에 이 화면을 올려 주세요."
            if res.get("rolled_back"):
                tail = "이번에 바꾼 것은 모두 되돌려 뒀어요.\n" + tail
            self.label(self.body, tail, foreground=C_MUTED, font=self.f_small, pady=(12, 0))
            self.buttons([("< 처음으로", self.show_intro, False), ("닫기", self.root.destroy, True)], left=("기록 보기", self.open_log))
            return
        self.header("done", "마지막으로 한 가지만 해 주세요")
        self.clear(self.body)
        ea = self.game_source() == "EA 앱"
        if ea:
            self.label(self.body, "EA 앱 실행 옵션에 아래 한 줄을 붙여 넣으면 끝이에요.", font=self.f_bold)
            self.label(self.body, "1. EA 앱에서 타이탄폴 2 를 열고 [관리] → [속성 보기]를 눌러요.\n"
                                  "2. [고급 실행 옵션] 칸에 붙여 넣고 [저장]을 눌러요.\n"
                                  "(PC 게임패스로 받은 타이탄폴 2 도 EA 앱으로 켜지니 똑같이 하면 돼요)", pady=(6, 0))
        else:
            self.label(self.body, "스팀 실행 옵션에 아래 한 줄을 붙여 넣으면 끝이에요.", font=self.f_bold)
            self.label(self.body, "1. 스팀 라이브러리에서 타이탄폴 2 를 마우스 오른쪽 버튼으로 눌러 [속성]을 열어요.\n"
                                  "2. [일반]의 [실행 옵션] 칸에 붙여 넣어요. 스팀을 다시 켤 필요는 없어요.", pady=(6, 0))
        self.copy_row(self.body, LAUNCH_LINE)
        self.label(self.body, "칸에 이미 적힌 글이 있으면 지우지 말고, 한 칸 띄운 뒤 뒤에 붙여 넣어 주세요.",
                   foreground=C_MUTED, font=self.f_small, pady=(4, 0))
        self.label(self.body, "그다음 [플레이]를 누르면 한글로 나와요.", font=self.f_bold, pady=(10, 0))
        for w in res.get("warnings") or []:
            self.label(self.body, w, foreground=C_WARN, font=self.f_small, pady=(6, 0))
        self.label(self.body, "처음 켜면 Northstar 가 자기 서버에 로그인할지 물어봐요.\n"
                              "캠페인과 공식 멀티만 하실 거면 어느 쪽을 골라도 괜찮아요.",
                   font=self.f_small, pady=(8, 0))
        self.label(self.body, "지우고 싶을 때는 이 마법사를 다시 열어 [한글패치 지우기]를 누르면 돼요.",
                   foreground=C_MUTED, font=self.f_small, pady=(8, 0))
        self.buttons([("닫기", self.root.destroy, True)])

    def show_removed(self, ok, msg, res):
        if ok:
            self.header("done", "한글패치를 지웠어요")
            self.clear(self.body)
            where = "EA 앱 고급 실행 옵션" if self.game_source() == "EA 앱" else "스팀 실행 옵션"
            self.label(self.body, "%s 칸에 넣었던 아래 글도 지워 주세요." % where, font=self.f_bold)
            self.label(self.body, LAUNCH_LINE, font=self.f_mono, pady=(8, 0))
            self.label(self.body, "설치 전부터 칸에 적혀 있던 글은 그대로 두세요. 그러면 게임이 원래대로 켜져요.",
                       foreground=C_MUTED, font=self.f_small, pady=(8, 0))
            if res.get("northstar") == "untouched":
                self.label(self.body, "설치 전부터 있던 Northstar 는 그대로 뒀어요.", font=self.f_small, pady=(8, 0))
            elif res.get("northstar") == "kept":
                self.label(self.body, "Northstar 는 그 사이 다른 버전으로 바뀌어 있어서 그대로 뒀어요.", font=self.f_small, pady=(8, 0))
            kept = (res.get("leftovers") or {}).get("kept")
            if kept:
                self.label(self.body, "게임 폴더의 R2Northstar 폴더는 따로 넣으신 것(%s)이 있어서 남겨 뒀어요." % kept_text(kept),
                           font=self.f_small, pady=(8, 0))
            self.buttons([("닫기", self.root.destroy, True)])
            return
        self.header("done", "지우지 못했어요")
        self.clear(self.body)
        self.label(self.body, msg, foreground=C_WARN)
        if res.get("kind") == "admin":
            ttk.Button(self.body, text="관리자 권한으로 다시 열기", command=self.elevate).pack(anchor="w", pady=(10, 0))
        else:
            self.label(self.body, "[< 처음으로]를 누른 뒤 [한글패치 지우기]를 한 번 더 눌러 주세요.\n"
                                  "지우다 멈춘 곳부터 이어서 지워요.", pady=(10, 0))
        self.buttons([("< 처음으로", self.show_intro, False), ("닫기", self.root.destroy, True)], left=("기록 보기", self.open_log))

    def close(self):
        if self.busy:
            messagebox.showinfo(APP_TITLE, "작업이 끝난 뒤 닫아 주세요.")
            return
        self.root.destroy()


def workarea(root):
    """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다.
    시험 때는 HPS_TF2_WORKAREA="left,top,너비,높이" 로 작은 화면을 흉내 낸다(사용자의 배율은 바꾸지 않는다)."""
    fake = os.environ.get("HPS_TF2_WORKAREA")
    if fake:
        try:
            l, t, w, h = (int(x) for x in fake.split(","))
            return l, t, w, h
        except ValueError:
            pass
    try:
        from ctypes import wintypes
        rc = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):  # SPI_GETWORKAREA
            return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def fit_window(root, w=WIN_W, h=WIN_H):
    """처음 크기를 작업 영역 안에 맞추고 크기를 바꿀 수 있게 한다(고정 크기·minsize 고정 금지 — 작업 규칙 15).
    → 맞춘 (너비, 높이). 마법사는 높이를 보고 배너를 줄이거나 뺀다."""
    left, top, aw, ah = workarea(root)
    w = max(1, min(w, aw - 16))   # 테두리 몫
    h = max(1, min(h, ah - 48))   # 제목 표시줄·테두리 몫
    root.geometry("%dx%d+%d+%d" % (w, h, left + max(0, (aw - w) // 2 - 8), top + max(0, (ah - h) // 3 - 16)))
    root.minsize(min(w, 480), min(h, 360))
    root.resizable(True, True)
    root._hps_fit_h = h
    return w, h


def run_gui(preset_game=None):
    # DPI 인식은 켜지 않는다 — 창 폭(660)과 배너가 픽셀로 고정돼 있어, 켜면 150% 화면에서
    # 글자만 커지고 창은 그대로라 줄이 넘친다. 스타샌드·스튜디오 마법사와 같다.
    # 대신 Windows 가 배율만큼 창을 키우므로, 처음 크기를 작업 영역 안에 맞춘다(Probably Stolen 2026-11-03 제보 — 단추가 잘렸다).
    root = tk.Tk()
    fit_window(root)
    Wizard(root, preset_game)
    root.mainloop()


# ================================================================ 명령줄

def _setup_cli_output():
    """창 모드 exe 는 stdout 이 없다 — 물려받은 파이프가 있으면 거기로, 콘솔에서 불렀으면 그 콘솔로."""
    if sys.stdout is not None:
        try:
            if not sys.stdout.isatty():
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        if sys.stderr is None:
            sys.stderr = sys.stdout
        return
    out = None
    try:
        import msvcrt
        k32 = ctypes.windll.kernel32
        k32.GetStdHandle.restype = ctypes.c_void_p
        h = k32.GetStdHandle(-11)
        if h and h != ctypes.c_void_p(-1).value:
            try:
                out = open(msvcrt.open_osfhandle(h, os.O_WRONLY), "w", encoding="utf-8", errors="replace", buffering=1)
            except OSError:
                out = None
        if out is None and k32.AttachConsole(ctypes.c_uint32(-1).value):
            cp = k32.GetConsoleOutputCP()
            out = open("CONOUT$", "w", encoding="cp%d" % cp if cp else "utf-8", errors="replace", buffering=1)
    except Exception:
        out = None
    if out is None:
        out = open(os.devnull, "w")
    sys.stdout = out
    sys.stderr = out


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        _setup_cli_output()
        super().error(message)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = _Parser(prog="Titanfall2_한글패치설치", description=APP_TITLE)
    act = ap.add_mutually_exclusive_group()
    act.add_argument("--install", action="store_true", help="설치")
    act.add_argument("--uninstall", action="store_true", help="제거(설치 전으로 되돌리기)")
    act.add_argument("--status", action="store_true", help="찾은 게임·Northstar·설치 상태만 보기")
    ap.add_argument("--yes", "-y", action="store_true", help="묻지 않고 바로 한다")
    ap.add_argument("--dry-run", action="store_true", help="무엇을 할지 보여 주기만 한다")
    ap.add_argument("--game", help="게임 폴더(Titanfall2.exe 가 있는 곳)")
    ap.add_argument("--no-subtitles", action="store_true",
                    help="모드가 게임을 처음 켤 때 자막을 켜지 않게 한다(모드 mod.json 의 %s 기본값을 1 로)" % CC_INIT_CVAR)
    ap.add_argument("--northstar-zip", help="Northstar 를 받지 않고 이 zip 을 쓴다")
    ap.add_argument("--no-download", action="store_true", help="GitHub 에서 받지 않는다(옆에 둔 zip 만)")
    ap.add_argument("--payload", help="한글패치 zip (기본: 이 프로그램 옆의 %s)" % MOD_ZIP)
    ap.add_argument("--launch-files", action="store_true",
                    help="시험용: 실행 옵션 대신 run_northstar.txt·ns_startup_args.txt 로 켠다"
                         "(공식 소스상 -vanilla·-noallocconsole 은 이렇게는 안 먹는다)")
    ap.add_argument("--json", action="store_true", help="마지막에 결과를 JSON 한 줄로 찍는다")
    cli_flags = ("--install", "--uninstall", "--status", "--dry-run", "-h", "--help", "--json", "--yes", "-y")
    if any(a in cli_flags for a in argv):
        _setup_cli_output()
    a = ap.parse_args(argv)
    if not (a.install or a.uninstall or a.status or a.dry_run):
        run_gui(a.game)
        return 0

    def say(msg):
        try:
            print(msg, flush=True)
        except Exception:
            pass
    log = make_log(say)

    def finish(code, res):
        res = dict(res)
        res.setdefault("exit", code)
        res.setdefault("log", str(log_path()))
        try:
            result_path().write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
        except OSError:
            pass
        if a.json:
            say(json.dumps(res, ensure_ascii=False))
        return code

    if a.status:
        return finish(0, {"ok": True, "status": status()})
    if a.game:
        game = normalize_game_dir(a.game)
        if game is None:
            say("그 폴더에는 Titanfall2.exe 가 없어요: %s" % a.game)
            return finish(1, {"ok": False, "error": "game not found", "game": a.game})
    else:
        found = find_games()
        if not found:
            say("게임 폴더를 찾지 못했어요. --game 으로 알려 주세요.")
            return finish(1, {"ok": False, "error": "game not found"})
        have = [x for x in found if is_installed(x["path"])] if a.uninstall else []
        pick = (have or found)[0]
        game = Path(pick["path"])
        if len(found) > 1:
            say("게임이 %d곳에 있어요. 이것을 써요(%s): %s" % (len(found), pick["source"], game))
    opts = {"subtitles": not a.no_subtitles, "northstar_zip": a.northstar_zip, "download": not a.no_download,
            "payload": a.payload, "launch_files": a.launch_files}
    try:
        if a.uninstall:
            pl = plan_uninstall(game)
            if a.dry_run or not a.yes:
                say(json.dumps(pl, ensure_ascii=False, indent=1))
                if not a.dry_run:
                    say("실제로 지우려면 --yes 를 붙여 주세요.")
                return finish(0 if a.dry_run else 2, {"ok": True, "dry_run": True, "plan": pl})
            res = uninstall(game, log=log)
            say("다 지웠어요. 스팀 실행 옵션에 넣었던 한 줄(%s)도 지워 주세요." % LAUNCH_LINE)
            return finish(0, res)
        pl = plan(game, opts)
        if a.dry_run or not a.yes:
            say(json.dumps(pl, ensure_ascii=False, indent=1))
            if not a.dry_run:
                say("실제로 설치하려면 --yes 를 붙여 주세요.")
            return finish(0 if a.dry_run else 2, {"ok": True, "dry_run": True, "plan": pl})
        res = install(game, opts, log=log)
        for w in res.get("warnings") or []:
            say("[알림] " + w.replace("\n", " "))
        if a.launch_files:
            say("설치가 끝났어요(시험용 파일 방식). 스팀에서 [플레이]로 켜 보세요.")
        else:
            say("설치가 끝났어요. 스팀 실행 옵션에 이 한 줄을 붙여 넣은 뒤 [플레이]를 눌러 주세요: %s" % LAUNCH_LINE)
        return finish(0, res)
    except UserError as e:
        say(str(e) + ("\n" + NS_PAGE if e.kind == "northstar" else ""))
        return finish(1, {"ok": False, "error": str(e), "kind": e.kind, "game": str(game),
                          "url": NS_PAGE if e.kind == "northstar" else None,
                          "rolled_back": getattr(e, "hps_rolled_back", None)})
    except Exception as e:
        file_log(traceback.format_exc())
        say("생각지 못한 문제: %r" % e)
        return finish(1, {"ok": False, "error": repr(e), "game": str(game), "rolled_back": getattr(e, "hps_rolled_back", None)})


if __name__ == "__main__":
    sys.exit(main())
