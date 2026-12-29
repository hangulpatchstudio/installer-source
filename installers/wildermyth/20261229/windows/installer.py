# -*- coding: utf-8 -*-
"""와일더미스(Wildermyth) 한글패치 설치 마법사 (윈도우).

## 무엇을 하나 (build/install_plan.md · ACTIVATION_C.md 가 정본)

켜는 방식은 **C안(둘 다)** 이다(`DEFAULT_ACTIVATION = "both"`, 주인 결정 2026-10-13). 새 번역·글꼴 파일을 넣고,
게임 언어를 ko 로 맞춘 뒤, 에이전트(`wildermyth-ko.jar`)를 게임 JVM에 붙이는 길 **둘을 함께** 쓴다.

- ① **config.json 직접** — 게임 폴더 `config.json` 의 `vmArgs` 에 `-javaagent:<게임폴더>/wildermyth-ko.jar` 를 더한다(실제로는 절대 경로).
  스팀을 안 켜도·사용자가 아무것도 안 해도 **바로** 한글로 켜진다. 약점: 무결성 검사·config.json 바꾸는 업데이트 때 풀린다. **늘 한다.**
  원본은 `config.json.wildermyth-ko.bak` 로 1회 백업하고, 되돌릴 바이트는 기록에도 적는다.
- ② **스팀 시작 옵션** — `localconfig.vdf` 의 `apps/763890/LaunchOptions` 에 `-c --config=wildermyth-ko-launch.json`.
  실행기가 원본 config.json 을 읽어 에이전트를 붙여 게임을 다시 띄운다. 새 파일·스팀 설정이라 **무결성 검사·업데이트에도 안 풀린다.**
  **시도** 하되, 스팀 재시작 거부·안 꺼짐·계정 없음이면 **②만 건너뛴다**(①이 됐으니 게임은 이미 한글로 켜진다). 마지막 화면이 이미지·설명·[복사]로 직접 넣는 법을 안내한다.

에이전트가 두 번 붙지 않게 — 실행기(②)는 읽은 config.json 에 우리 `-javaagent` 가 이미 있으면(①이 넣어 둠) 다시 더하지 않는다(jar 쪽에서 처리). ACTIVATION_C 참고.

1. **게임 폴더 찾기** — 스팀 `config/libraryfolders.vdf` 의 모든 라이브러리에서 `steamapps/common/Wildermyth/wildermyth.exe`.
   못 찾으면 사람이 고른다.
2. **파일 넣기** — 동봉한 `wildermyth-ko-files.zip`(= `build/out/game/`, 목록은 zip 의 항목 이름 = `FILES.txt`)을 게임 폴더에
   **없는 파일만** 넣는다. 넣기 전에 전체를 `exists` 로 보고, 이미 있는 경로는 건너뛰고 보고한다. 넣은 목록은 게임 폴더의
   `wildermyth-ko-installed.txt` 에 남겨 지울 때 쓴다. 다시 돌리면(업데이트) 목록 안의 경로는 우리 것이므로 바뀐 것만 갱신한다.
3. **언어 ko** — `players/_recent_/interfaceOptions.json`: 없으면 `{"locale":"ko"}`, 있으면 그 칸만 `ko` 로(원래 값은 기록에 적어 되돌린다).
4. **①·② 활성화** (위).
5. **지우기** — ②(시작 옵션의 우리 문자열) → ①(config.json 의 우리 -javaagent 줄, 원래 vmArgs 로) → 목록대로 파일 삭제 +
   `wildermyth-ko.json`·`logs/wildermyth-ko.log*` + 우리가 만든 빈 폴더 → locale 원래 값.

⚠ jar 가 없는데 시작 옵션이 남으면 게임이 안 켜진다(agent/README 7-3) — 그래서 지울 때 시작 옵션을 **먼저** 뺀다.
스팀을 못 끄면(거절) 지우기를 시작하지 않는다.

1. **게임 폴더 찾기** — 스팀 `config/libraryfolders.vdf` 의 모든 라이브러리에서 `steamapps/common/Wildermyth/wildermyth.exe`.
   못 찾으면 사람이 고른다.
2. **파일 넣기** — 동봉한 `wildermyth-ko-files.zip`(= `build/out/game/`, 목록은 zip 의 항목 이름 = `FILES.txt`)을 게임 폴더에
   **없는 파일만** 넣는다. 넣기 전에 전체를 `exists` 로 보고, 이미 있는 경로는 건너뛰고 보고한다. 넣은 목록은 게임 폴더의
   `wildermyth-ko-installed.txt` 에 남겨 지울 때 쓴다. 다시 돌리면(업데이트) 목록 안의 경로는 우리 것이므로 바뀐 것만 갱신한다.
3. **언어 ko** — `players/_recent_/interfaceOptions.json`: 없으면 `{"locale":"ko"}`, 있으면 그 칸만 `ko` 로(원래 값은 기록에 적어 되돌린다).
4. **스팀 시작 옵션** — `userdata/<계정>/config/localconfig.vdf` 의
   `UserLocalConfigStore/Software/Valve/Steam/apps/763890/LaunchOptions` 에 `-c --config=wildermyth-ko-launch.json` 을 넣는다.
   값이 있으면 뒤에 덧붙이고(공백), 블록이 없으면 만든다. **그 한 줄(블록) 말고는 바이트 그대로** 둔다(전체를 다시 쓰지 않는다).
   고치기 전 `localconfig.vdf.wildermyth-ko.bak` 을 한 번 남긴다.
   스팀이 켜져 있으면 스팀이 끌 때 이 파일을 되돌리므로, 사람이 동의하면 `steam.exe -shutdown` → 꺼질 때까지(60초) 기다림 →
   고침 → 스팀 다시 켬. 거절하거나 60초 안에 안 꺼지면 그 단계만 건너뛰고 마지막 화면에서 한 줄 + [복사] 로 안내한다.
5. **지우기** — 시작 옵션에서 우리 문자열만 뺌(같은 스팀 절차) → 목록대로 파일 삭제 + `wildermyth-ko.json`·`logs/wildermyth-ko.log*` +
   우리가 만든 빈 폴더 → locale 원래 값.

⚠ jar 가 없는데 시작 옵션이 남으면 게임이 안 켜진다(agent/README 7-3) — 그래서 지울 때 시작 옵션을 **먼저** 뺀다.
스팀을 못 끄면(거절) 지우기를 시작하지 않는다.

## 명령줄 (지휘 대화 자동 시험용)

    Wildermyth_한글패치설치.exe --status --json
    Wildermyth_한글패치설치.exe --install --yes [--game <폴더>] [--steam-root <스팀 폴더>] [--payload <zip|폴더>] [--no-steam-restart] [--json]
    Wildermyth_한글패치설치.exe --install --dry-run
    Wildermyth_한글패치설치.exe --uninstall --yes [--game <폴더>] [--steam-root <스팀 폴더>]

로그: %TEMP%\\hps-wildermyth-ko-install.log · 결과: %TEMP%\\hps-wildermyth-ko-install-result.json

## 왜 tkinter + 스레드 + 큐인가

받는 사람 PC 에 무엇이 깔려 있는지 모른다. tkinter 는 표준 라이브러리라 exe 가 작다. 파일 작업은 워커 스레드에서 돌리고
워커는 큐에 메시지만 넣는다 — tkinter 위젯은 만든 스레드에서만 만져야 한다. (타이탄폴 2·스타샌드 마법사와 같은 틀)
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
import zipfile
import zlib
from pathlib import Path

APP_TITLE = "와일더미스 한글패치 설치"
GAME = "와일더미스"
APPID = "763890"
GAME_EXE = "wildermyth.exe"
GAME_FOLDER = "Wildermyth"
PROC_NAMES = ("wildermyth.exe",)
STEAM_PROC = "steam.exe"
PAYLOAD_ZIP = "wildermyth-ko-files.zip"
STATE_FILE = "wildermyth-ko-installed.txt"
#: 스팀 시작 옵션에 넣는 한 줄 (agent/DESIGN.md 3절 '정함')
LAUNCH_LINE = "-c --config=wildermyth-ko-launch.json"
LAUNCH_RE = re.compile(r"(?<!\S)-c\s+--config=wildermyth-ko-launch\.json(?!\S)")
#: 실행기가 켤 때마다 만드는 파일 · 에이전트 로그 — 우리 목록 밖이라 지울 때 따로 지운다
RUNTIME_FILES = ("wildermyth-ko.json",)
RUNTIME_LOG_DIR = "logs"
RUNTIME_LOG_RE = re.compile(r"^wildermyth-ko\.log(\.\d+)?$", re.I)
#: 우리가 새로 만드는 폴더 (install_plan 1절). 기록에 없어도 빈 채로 남으면 지운다.
OUR_DIRS = ("assets/fonts/ko/LICENSES", "assets/fonts/ko")
LOCALE_REL = "players/_recent_/interfaceOptions.json"
LOCALE_NEW = '{"locale":"ko"}'
VDF_PATH = ("UserLocalConfigStore", "Software", "Valve", "Steam", "apps", APPID)
STEAMID64_BASE = 76561197960265728
STEAM_WAIT_SEC = 60
SCHEMA = 1
#: 켜는 방식 — C안(둘 다). ACTIVATION_C.md. "both" = config.json(①) + 스팀 시작 옵션(②).
#: "config" = ①만, "steam" = ②만 (시험·되돌리기 호환용으로 남겨 둔다).
DEFAULT_ACTIVATION = "both"
PACKR_JAR = "wildermyth-ko.jar"
#: config.json vmArgs 에 넣는 JVM 옵션. 실제 값은 게임 폴더로 절대 경로를 만든다(packr_agent_arg).
PACKR_AGENT = "-javaagent:" + PACKR_JAR
PACKR_AGENT_RE = re.compile(r"^-javaagent:(?:.*[/\\])?wildermyth-ko\.jar(?:=.*)?$", re.I)
PACKR_BAK = "config.json.wildermyth-ko.bak"


def packr_agent_arg(game) -> str:
    """config.json vmArgs 에 넣을 값 — 게임 폴더 절대 경로(ACTIVATION_C ①). packr 작업 폴더에 상관없이 jar 를 찾게."""
    return "-javaagent:" + str(Path(game) / PACKR_JAR)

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
NO_PAYLOAD_MSG = ("한글패치 파일(%s)이 설치 마법사 옆에 없어요.\n"
                  "받은 압축 파일을 먼저 전부 풀고, 풀린 폴더에서 다시 실행해 주세요." % PAYLOAD_ZIP)
STEAM_ASK_MSG = ("스팀이 켜져 있으면 한글패치를 켜는 설정을 저장할 수 없어요.\n"
                 "스팀을 잠깐 끄고 다시 켤게요. 괜찮을까요?")
STEAM_ASK_UNINSTALL_MSG = ("스팀이 켜져 있으면 한글패치를 켜는 설정을 지울 수 없어요.\n"
                           "스팀을 잠깐 끄고 다시 켤게요. 괜찮을까요?")
STEAM_REFUSED_UNINSTALL_MSG = ("스팀을 끄지 않으면 지울 수 없어요.\n"
                               "스팀을 직접 끈 다음 [한글패치 지우기]를 한 번 더 눌러 주세요.")
STEAM_TIMEOUT_UNINSTALL_MSG = ("스팀이 1분 안에 꺼지지 않았어요.\n"
                               "스팀이 완전히 꺼진 다음 [한글패치 지우기]를 한 번 더 눌러 주세요.")


class UserError(RuntimeError):
    """사람에게 그대로 보여 줄 문장을 담은 실패. kind 로 화면이 단추를 고른다(admin / steam)."""

    def __init__(self, msg, kind=""):
        super().__init__(msg)
        self.kind = kind


# ================================================================ 기록(로그)

_log_lock = threading.Lock()


def log_path() -> Path:
    return Path(os.environ.get("HPS_WM_LOG") or (Path(tempfile.gettempdir()) / "hps-wildermyth-ko-install.log"))


def result_path() -> Path:
    return Path(os.environ.get("HPS_WM_RESULT") or (Path(tempfile.gettempdir()) / "hps-wildermyth-ko-install-result.json"))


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


def sha256_stream(fh) -> str:
    h = hashlib.sha256()
    for chunk in iter(lambda: fh.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


def _eul_reul(s: str) -> str:
    """'…설정' → '을', '…개'·'…(한국어)' → '를'. 끝의 괄호 덧말은 건너 앞 낱말 받침으로 고른다."""
    t = re.sub(r"\([^()]*\)\s*$", "", s).rstrip()
    for ch in reversed(t):
        if "가" <= ch <= "힣":
            return "을" if (ord(ch) - 0xAC00) % 28 else "를"
        if ch.isalnum():
            break
    return "을(를)"


def crc32_file(p) -> int:
    c = 0
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(chunk, c)
    return c & 0xFFFFFFFF


#: 우리 한글패치만 쓰는 이름 자리. 와일더미스 원본에는 한국어가 없어서 이 이름의 파일을 내지 않는다.
#: 기록(설치 목록) 없이 이 자리에 이미 있는 파일은 예전에 넣은 우리 파일(손 설치·기록 잃음)로 보고 이어받아 새 것으로 바꾼다.
#: 2026-10-15 주인 PC: 손으로 넣어 둔 예전 파일 2,332개를 '게임 쪽 파일' 로 보고 전부 건너뛰어 옛 jar 가 남았고, 설치가 멈췄다.
_OUR_NAME_RE = re.compile(r"_ko\.(properties|json|png)$")
_OUR_FIXED = {"wildermyth-ko.jar", "wildermyth-ko-launch.json", "assets/data/ko.knownlocales.json"}


def is_our_name(rel: str) -> bool:
    r = rel.replace("\\", "/").lower()
    return (r.startswith("assets/fonts/ko/") or r in _OUR_FIXED
            or _OUR_NAME_RE.search(r.rsplit("/", 1)[-1]) is not None)


def read_or_none(p: Path):
    try:
        return Path(p).read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return None


def _retry(fn, tries=6, wait=0.4):
    """백신·탐색기가 파일을 잠깐 붙잡고 있으면 바꿔 끼우기가 실패한다 — 몇 번 다시 해 본다."""
    for i in range(tries):
        try:
            return fn()
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(wait)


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


def is_link(p) -> bool:
    """심볼릭 링크·정션인가. 이런 것은 따라 들어가지도, 지우지도 않는다."""
    try:
        st = os.lstat(str(p))
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def load_manifest() -> dict:
    for base in (BUNDLE, HERE):
        p = base / "manifest.json"
        if p.is_file():
            try:
                return json.loads(p.read_text("utf-8"))
            except ValueError:
                pass
    return {}


def _fix_case(p: Path) -> Path:
    """레지스트리의 스팀 경로는 소문자라 화면에 그대로 내면 어색하다 — 실제 폴더 이름의 대소문자로 맞춘다."""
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


# ================================================================ 바깥 세계 (시험 때 가짜로 바꾼다)

class System:
    """프로세스 보기·스팀 끄고 켜기·기다리기. 시험은 이 객체를 가짜로 바꿔 실제 steam.exe 를 부르지 않는다."""

    def _tasklist(self):
        try:
            out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace",
                                 creationflags=0x08000000, timeout=20).stdout  # CREATE_NO_WINDOW
        except Exception:
            return set()
        names = set()
        for line in out.splitlines():
            names.add(line.split('","')[0].strip().strip('"').lower())
        return names

    def game_running(self) -> str:
        if os.environ.get("HPS_WM_NO_PROC_CHECK"):
            return ""
        names = self._tasklist()
        for n in PROC_NAMES:
            if n in names:
                return n
        return ""

    def steam_running(self) -> bool:
        if os.environ.get("HPS_WM_NO_PROC_CHECK"):
            return False
        return STEAM_PROC in self._tasklist()

    def steam_shutdown(self, steam_exe: Path):
        """스팀 공식 종료 인자. 스팀이 설정을 저장하고 스스로 꺼진다."""
        subprocess.Popen([str(steam_exe), "-shutdown"], cwd=str(steam_exe.parent),
                         creationflags=0x00000008 | 0x00000200, close_fds=True)  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

    def steam_start(self, steam_exe: Path):
        subprocess.Popen([str(steam_exe)], cwd=str(steam_exe.parent),
                         creationflags=0x00000008 | 0x00000200, close_fds=True)

    def sleep(self, sec: float):
        time.sleep(sec)


SYSTEM = System()


def running_game() -> str:
    return SYSTEM.game_running()


# ================================================================ VDF — 바이트 그대로 보존하는 부분 편집
#
# localconfig.vdf 는 50만 바이트가 넘고 사람의 다른 설정이 다 들어 있다. 파서로 읽어 통째로 다시 쓰면 들여쓰기·순서·
# 이스케이프가 조금씩 달라질 수 있다. 그래서 토큰의 **바이트 위치**만 알아내 그 자리에 끼워 넣거나 그 줄만 뺀다.

class _Tok:
    __slots__ = ("kind", "start", "end", "value")

    def __init__(self, kind, start, end, value=None):
        self.kind, self.start, self.end, self.value = kind, start, end, value


def _vdf_unescape(raw: bytes) -> str:
    s = raw.decode("utf-8", errors="replace")
    return s.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\\\", "\\")


def _vdf_escape(s: str) -> bytes:
    return s.replace("\\", "\\\\").replace('"', '\\"').encode("utf-8")


def _vdf_tokens(b: bytes):
    i, n = 0, len(b)
    while i < n:
        c = b[i]
        if c in b" \t\r\n":
            i += 1
        elif b[i:i + 2] == b"//":
            j = b.find(b"\n", i)
            i = n if j < 0 else j
        elif c == 0x7B:  # {
            yield _Tok("{", i, i + 1); i += 1
        elif c == 0x7D:  # }
            yield _Tok("}", i, i + 1); i += 1
        elif c == 0x22:  # "
            j = i + 1
            while j < n:
                if b[j] == 0x5C:
                    j += 2
                    continue
                if b[j] == 0x22:
                    break
                j += 1
            yield _Tok("str", i, min(j + 1, n), _vdf_unescape(b[i + 1:j]))
            i = j + 1
        elif c == 0x5B:  # [조건] — 건너뛴다
            j = b.find(b"]", i)
            i = n if j < 0 else j + 1
        else:
            j = i
            while j < n and b[j] not in b" \t\r\n{}\"":
                j += 1
            yield _Tok("str", i, j, b[i:j].decode("utf-8", errors="replace"))
            i = j


class VdfNode:
    __slots__ = ("key", "value", "open", "close", "children")

    def __init__(self, key):
        self.key, self.value, self.open, self.close, self.children = key, None, None, None, None

    def child(self, name):
        for c in self.children or []:
            if c.key.value.lower() == name.lower():
                return c
        return None


def vdf_parse(b: bytes):
    """루트 노드 목록. 모양이 이상하면 ValueError."""
    toks = list(_vdf_tokens(b))
    pos = 0

    def parse_list(stop_at_close):
        nonlocal pos
        out = []
        while pos < len(toks):
            t = toks[pos]
            if t.kind == "}":
                if stop_at_close:
                    return out
                raise ValueError("닫는 괄호가 남음 @%d" % t.start)
            if t.kind != "str":
                raise ValueError("키가 와야 할 자리 @%d" % t.start)
            node = VdfNode(t)
            pos += 1
            if pos >= len(toks):
                raise ValueError("값이 없음 @%d" % t.start)
            v = toks[pos]
            if v.kind == "{":
                node.open = v
                pos += 1
                node.children = parse_list(True)
                if pos >= len(toks) or toks[pos].kind != "}":
                    raise ValueError("블록이 안 닫힘 @%d" % v.start)
                node.close = toks[pos]
                pos += 1
            elif v.kind == "str":
                node.value = v
                pos += 1
            else:
                raise ValueError("값이 와야 할 자리 @%d" % v.start)
            out.append(node)
        if stop_at_close:
            raise ValueError("파일이 중간에 끝남")
        return out

    return parse_list(False)


def vdf_find(roots, path):
    """경로(대소문자 무시)를 따라 내려간다 → (찾은 노드 목록, 못 찾은 나머지 경로)."""
    found = []
    nodes = roots
    for i, name in enumerate(path):
        hit = None
        for c in nodes:
            if c.key.value.lower() == name.lower():
                hit = c
                break
        if hit is None:
            return found, list(path[i:])
        found.append(hit)
        if hit.children is None:
            return found, list(path[i + 1:])
        nodes = hit.children
    return found, []


class VdfStyle:
    """파일의 들여쓰기 단위·키/값 사이·줄끝 — 새 줄을 끼울 때 그 파일 모양을 따른다."""

    def __init__(self, b: bytes):
        self.eol = b"\r\n" if b"\r\n" in b else b"\n"
        m = re.search(rb"\n([ \t]+)\S", b)
        self.unit = b"\t"
        if m:
            ws = m.group(1)
            self.unit = b"\t" if b"\t" in ws else ws
        m = re.search(rb'"[^"\r\n]*"([ \t]+)"', b)
        self.sep = m.group(1) if m else b"\t\t"


def _line_start(b: bytes, pos: int) -> int:
    j = b.rfind(b"\n", 0, pos)
    return 0 if j < 0 else j + 1


def _line_end(b: bytes, pos: int) -> int:
    """pos 가 든 줄의 끝(줄바꿈 포함) 다음 자리."""
    j = b.find(b"\n", pos)
    return len(b) if j < 0 else j + 1


def _indent_of(b: bytes, pos: int) -> bytes:
    ls = _line_start(b, pos)
    m = re.match(rb"[ \t]*", b[ls:pos])
    return m.group(0)


def vdf_set_launch_options(b: bytes, path, key: str, token: str) -> tuple:
    """path 블록의 key 값에 token 을 넣는다 → (새 바이트 또는 None, 어떻게 했나).

    어떻게: "already"(이미 있음) / "appended"(값 뒤에 덧붙임) / "added-line"(줄을 만듦) / "created:<만든 블록들>"
    만든 것은 지울 때 되돌리려고 적어 둔다. 없는 블록은 path 를 따라 내려가며 만든다(맨 바깥 블록은 있어야 한다).
    """
    roots = vdf_parse(b)
    found, rest = vdf_find(roots, path)
    st = VdfStyle(b)
    if not found:
        raise ValueError("설정 파일에 %s 블록이 없음" % path[0])
    last = found[-1]
    if last.children is None:
        raise ValueError("%s 가 블록이 아님" % last.key.value)
    if not rest:
        kv = last.child(key)
        if kv is not None and kv.value is not None:
            cur = kv.value.value
            if LAUNCH_RE.search(cur):
                return None, "already"
            body = cur.rstrip()
            new_val = (body + " " + token) if body else token
            # 값 토큰 안쪽(따옴표 사이)만 갈아 끼운다
            return b[:kv.value.start + 1] + _vdf_escape(new_val) + b[kv.value.end - 1:], "appended"
        # 블록은 있는데 줄이 없다 → 닫는 괄호 줄 앞에 한 줄
        ind = _indent_of(b, last.close.start) + st.unit
        line = ind + b'"' + _vdf_escape(key) + b'"' + st.sep + b'"' + _vdf_escape(token) + b'"' + st.eol
        at = _line_start(b, last.close.start)
        return b[:at] + line + b[at:], "added-line"
    # 없는 블록을 만든다 (rest 순서대로 중첩)
    ind = _indent_of(b, last.close.start) + st.unit
    lines = []
    for depth, name in enumerate(rest):
        d = ind + st.unit * depth
        lines.append(d + b'"' + _vdf_escape(name) + b'"' + st.eol)
        lines.append(d + b"{" + st.eol)
    d = ind + st.unit * len(rest)
    lines.append(d + b'"' + _vdf_escape(key) + b'"' + st.sep + b'"' + _vdf_escape(token) + b'"' + st.eol)
    for depth in range(len(rest) - 1, -1, -1):
        lines.append(ind + st.unit * depth + b"}" + st.eol)
    at = _line_start(b, last.close.start)
    return b[:at] + b"".join(lines) + b[at:], "created:" + ",".join(rest)


def vdf_remove_launch_options(b: bytes, path, key: str, how: str) -> tuple:
    """우리 문자열만 뺀다 → (새 바이트 또는 None, 어떻게 했나: "removed"/"absent"/"untouched").

    how 는 넣을 때 적어 둔 값. 우리가 만든 줄(added-line/created)은 값이 비면 줄째 빼고, 우리가 만든 블록이 그래서 비면 블록째 뺀다.
    남의 값에 덧붙였던 것(appended)은 우리 문자열과 그 앞 공백만 뺀다.
    """
    roots = vdf_parse(b)
    found, rest = vdf_find(roots, path)
    if rest or not found:
        return None, "absent"
    last = found[-1]
    kv = last.child(key) if last.children is not None else None
    if kv is None or kv.value is None:
        return None, "absent"
    cur = kv.value.value
    m = LAUNCH_RE.search(cur)
    if not m:
        return None, "absent"
    # 우리 토큰과 그 앞의 공백(없으면 뒤의 공백)을 뺀다
    s, e = m.start(), m.end()
    while s > 0 and cur[s - 1] in " \t":
        s -= 1
    if s == m.start():
        while e < len(cur) and cur[e] in " \t":
            e += 1
    new_val = cur[:s] + cur[e:]
    we_made_line = how.startswith("added-line") or how.startswith("created")
    if new_val.strip() == "" and we_made_line:
        # 줄째 뺀다 — 그 줄에 이 키/값만 있을 때만 (스팀은 한 줄에 하나씩 쓴다)
        ls = _line_start(b, kv.key.start)
        le = _line_end(b, kv.value.end)
        if b[ls:kv.key.start].strip() == b"" and b[kv.value.end:le].strip() == b"":
            out = b[:ls] + b[le:]
            # 우리가 만든 블록이 그래서 비면 블록도 뺀다(안쪽부터, 우리 줄을 뺀 뒤 기준으로 다시 파싱)
            if how.startswith("created:"):
                out = _remove_empty_made_blocks(out, path, [x for x in how[len("created:"):].split(",") if x])
            return out, "removed"
    return b[:kv.value.start + 1] + _vdf_escape(new_val) + b[kv.value.end - 1:], "removed"


def _remove_empty_made_blocks(b: bytes, path, made) -> bytes:
    """우리가 만든 블록(made: path 끝에서부터 len(made)개)이 비어 있으면 안쪽부터 뺀다."""
    base = list(path[:len(path) - len(made)])
    for i in range(len(made), 0, -1):
        roots = vdf_parse(b)
        found, rest = vdf_find(roots, base + list(made[:i]))
        if rest or not found:
            continue
        node = found[-1]
        if node.children is None or node.children:
            break  # 그 사이 스팀이 무언가를 넣었다 — 남긴다
        ls = _line_start(b, node.key.start)
        le = _line_end(b, node.close.end)
        if b[ls:node.key.start].strip() != b"" or b[node.close.end:le].strip() != b"":
            break
        b = b[:ls] + b[le:]
    return b


def vdf_get_launch_options(b: bytes, path, key: str):
    """지금 값(없으면 None). 읽기만."""
    try:
        roots = vdf_parse(b)
    except ValueError:
        return None
    found, rest = vdf_find(roots, path)
    if rest or not found or found[-1].children is None:
        return None
    kv = found[-1].child(key)
    return kv.value.value if kv is not None and kv.value is not None else None


# ================================================================ 스팀 찾기

DEFAULT_STEAM = (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam")
#: 시험·명령줄용 — 레지스트리를 안 보고 이 폴더를 스팀으로 본다
STEAM_ROOT_OVERRIDE = None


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
    """스팀 설치 폴더 후보(config/ 와 userdata/ 가 있는 곳)."""
    if STEAM_ROOT_OVERRIDE is not None:
        return [Path(STEAM_ROOT_OVERRIDE)]
    env = os.environ.get("HPS_WM_STEAM_ROOT")
    if env:
        return [Path(env)]
    roots = []
    for v in (_reg_read("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
              + _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Valve\Steam", "InstallPath")):
        roots.append(Path(v))
    roots += [Path(p) for p in DEFAULT_STEAM]
    return roots


def steam_root():
    """실제로 있는 첫 스팀 폴더(config/libraryfolders.vdf 또는 steam.exe 가 있는 곳). 없으면 None."""
    for r in steam_roots():
        try:
            if (r / "config" / "libraryfolders.vdf").is_file() or (r / "steam.exe").is_file():
                return _fix_case(r)
        except OSError:
            pass
    return None


def steam_exe():
    r = steam_root()
    return (r / "steam.exe") if r is not None else None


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
        # 스팀 설치 폴더의 config/libraryfolders.vdf 가 정본이고, steamapps/libraryfolders.vdf 는 옛 자리
        for vdf in (r / "config" / "libraryfolders.vdf", r / "steamapps" / "libraryfolders.vdf"):
            try:
                text = vdf.read_text("utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r'"path"\s+"([^"]+)"', text):
                add(m.group(1).replace("\\\\", "\\"))
    return libs


def active_accountid() -> int:
    """지금 스팀에 로그인해 있는 계정(32비트). 스팀이 꺼져 있거나 읽지 못하면 0."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam\ActiveProcess") as k:
            return int(winreg.QueryValueEx(k, "ActiveUser")[0])
    except (ImportError, OSError, ValueError, TypeError):
        return 0


def steam_account():
    """시작 옵션을 넣을 계정 → {"id64", "accountid", "name", "how"} 또는 None.

    `config/loginusers.vdf` 의 `MostRecent "1"` 인 SteamID64 → userdata 폴더 이름은 32비트 accountid(SteamID64 − 76561197960265728).
    MostRecent 가 없으면 loginusers 에 계정이 하나뿐일 때 그것, 그것도 아니면 userdata 에 폴더가 하나뿐일 때 그것.
    2026-12 에 본 새 스팀은 MostRecent 를 적지 않는다 → 지금 로그인한 계정, 자동 로그인 계정, 가장 나중에 로그인한 계정 순으로 찾는다.
    """
    r = steam_root()
    if r is None:
        return None
    users = []
    raw = read_or_none(r / "config" / "loginusers.vdf")
    if raw is not None:
        try:
            roots = vdf_parse(raw)
        except ValueError:
            roots = []
        top = roots[0] if roots else None
        for u in (top.children or []) if top is not None and top.children is not None else []:
            if not u.key.value.isdigit() or u.children is None:
                continue
            name = u.child("PersonaName") or u.child("AccountName")
            most, auto, when = u.child("MostRecent"), u.child("AutoLogin"), u.child("timestamp")
            text = lambda n: n.value.value.strip() if n is not None and n.value else ""
            users.append({"id64": int(u.key.value), "name": name.value.value if name and name.value else "",
                          "most_recent": text(most) == "1", "auto": text(auto) == "1",
                          "when": int(text(when)) if text(when).isdigit() else 0})
    pick, how = None, ""
    recent = [u for u in users if u["most_recent"]]
    if recent:
        pick, how = recent[0], "MostRecent"
    elif len(users) == 1:
        pick, how = users[0], "loginusers 에 계정 하나"
    elif users:
        active = active_accountid()
        now = [u for u in users if active and u["id64"] - STEAMID64_BASE == active]
        auto = [u for u in users if u["auto"]]
        if now:
            pick, how = now[0], "지금 로그인한 계정"
        elif len(auto) == 1:
            pick, how = auto[0], "자동 로그인 계정"
        elif max(u["when"] for u in users):
            pick, how = max(users, key=lambda u: u["when"]), "가장 나중에 로그인한 계정"
    if pick is not None:
        acc = pick["id64"] - STEAMID64_BASE
        if (r / "userdata" / str(acc)).is_dir():
            return {"id64": pick["id64"], "accountid": acc, "name": pick["name"], "how": how}
    # userdata 에 폴더가 하나뿐이면 그것
    try:
        dirs = [d for d in (r / "userdata").iterdir() if d.is_dir() and d.name.isdigit() and d.name != "0"]
    except OSError:
        dirs = []
    if len(dirs) == 1:
        acc = int(dirs[0].name)
        return {"id64": acc + STEAMID64_BASE, "accountid": acc, "name": "", "how": "userdata 폴더 하나"}
    return None


def localconfig_path(account=None):
    r = steam_root()
    account = account if account is not None else steam_account()
    if r is None or account is None:
        return None
    return r / "userdata" / str(account["accountid"]) / "config" / "localconfig.vdf"


# ================================================================ 게임 찾기

def is_game_dir(p) -> bool:
    try:
        return (Path(p) / GAME_EXE).is_file()
    except OSError:
        return False


def normalize_game_dir(p):
    """사람이 고른 폴더 — 게임 폴더 한 단계 위(스팀 라이브러리 등)나 실행 파일을 골라도 찾아 준다."""
    if not p:
        return None
    p = Path(str(p).strip().strip('"'))
    try:
        if p.is_file():
            p = p.parent
    except OSError:
        pass
    for c in (p, p / GAME_FOLDER, p / "common" / GAME_FOLDER, p / "steamapps" / "common" / GAME_FOLDER):
        if is_game_dir(c):
            return c
    return None


def find_games():
    """[{path, source}] — 스팀 라이브러리 전부."""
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
        names.append(GAME_FOLDER)
        for n in names:
            add(sa / "common" / n, "스팀")
    return out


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


# ================================================================ 한글패치 묶음 (zip 또는 폴더)

def _safe_rel(name: str):
    """게임 폴더 밖으로 나가는 이름(Zip Slip)은 None."""
    name = (name or "").replace("\\", "/")
    if not name or name.endswith("/"):
        return None
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return None
    parts = [x for x in name.split("/") if x not in ("", ".")]
    if not parts or ".." in parts or any(":" in x for x in parts):
        return None
    return "/".join(parts)


class Payload:
    """동봉한 한글패치 파일들. zip(배포)이나 폴더(시험·빌드 전) 둘 다 받는다."""

    def __init__(self, path):
        self.path = Path(path)
        self._zip = None
        self._info = {}
        if self.path.is_dir():
            self.kind = "dir"
            self.names = sorted(p.relative_to(self.path).as_posix() for p in self.path.rglob("*") if p.is_file())
        elif self.path.is_file():
            self.kind = "zip"
            try:
                self._zip = zipfile.ZipFile(str(self.path))
            except (zipfile.BadZipFile, OSError):
                raise UserError("한글패치 파일이 손상됐어요. 사이트에서 다시 받아 주세요.")
            names = []
            for info in self._zip.infolist():
                rel = _safe_rel(info.filename)
                if rel is None:
                    if not info.filename.endswith("/"):
                        file_log("압축 안의 이상한 이름을 건너뜀: %r" % info.filename)
                    continue
                self._info[rel] = info
                names.append(rel)
            self.names = sorted(names)
        else:
            raise UserError(NO_PAYLOAD_MSG)
        if not self.names:
            raise UserError("한글패치 파일이 비어 있어요. 사이트에서 다시 받아 주세요.")

    def size(self, rel) -> int:
        if self.kind == "dir":
            return (self.path / rel).stat().st_size
        return self._info[rel].file_size

    def open(self, rel):
        if self.kind == "dir":
            return open(self.path / rel, "rb")
        return self._zip.open(self._info[rel])

    def sha256(self, rel) -> str:
        with self.open(rel) as f:
            return sha256_stream(f)

    def crc32(self, rel) -> int:
        """같은 파일인지 빨리 가를 때 — zip 은 안에 적힌 값을 그대로 쓴다(풀지 않는다)."""
        if self.kind == "dir":
            return crc32_file(self.path / rel)
        return self._info[rel].CRC & 0xFFFFFFFF

    def total(self) -> int:
        return sum(self.size(n) for n in self.names)

    def close(self):
        if self._zip is not None:
            self._zip.close()


def payload_path(override=None) -> Path:
    if override:
        return Path(override)
    embedded = BUNDLE / PAYLOAD_ZIP
    return embedded if embedded.is_file() else HERE / PAYLOAD_ZIP


# ================================================================ 설치 기록 (게임 폴더 wildermyth-ko-installed.txt)
#
# 첫 줄 "# wildermyth-ko-installed 1", 이어 "# 키: JSON" 머리, 빈 줄, 그 뒤 넣은 파일의 상대 경로 한 줄에 하나.
# 지울 때 이 목록만 믿는다 — 목록 밖의 게임 파일은 손대지 않는다.

def state_path(game) -> Path:
    return Path(game) / STATE_FILE


def load_state(game):
    """{"meta": {...}, "files": [...]} 또는 None."""
    raw = read_or_none(state_path(game))
    if raw is None:
        return None
    meta, files = {}, []
    for line in raw.decode("utf-8-sig", errors="replace").splitlines():
        line = line.rstrip("\r")
        if not line.strip():
            continue
        if line.startswith("#"):
            m = re.match(r"^#\s*([A-Za-z0-9_]+):\s*(.*)$", line)
            if m:
                try:
                    meta[m.group(1)] = json.loads(m.group(2))
                except ValueError:
                    meta[m.group(1)] = m.group(2)
            continue
        rel = _safe_rel(line.strip())
        if rel:
            files.append(rel)
    return {"meta": meta, "files": files}


def save_state(game, meta: dict, files):
    lines = ["# wildermyth-ko-installed %d" % SCHEMA,
             "# 한글패치 파일 목록과 설치 전 설정이에요. 실행 설정은 제거할 때 복원해요.",
             "# 이 파일은 [한글패치 지우기]가 써요 — 지우지 마세요."]
    for k, v in meta.items():
        lines.append("# %s: %s" % (k, json.dumps(v, ensure_ascii=False)))
    lines.append("")
    lines.extend(sorted(set(files)))
    write_atomic(state_path(game), ("\n".join(lines) + "\n").encode("utf-8"))


def is_installed(game) -> bool:
    if not game:
        return False
    try:
        return state_path(game).is_file()
    except OSError:
        return False


# ================================================================ 언어 ko — players/_recent_/interfaceOptions.json

_LOCALE_RE = re.compile(r'("locale"\s*:\s*)("(?:[^"\\]|\\.)*"|null)')


def read_locale(game):
    """(파일이 있나, 지금 locale 값(없으면 None), 원문 바이트)."""
    raw = read_or_none(Path(game) / LOCALE_REL)
    if raw is None:
        return False, None, None
    try:
        d = json.loads(raw.decode("utf-8-sig"))
        return True, (d.get("locale") if isinstance(d, dict) else None), raw
    except ValueError:
        return True, None, raw


def _locale_dirs_to_make(game):
    """locale 파일을 만들려면 새로 생기는 폴더(기록해 두고 지울 때 비면 지운다)."""
    out = []
    cur = Path(game)
    for part in Path(LOCALE_REL).parent.parts:
        cur = cur / part
        if not cur.exists():
            out.append(cur.relative_to(game).as_posix())
    return out


def set_locale_ko(game, log) -> dict:
    """{"before": 값|None, "existed": bool, "set": bool, "dirs": [만든 폴더]}. 못 고치면 set=False 로 알리고 넘어간다."""
    p = Path(game) / LOCALE_REL
    existed, before, raw = read_locale(game)
    rec = {"before": before, "existed": existed, "set": False, "dirs": []}
    if not existed:
        rec["dirs"] = _locale_dirs_to_make(game)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(p, LOCALE_NEW.encode("utf-8"))
        except OSError as e:
            log("  [!] 언어 설정 파일을 만들지 못했어요: %s" % e)
            rec["dirs"] = []
            return rec
        rec["set"] = True
        rec["written_sha256"] = sha256_bytes(LOCALE_NEW.encode("utf-8"))
        log("게임 언어를 한국어로 맞췄어요. (설정 파일을 새로 만들었어요)")
        return rec
    if before == "ko":
        rec["set"] = True
        log("게임 언어는 이미 한국어예요.")
        return rec
    text = raw.decode("utf-8-sig", errors="replace")
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        d = json.loads(text)
        if not isinstance(d, dict):
            raise ValueError
    except ValueError:
        log("  [!] 언어 설정 파일을 읽지 못해 언어는 그대로 뒀어요. 게임 옵션에서 '한국어'를 골라 주세요.")
        return rec
    if _LOCALE_RE.search(text):
        new = _LOCALE_RE.sub(lambda m: m.group(1) + '"ko"', text, count=1)
    else:
        d["locale"] = "ko"
        new = json.dumps(d, ensure_ascii=False, indent=0)
        if "\r\n" in text:
            new = new.replace("\n", "\r\n")
    data = (b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8")
    try:
        write_atomic(p, data)
    except OSError as e:
        log("  [!] 언어 설정을 저장하지 못했어요: %s" % e)
        return rec
    rec["set"] = True
    log("게임 언어를 한국어로 맞췄어요. (원래: %s)" % ("없음" if before is None else before))
    return rec


def restore_locale(game, rec: dict, log) -> str:
    """ko 로 두었던 것을 원래대로. → "restored" / "deleted" / "kept"(사람이 그 사이 바꿈) / "absent" / "failed" """
    if not rec or not rec.get("set"):
        return "absent"
    p = Path(game) / LOCALE_REL
    existed, now, raw = read_locale(game)
    if not existed:
        return "absent"
    if now != "ko":
        log("언어는 그 사이 바뀌어 있어서 그대로 뒀어요. (지금: %s)" % now)
        return "kept"
    try:
        if not rec.get("existed"):
            if rec.get("written_sha256") and sha256_bytes(raw) == rec["written_sha256"]:
                p.unlink()
                for rel in sorted(rec.get("dirs") or [], key=lambda r: r.count("/"), reverse=True):
                    try:
                        (Path(game) / rel).rmdir()
                    except OSError:
                        pass
                log("언어 설정 파일을 지웠어요. (설치 때 새로 만든 것)")
                return "deleted"
            before_txt = "null"
        else:
            b = rec.get("before")
            before_txt = "null" if b is None else json.dumps(b, ensure_ascii=False)
        text = raw.decode("utf-8-sig", errors="replace")
        bom = raw.startswith(b"\xef\xbb\xbf")
        if _LOCALE_RE.search(text):
            new = _LOCALE_RE.sub(lambda m: m.group(1) + before_txt, text, count=1)
        else:
            return "kept"
        write_atomic(p, (b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8"))
        log("게임 언어를 설치 전으로 되돌렸어요. (%s)" % ("원래 설정 없음" if before_txt == "null" else before_txt))
        return "restored"
    except OSError as e:
        log("  [!] 언어 설정을 되돌리지 못했어요: %s" % e)
        return "failed"


# ================================================================ packr 실행 설정 (스팀 재시작 없음)

def read_packr(game):
    p = Path(game) / "config.json"
    if is_link(p):
        raise UserError("게임 실행 설정이 다른 폴더로 연결돼 있어요. 설치를 진행하지 않았어요.")
    raw = read_or_none(p)
    try:
        d = json.loads(raw.decode("utf-8-sig")) if raw is not None else None
        if (not isinstance(d, dict) or not isinstance(d.get("classPath"), list)
                or not isinstance(d.get("mainClass"), str) or not d["mainClass"]
                or not isinstance(d.get("vmArgs", []), list)
                or not all(isinstance(v, str) for v in d.get("vmArgs", []))):
            raise ValueError("invalid packr config")
    except (ValueError, UnicodeError) as e:
        raise UserError("게임 실행 설정(config.json)을 읽지 못했어요.\n설치를 진행하지 않았어요.") from e
    return raw, d


def packr_bytes(raw, d):
    """다른 JSON 항목은 보존하고, 원래 줄바꿈과 BOM 유무를 따른다."""
    text = json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    if b"\r\n" in raw:
        text = text.replace("\n", "\r\n")
    return (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")


def activate_packr(game, meta, commit, log):
    """원본 바이트를 기록한 뒤 JVM 옵션 하나(①)를 추가한다. 중단돼도 기록으로 복원 가능.

    에이전트는 **게임 폴더 절대 경로**로 넣는다(packr_agent_arg). 원본 config.json 은 config.json.wildermyth-ko.bak 로 1회 백업하고,
    되돌릴 바이트는 기록(packr.before_b64)에도 적는다(둘 중 기록이 정본, .bak 은 사람이 눈으로 확인·수동 복구용)."""
    p = Path(game) / "config.json"
    bak = Path(game) / PACKR_BAK
    raw, d = read_packr(game)
    args = d.get("vmArgs", [])
    have = any(PACKR_AGENT_RE.fullmatch(v) for v in args)
    rec = dict(meta.get("packr") or {})
    if not have or not rec.get("before_b64"):
        # 업데이트가 원본 설정을 교체했으면 새 버전을 복원 기준으로 쓴다.
        rec = {"before_b64": base64.b64encode(raw).decode("ascii"),
               "before_sha256": sha256_bytes(raw)}
    agent = packr_agent_arg(game)
    new_args = [v for v in args if not PACKR_AGENT_RE.fullmatch(v)] + [agent]
    if args == new_args:
        data = raw
    else:
        d["vmArgs"] = new_args
        data = packr_bytes(raw, d)
    rec.update({"installed_sha256": sha256_bytes(data), "agent": agent, "bak": PACKR_BAK})
    meta["packr"] = rec
    commit()   # config.json 쓰기 전에 원본 백업(기록)이 안전하게 남아 있어야 한다.
    if data != raw:
        # 눈으로 확인·수동 복구용 .bak 은 처음 한 번만(이미 우리가 연결한 뒤 다시 돌리면 덮지 않는다 — 원본이 아니게 된다).
        if not bak.exists() and not have:
            try:
                write_atomic(bak, raw)
            except OSError as e:
                file_log("config.json 백업 실패(무시): %r" % e)
        write_atomic(p, data)
    log("게임 실행 설정에 한글패치를 연결했어요. 스팀은 그대로 켜 둬도 돼요.")
    return {"mode": "config", "status": "changed" if data != raw else "unchanged",
            "file": str(p), "line": agent, "restarted": False, "manual": False}


def restore_packr(game, meta, log):
    """설정이 그대로면 바이트 단위 복원, 바뀌었으면 우리 JVM 옵션만 제거."""
    rec = meta.get("packr") or {}
    if not rec:
        return {"status": "absent", "mode": "config"}
    p = Path(game) / "config.json"
    raw, d = read_packr(game)   # 읽지 못하면 jar를 지우기 전에 중단한다.
    if sha256_bytes(raw) == rec.get("installed_sha256"):
        try:
            data = base64.b64decode(rec["before_b64"], validate=True)
            if sha256_bytes(data) != rec.get("before_sha256"):
                raise ValueError("backup hash mismatch")
            json.loads(data.decode("utf-8-sig"))
        except (KeyError, ValueError, UnicodeError) as e:
            raise UserError("설치 전 실행 설정 기록이 손상돼 있어요. 한글패치 파일은 지우지 않았어요.") from e
    else:
        args = d.get("vmArgs", [])
        remaining = [v for v in args if not PACKR_AGENT_RE.fullmatch(v)]
        if remaining == args:
            log("게임 실행 설정에는 한글패치 연결이 없었어요. 현재 설정을 유지했어요.")
            return {"status": "absent", "mode": "config"}
        # 첫 설치 전부터 있던 한패 JVM 옵션은 보존한다. 그때는 관련 jar도 지우면 안 된다.
        before = json.loads(base64.b64decode(rec["before_b64"]).decode("utf-8-sig"))
        remaining += [v for v in before.get("vmArgs", []) if PACKR_AGENT_RE.fullmatch(v)]
        d["vmArgs"] = remaining
        data = packr_bytes(raw, d)
    restored = json.loads(data.decode("utf-8-sig"))
    if any(PACKR_AGENT_RE.fullmatch(v) for v in restored.get("vmArgs", [])):
        raise UserError("설치 전부터 한글패치 실행 설정이 있었어요.\n기존 설정을 확인하기 전에는 관련 파일을 지울 수 없어요.")
    if data != raw:
        write_atomic(p, data)
    # 눈으로 확인·수동 복구용 .bak 은 되돌린 뒤 치운다(게임 폴더에 군더더기를 남기지 않는다).
    bak = Path(game) / PACKR_BAK
    try:
        if bak.is_file():
            bak.unlink()
    except OSError as e:
        file_log("config.json 백업 삭제 실패(무시): %r" % e)
    log("게임 실행 설정을 설치 전으로 되돌렸어요.")
    return {"status": "changed" if data != raw else "unchanged", "mode": "config", "restarted": False}


# ================================================================ 스팀 시작 옵션 (기존 방식 호환)

class SteamStep:
    """스팀 끄기 → 파일 고치기 → 스팀 켜기 한 묶음. 결과를 result 에 적는다.

    consent: 스팀이 켜져 있을 때 꺼도 되는가(사람 동의). None 이면 묻지 않은 것(=거절로 본다).
    """

    def __init__(self, log, consent=False):
        self.log = log
        self.consent = bool(consent)

    def _wait_closed(self) -> bool:
        deadline = time.monotonic() + STEAM_WAIT_SEC
        while time.monotonic() < deadline:
            if not SYSTEM.steam_running():
                return True
            SYSTEM.sleep(1.0)
        return not SYSTEM.steam_running()

    def run(self, edit_fn) -> dict:
        """edit_fn(path) -> (바꿨나, 어떻게). → {"status": ..., "how": ..., "file": ..., "restarted": bool}"""
        acc = steam_account()
        path = localconfig_path(acc)
        out = {"status": "skipped", "how": "", "file": str(path) if path else None, "restarted": False,
               "account": acc, "reason": ""}
        if path is None or not path.is_file():
            out["reason"] = "no-account" if acc is None else "no-file"
            self.log("  [!] 스팀 계정 설정 파일을 찾지 못해 시작 옵션은 직접 넣어야 해요.")
            return out
        exe = steam_exe()
        was_running = SYSTEM.steam_running()
        if was_running:
            if not self.consent:
                out["reason"] = "refused"
                self.log("스팀이 켜져 있어서 시작 옵션은 넣지 않았어요. (마지막 화면의 한 줄을 직접 넣어 주세요)")
                return out
            if exe is None or not exe.is_file():
                out["reason"] = "no-steam-exe"
                self.log("  [!] steam.exe 를 찾지 못해 스팀을 끌 수 없었어요.")
                return out
            self.log("스팀을 잠깐 끄는 중이에요...")
            try:
                SYSTEM.steam_shutdown(exe)
            except OSError as e:
                out["reason"] = "shutdown-failed"
                self.log("  [!] 스팀을 끄지 못했어요: %s" % e)
                return out
            if not self._wait_closed():
                out["reason"] = "timeout"
                self.log("  [!] 스팀이 1분 안에 꺼지지 않았어요. 시작 옵션은 직접 넣어 주세요.")
                return out
            self.log("스팀이 꺼졌어요.")
        try:
            changed, how = edit_fn(path)
            out["how"] = how
            out["status"] = "changed" if changed else "unchanged"
        except (OSError, ValueError) as e:
            out["status"] = "failed"
            out["reason"] = "edit-failed: %s" % e
            file_log("시작 옵션 편집 실패: %s" % traceback.format_exc())
            self.log("  [!] 스팀 설정 파일을 고치지 못했어요: %s" % e)
        if was_running and exe is not None:
            try:
                SYSTEM.steam_start(exe)
                out["restarted"] = True
                self.log("스팀을 다시 켰어요.")
            except OSError as e:
                self.log("  [!] 스팀을 다시 켜지 못했어요. 직접 켜 주세요. (%s)" % e)
        return out


def backup_localconfig(path: Path) -> Path:
    bak = path.with_name(path.name + ".wildermyth-ko.bak")
    if not bak.exists():
        shutil.copy2(str(path), str(bak))
    return bak


def add_launch_option(path: Path, log):
    raw = path.read_bytes()
    new, how = vdf_set_launch_options(raw, VDF_PATH, "LaunchOptions", LAUNCH_LINE)
    if new is None:
        log("스팀 시작 옵션에는 이미 들어 있어요.")
        return False, how
    backup_localconfig(path)
    write_atomic(path, new)
    if how == "appended":
        log("스팀 시작 옵션에 한 줄을 덧붙였어요. (원래 적힌 것은 그대로)")
    else:
        log("스팀 시작 옵션에 한 줄을 넣었어요.")
    return True, how


def remove_launch_option(path: Path, how_added: str, log):
    raw = path.read_bytes()
    new, how = vdf_remove_launch_options(raw, VDF_PATH, "LaunchOptions", how_added or "")
    if new is None:
        log("스팀 시작 옵션에는 우리 줄이 없었어요.")
        return False, how
    backup_localconfig(path)
    write_atomic(path, new)
    log("스팀 시작 옵션에서 한글패치 줄을 뺐어요. (다른 글은 그대로)")
    return True, how


def launch_option_now():
    """지금 스팀 설정의 시작 옵션 값 — 읽기만. (값, 우리 줄이 있나, 파일 경로)"""
    p = localconfig_path()
    if p is None or not p.is_file():
        return None, False, p
    raw = read_or_none(p)
    val = vdf_get_launch_options(raw, VDF_PATH, "LaunchOptions") if raw is not None else None
    return val, bool(val and LAUNCH_RE.search(val)), p


# ================================================================ 설치

def ensure_parent_dirs(game: Path, rel: str, created: list):
    cur = Path(game)
    for part in Path(rel).parent.parts:
        cur = cur / part
        if not cur.exists():
            cur.mkdir()
            created.append(cur.relative_to(game).as_posix())
        elif not cur.is_dir():
            raise UserError("게임 폴더에 폴더 대신 같은 이름의 파일이 있어요:\n%s" % cur)


def scan_files(game: Path, payload: Payload, ours: set, adopt_identical=False) -> dict:
    """무엇을 넣고 무엇을 건너뛸지 — 아무것도 바꾸지 않는다.

    → {"add": [...], "update": [...], "same": [...], "skip": [...], "adopt": [...], "bytes": n}
    add    없는 파일 → 넣는다
    update 우리가 전에 넣은 파일인데 내용이 다름 → 갈아 끼운다
    same   우리가 전에 넣은 파일이고 내용 같음 → 그대로
    skip   우리 것이 아닌데 이미 있음 → 절대 덮지 않고 보고
    adopt  우리 목록에 없지만 우리 것 → 우리 것으로 받아들인다(내용이 같으면 쓰지 않고, 다르면 update 에도 넣어 갈아 끼운다).
           우리 것 = 우리 이름 자리(is_our_name — 예전 손 설치·기록 잃음), 또는 --adopt-identical 에서 내용이 똑같은 것
    takeover  adopt 중 내용이 달라 갈아 끼우는 것(보고용)
    같은 파일인지는 크기 + CRC32 로 가른다 — zip 에 적힌 값이라 풀지 않고, 2천여 개를 sha256 으로 두 번 읽던
    것(약 120MB)보다 훨씬 빠르다(2026-10-15 주인: 준비 화면으로 넘어갈 때 멈칫).
    """
    out = {"add": [], "update": [], "same": [], "skip": [], "adopt": [], "takeover": [], "bytes": 0}
    for rel in payload.names:
        dst = game / rel
        try:
            exists = dst.exists() or is_link(dst)
        except OSError:
            exists = True
        if not exists:
            out["add"].append(rel)
            out["bytes"] += payload.size(rel)
            continue
        if not dst.is_file() or is_link(dst):
            out["skip"].append(rel)
            continue
        mine = rel.lower() in ours
        try:
            same = dst.stat().st_size == payload.size(rel) and crc32_file(dst) == payload.crc32(rel)
        except OSError:
            same = False
        if mine:
            if same:
                out["same"].append(rel)
            else:
                out["update"].append(rel)
                out["bytes"] += payload.size(rel)
        elif is_our_name(rel):
            out["adopt"].append(rel)
            if not same:
                out["takeover"].append(rel)
                out["update"].append(rel)
                out["bytes"] += payload.size(rel)
        elif adopt_identical and same:
            out["adopt"].append(rel)
        else:
            out["skip"].append(rel)
    return out


def copy_entry(payload: Payload, rel: str, dst: Path):
    tmp = dst.with_name(dst.name + ".hps-new")
    try:
        with payload.open(rel) as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out, 1 << 20)
        _retry(lambda: os.replace(tmp, dst))
    finally:
        if tmp.exists():
            tmp.unlink()


def plan(game, opts=None) -> dict:
    """설치하면 무엇을 할지 — 아무것도 바꾸지 않는다(준비 화면·--dry-run)."""
    opts = opts or {}
    game = Path(game)
    st = load_state(game)
    ours = {f.lower() for f in (st["files"] if st else [])}
    pay = Payload(payload_path(opts.get("payload")))
    try:
        files = scan_files(game, pay, ours, bool(opts.get("adopt_identical")))
    finally:
        pay.close()
    existed, loc, _ = read_locale(game)
    val, have, lc = launch_option_now()
    acc = steam_account()
    mode = opts.get("activation") or DEFAULT_ACTIVATION
    launch = {"mode": mode, "steam_running": SYSTEM.steam_running()}
    if mode in ("config", "both"):
        _raw, config = read_packr(game)
        launch["config"] = {"line": packr_agent_arg(game), "file": str(game / "config.json"),
                            "already": any(PACKR_AGENT_RE.fullmatch(v) for v in config.get("vmArgs", []))}
    if mode in ("steam", "both"):
        launch["steam"] = {"line": LAUNCH_LINE, "now": val, "already": have, "file": str(lc) if lc else None,
                           "account": acc["accountid"] if acc else None, "account_how": acc["how"] if acc else None,
                           "steam_exe": str(steam_exe() or "")}
    return {
        "game": str(game),
        "installed": st is not None,
        "state_version": (st or {}).get("meta", {}).get("version"),
        "payload": {"path": str(pay.path), "count": len(pay.names)},
        "files": {k: (len(v) if isinstance(v, list) else v) for k, v in files.items()},
        "skip_list": files["skip"][:50],
        "locale": {"file_exists": existed, "now": loc, "will_set": loc != "ko"},
        "launch": launch,
        "writable": can_write(game),
        "running": running_game(),
    }


def install(game, opts=None, log=print, progress=None) -> dict:
    """설치. 파일 넣기 도중 실패하면 이번에 새로 넣은 파일을 되돌리고 예외를 올린다."""
    opts = opts or {}
    game = Path(game)
    if not is_game_dir(game):
        raise UserError("이 폴더에는 와일더미스가 없어요.\n(wildermyth.exe 를 찾지 못했어요)\n%s" % game)
    man = load_manifest()
    pay = Payload(payload_path(opts.get("payload")))
    try:
        if running_game():
            raise UserError(RUNNING_MSG)
        if not can_write(game):
            raise UserError(NEED_ADMIN_MSG, kind="admin")
        mode = opts.get("activation") or DEFAULT_ACTIVATION
        if mode in ("config", "both"):
            read_packr(game)   # 파일 복사 전에 config.json 이 정상인지 확인한다(①을 못 할 설정이면 아예 멈춘다).
        file_log("=== 설치 시작 game=%s version=%s opts=%s" % (game, man.get("version"), {k: v for k, v in opts.items() if k != "consent"}))
        prev = load_state(game)
        meta = dict(prev["meta"]) if prev else {}
        ours = {f.lower() for f in (prev["files"] if prev else [])}
        files = scan_files(game, pay, ours, bool(opts.get("adopt_identical")))
        placed = list(prev["files"]) if prev else []
        placed_l = {f.lower() for f in placed}
        new_files, created_dirs = [], list(meta.get("dirs") or [])
        result = {"ok": False, "game": str(game)}
        if files["skip"]:
            log("이미 있는 파일 %d개는 건드리지 않았어요. (게임 쪽 파일이라 덮지 않아요)" % len(files["skip"]))
            for rel in files["skip"][:20]:
                file_log("  건너뜀(이미 있음): %s" % rel)
        if files["adopt"]:
            log("예전에 넣은 한글 파일 %d개를 이어받았어요.%s" % (
                len(files["adopt"]), (" (그중 %d개는 새 것으로 바꿔요)" % len(files["takeover"])) if files["takeover"] else ""))
            for rel in files["takeover"][:20]:
                file_log("  이어받아 바꿈: %s" % rel)
            for rel in files["adopt"]:
                if rel.lower() not in placed_l:
                    placed.append(rel); placed_l.add(rel.lower())
        todo = files["add"] + files["update"]
        total = max(1, files["bytes"])
        done, last = 0, -1
        try:
            if todo:
                log("한글 파일과 글꼴을 넣는 중이에요... (%d개)" % len(todo))
            for rel in todo:
                dst = game / rel
                ensure_parent_dirs(game, rel, created_dirs)
                copy_entry(pay, rel, dst)
                if rel in files["add"]:
                    new_files.append(rel)
                if rel.lower() not in placed_l:
                    placed.append(rel); placed_l.add(rel.lower())
                done += pay.size(rel)
                pct = done * 100 // total
                if progress and pct != last:
                    last = pct
                    progress(done / total)
        except BaseException as e:
            file_log("파일 넣기 실패 — 되돌림: %r\n%s" % (e, traceback.format_exc()))
            n = 0
            for rel in reversed(new_files):
                try:
                    (game / rel).unlink(); n += 1
                except OSError:
                    pass
            for rel in sorted(set(created_dirs) - set(meta.get("dirs") or []), key=lambda r: r.count("/"), reverse=True):
                try:
                    (game / rel).rmdir()
                except OSError:
                    pass
            try:
                e.hps_rolled_back = n
            except Exception:
                pass
            if isinstance(e, PermissionError):
                raise UserError("게임 폴더에 파일을 넣지 못했어요.\n게임이 켜져 있으면 끄고, 아니면 관리자 권한으로 다시 열어 주세요.", kind="admin") from e
            raise
        if progress:
            progress(None)
        if files["add"]:
            log("한글 파일과 글꼴 %d개를 넣었어요." % len(files["add"]))
        if files["update"]:
            log("지난번에 넣은 파일 %d개를 새 것으로 바꿨어요." % len(files["update"]))
        if (files["same"] or files["adopt"]) and not files["add"] and not files["update"]:
            log("한글 파일은 이미 최신이에요. (%d개)" % (len(files["same"]) + len(files["adopt"])))
        result["files"] = {k: len(v) for k, v in files.items() if isinstance(v, list)}

        # 기록은 파일 넣기 직후에 한 번 남긴다 — 뒤 단계가 실패해도 넣은 파일을 지울 수 있게.
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        meta.update({"schema": SCHEMA, "game": str(game), "version": man.get("version", ""),
                     "tr_round": man.get("tr_round"), "installed_at": now, "dirs": sorted(set(created_dirs))})
        meta.setdefault("first_installed_at", now)
        save_state(game, meta, placed)

        # 언어 ko — 첫 설치 전 값은 계속 보존한다.
        loc = set_locale_ko(game, log)
        if not (meta.get("locale") or {}).get("set"):
            meta["locale"] = loc
        result["locale"] = loc
        save_state(game, meta, placed)

        meta["activation"] = mode
        result["activation"] = mode
        # ① config.json — both·config 는 **늘** 한다(스팀을 안 켜도·사용자 손 없이도 바로 한글로 켜진다).
        if mode in ("config", "both"):
            jar = game / PACKR_JAR
            if (not jar.is_file() or is_link(jar)
                    or sha256_file(jar) != pay.sha256(PACKR_JAR)):
                raise UserError("한글패치 실행 파일이 묶음과 달라요. 실행 설정은 바꾸지 않았어요.")
            result["config"] = activate_packr(game, meta, lambda: save_state(game, meta, placed), log)

        # ② 스팀 시작 옵션 — both·steam 에서 **시도**. 거부·안 꺼짐·계정 없음이면 이 단계만 건너뛴다(①이 됐으니 게임은 이미 한글).
        if mode in ("steam", "both"):
            _val, have, lc = launch_option_now()
            if have:
                log("스팀 시작 옵션에는 이미 들어 있어요.")
                sres = {"status": "unchanged", "how": "already", "file": str(lc), "restarted": False,
                        "account": steam_account(), "reason": ""}
            else:
                step = SteamStep(log, consent=opts.get("consent", False))
                sres = step.run(lambda p: add_launch_option(p, log))
            prev_launch = meta.get("launch") or {}
            if sres["status"] == "changed":
                meta["launch"] = {"file": sres["file"], "how": sres["how"], "account": (sres["account"] or {}).get("accountid")}
            elif sres["status"] == "unchanged" and not prev_launch:
                # 이미 들어 있었다(사람이 손으로 넣었거나 지난 기록이 없음) — 뺄 때는 '덧붙임' 처럼 우리 토큰만 뺀다
                meta["launch"] = {"file": sres["file"], "how": "already", "account": (sres["account"] or {}).get("accountid")}
            result["launch"] = {"line": LAUNCH_LINE, "status": sres["status"], "how": sres["how"], "reason": sres["reason"],
                                "file": sres["file"], "restarted": sres["restarted"],
                                "manual": sres["status"] in ("skipped", "failed")}
            save_state(game, meta, placed)
    finally:
        pay.close()
    result.update({"ok": True, "version": man.get("version", ""), "state": str(state_path(game))})
    file_log("=== 설치 끝 %s" % json.dumps(result, ensure_ascii=False, default=str))
    return result


# ================================================================ 제거

def plan_uninstall(game) -> dict:
    game = Path(game)
    st = load_state(game)
    val, have, lc = launch_option_now()
    present = [f for f in (st["files"] if st else []) if (game / f).is_file()]
    return {"game": str(game), "state": st is not None, "files_listed": len(st["files"]) if st else 0,
            "files_present": len(present), "launch_now": val, "launch_has_ours": have,
            "launch_file": str(lc) if lc else None, "steam_running": SYSTEM.steam_running(),
            "locale": (st or {}).get("meta", {}).get("locale"), "running": running_game()}


def uninstall(game, opts=None, log=print) -> dict:
    """제거. 순서: 시작 옵션 → 파일 → 언어. 시작 옵션을 못 빼면(스팀 거절·안 꺼짐) 아무것도 지우지 않는다."""
    opts = opts or {}
    game = Path(game)
    if running_game():
        raise UserError(RUNNING_MSG)
    if not can_write(game):
        raise UserError(NEED_ADMIN_UNINSTALL_MSG, kind="admin")
    file_log("=== 제거 시작 game=%s" % game)
    st = load_state(game)
    meta = st["meta"] if st else {}
    out = {"ok": True, "game": str(game)}

    # 1. 시작 옵션 — 우리 문자열만. jar 를 지운 뒤 이 줄이 남으면 게임이 안 켜지므로 **먼저**, 못 빼면 멈춘다.
    val, have, lc = launch_option_now()
    if have:
        how_added = (meta.get("launch") or {}).get("how") or ""
        step = SteamStep(log, consent=opts.get("consent", False))
        sres = step.run(lambda p: remove_launch_option(p, how_added, log))
        out["launch"] = sres
        if sres["status"] in ("skipped", "failed"):
            if sres["reason"] == "refused":
                raise UserError(STEAM_REFUSED_UNINSTALL_MSG, kind="steam")
            if sres["reason"] == "timeout":
                raise UserError(STEAM_TIMEOUT_UNINSTALL_MSG, kind="steam")
            raise UserError("스팀 설정에서 한글패치 줄을 빼지 못했어요.\n%s\n\n"
                            "스팀 속성 → 시작 옵션 칸에서 아래 글을 지운 뒤 다시 [한글패치 지우기]를 눌러 주세요.\n%s"
                            % (sres["reason"], LAUNCH_LINE), kind="steam")
    else:
        out["launch"] = {"status": "absent"}
        if lc is None and not meta.get("packr"):
            log("스팀 계정 설정 파일을 찾지 못했어요. 시작 옵션 칸에 한글패치 줄이 있으면 직접 지워 주세요.")

    if meta.get("packr"):
        out["config"] = restore_packr(game, meta, log)

    if st is None:
        log("지울 파일 목록(%s)이 없어서 파일은 지우지 못했어요." % STATE_FILE)
        out["files"] = {"listed": 0, "removed": 0}
        return out

    # 2. 파일 — 목록대로만. 실행 중에 생긴 우리 파일(wildermyth-ko.json·로그)도.
    removed, missing, failed = 0, 0, []
    for rel in sorted(st["files"], key=lambda r: r.count("/"), reverse=True):
        p = game / rel
        try:
            if p.is_file() and not is_link(p):
                _retry(lambda: p.unlink())
                removed += 1
            else:
                missing += 1
        except OSError as e:
            failed.append(rel)
            file_log("못 지움 %s: %r" % (rel, e))
    extra = 0
    for name in RUNTIME_FILES:
        p = game / name
        try:
            if p.is_file():
                p.unlink(); extra += 1
        except OSError as e:
            file_log("못 지움 %s: %r" % (name, e))
    logs = game / RUNTIME_LOG_DIR
    try:
        if logs.is_dir() and not is_link(logs):
            for f in logs.iterdir():
                if RUNTIME_LOG_RE.match(f.name) and f.is_file():
                    try:
                        f.unlink(); extra += 1
                    except OSError as e:
                        file_log("못 지움 %s: %r" % (f.name, e))
    except OSError:
        pass
    # 우리가 만든 폴더 — 비어 있을 때만, 깊은 것부터
    dirs = set(meta.get("dirs") or []) | set(OUR_DIRS)
    gone_dirs = 0
    for rel in sorted(dirs, key=lambda r: r.count("/"), reverse=True):
        d = game / rel
        if is_link(d):
            continue
        try:
            d.rmdir(); gone_dirs += 1
        except OSError:
            pass
    log("한글 파일과 글꼴 %d개를 지웠어요.%s" % (removed, (" (이미 없던 것 %d개)" % missing) if missing else ""))
    if extra:
        log("게임을 켤 때 생긴 한글패치 파일 %d개도 지웠어요." % extra)
    if failed:
        log("  [!] %d개는 지우지 못했어요. 게임이 켜져 있으면 끄고 다시 해 주세요." % len(failed))
    out["files"] = {"listed": len(st["files"]), "removed": removed, "missing": missing, "failed": len(failed),
                    "runtime_removed": extra, "dirs_removed": gone_dirs}

    # 3. 언어
    out["locale"] = restore_locale(game, meta.get("locale") or {}, log)

    if failed:
        # 기록은 남겨 둔다 — 한 번 더 누르면 이어서 지운다
        out["ok"] = False
        raise UserError("파일 %d개를 지우지 못했어요.\n게임이 켜져 있으면 끄고, [한글패치 지우기]를 한 번 더 눌러 주세요." % len(failed))
    try:
        state_path(game).unlink()
    except OSError:
        pass
    file_log("=== 제거 끝 %s" % json.dumps(out, ensure_ascii=False, default=str))
    return out


def status() -> dict:
    games = []
    for g in find_games():
        p = Path(g["path"])
        st = load_state(p) or {}
        existed, loc, _ = read_locale(p)
        games.append({**g, "installed": bool(st), "state_version": st.get("meta", {}).get("version") if st else None,
                      "files_listed": len(st.get("files") or []) if st else 0, "locale": loc if existed else None})
    val, have, lc = launch_option_now()
    acc = steam_account()
    pp = payload_path()
    return {"games": games, "running": running_game(), "steam_running": SYSTEM.steam_running(),
            "steam_root": str(steam_root() or ""), "account": acc, "launch": {"now": val, "has_ours": have, "file": str(lc) if lc else None},
            "manifest": load_manifest(), "payload": str(pp), "payload_exists": pp.exists(), "log": str(log_path()),
            "launch_line": LAUNCH_LINE}


def set_clipboard(text) -> bool:
    """윈도우 클립보드에 글자를 올린다. tkinter 의 clipboard_append 는 창을 닫으면 사라진다(bpo-40452)."""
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
        handle = k32.GlobalAlloc(0x0002, size)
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
            if not u32.SetClipboardData(13, handle):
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
#: 창 높이. C안 '직접 넣기' 끝 화면은 스팀 안내 이미지 + [복사] + 글이 함께 들어가 가장 길다 — 거기에 맞춰 690.
#: 화면이 이보다 작으면 fit_window 가 작업 영역에 맞춰 줄이고, 배너를 숨기거나 내용 칸을 스크롤한다(단추 줄은 늘 보인다).
WIN_H = 690
C_BG = "#f6f2e8"
C_PANEL = "#ffffff"
C_TEXT = "#2a2520"
C_MUTED = "#6e665b"
C_ACCENT = "#5b7a3a"
C_ACCENT_DARK = "#46602c"
C_LINE = "#dcd5c5"
C_WARN = "#a8381f"
C_OK = "#2f7d3a"


def relaunch_admin(game) -> bool:
    params = [] if FROZEN else [str(Path(__file__).resolve())]
    if game:
        params += ["--game", str(game)]
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, subprocess.list2cmdline(params), str(HERE), 1)
        return r > 32
    except Exception:
        return False


def _round_text(man):
    rnd = man.get("tr_round") or 0
    return "%d차 검수" % rnd if rnd else "초벌 번역"


class Wizard:
    def __init__(self, root, preset_game=None):
        self.root = root
        self.man = load_manifest()
        self.events = queue.Queue()
        self.busy = False
        self.planning = False
        self.screen = ""
        self.last_plan = None
        self.steam_consent = tk.BooleanVar(value=True)
        self.steps = ["intro", "game", "ready", "done"]
        self.games = find_games()
        self.choice = tk.StringVar(value="")
        g = normalize_game_dir(preset_game) if preset_game else None
        if g is not None and os.path.normcase(str(g)) not in [os.path.normcase(x["path"]) for x in self.games]:
            self.games.insert(0, {"path": str(g), "source": "직접 고른 폴더"})
        if g is not None:
            self.choice.set(str(g))
        elif self.games:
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
        st.map("Accent.TButton", background=[("disabled", "#b9c4a8"), ("active", C_ACCENT_DARK)],
               foreground=[("disabled", "#eef2e8")])
        st.configure("Horizontal.TProgressbar", background=C_ACCENT, troughcolor=C_LINE, bordercolor=C_LINE)

        self.banner_img = self.banner = None
        try:
            self.banner_img = tk.PhotoImage(master=root, file=str(BUNDLE / "banner.png"))
            self.banner = tk.Label(root, image=self.banner_img, bd=0, bg=C_BG); self.banner.pack(fill="x")
        except Exception:
            pass
        outer = self.outer = ttk.Frame(root, padding=(20, 14, 20, 12))
        outer.pack(fill="both", expand=True)
        self.head = ttk.Frame(outer); self.head.pack(fill="x"); self.head.columnconfigure(0, weight=1)
        ttk.Separator(outer).pack(fill="x", pady=(12, 0))
        self.foot = ttk.Frame(outer, padding=(0, 10, 0, 0)); self.foot.pack(side="bottom", fill="x")
        ttk.Separator(outer).pack(side="bottom", fill="x")
        # 내용은 스크롤되는 칸에 둔다. 단추 줄(foot)을 먼저 놓았으므로 화면이 낮아도 단추는 늘 보인다.
        self.bar = ttk.Scrollbar(outer, orient="vertical")
        self.view = tk.Canvas(outer, bg=C_BG, bd=0, highlightthickness=0, width=1, height=1, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.view.yview)
        self.view.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.view, padding=(0, 14, 0, 8))
        self.body_id = self.view.create_window(0, 0, anchor="nw", window=self.body)
        self.fit_job = None
        for w in (root, self.view, self.body):
            w.bind("<Configure>", self._refit, add="+")
        root.bind("<MouseWheel>", lambda e: self.bar.winfo_ismapped() and self.view.yview_scroll(-e.delta // 120, "units"))
        self.show_intro()
        root.after(80, self.poll)

    # ---------------------------------------------------------------- 부품
    def _refit(self, _event=None):
        if self.fit_job is None:
            self.fit_job = self.root.after_idle(self._fit_now)

    def _fit_now(self):
        """창 높이에 맞춘다 — 모자라면 배너를 숨기고, 그래도 모자라면 내용 칸에 스크롤 막대를 붙인다."""
        self.fit_job = None
        have = self.root.winfo_height()
        if have <= 1:
            return
        rest = self.outer.winfo_reqheight() - self.view.winfo_reqheight()   # 내용 칸을 뺀 나머지(제목·선·단추 줄)
        need = self.body.winfo_reqheight()
        if self.banner is not None:
            show = have >= rest + need + self.banner.winfo_reqheight()
            if show and not self.banner.winfo_manager():
                self.banner.pack(fill="x", before=self.outer)
            elif not show and self.banner.winfo_manager():
                self.banner.pack_forget()
            if show:
                have -= self.banner.winfo_reqheight()
        room = have - rest
        if need > room and not self.bar.winfo_manager():
            self.bar.pack(side="right", fill="y", before=self.view)
        elif need <= room and self.bar.winfo_manager():
            self.bar.pack_forget()
            self.view.yview_moveto(0)
        w, h = self.view.winfo_width(), max(need, self.view.winfo_height())
        self.view.itemconfigure(self.body_id, width=w, height=h)
        self.view.configure(scrollregion=(0, 0, w, h))

    def game(self):
        return Path(self.choice.get()) if self.choice.get() else None

    def clear(self, w):
        for c in w.winfo_children():
            c.destroy()

    def header(self, key, title, sub=""):
        self.screen = key
        self.view.yview_moveto(0)
        self._refit()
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

    def label(self, parent, text, pady=0, **kw):
        kw.setdefault("wraplength", WIN_W - 60)
        kw.setdefault("justify", "left")
        kw = {k: v for k, v in kw.items() if v is not None}
        lab = ttk.Label(parent, text=text, **kw)
        lab.pack(anchor="w", pady=pady)
        return lab

    def copy_row(self, parent, text, button="복사", pady=(8, 0)):
        row = ttk.Frame(parent); row.pack(fill="x", pady=pady)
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

    def _steam_guide(self, parent, pady=(10, 0)):
        """스팀 '시작 옵션' 넣는 법 안내 이미지를 붙인다(build_installer 가 만든 steam_guide.png).
        PhotoImage 는 참조가 사라지면 그림이 날아가므로 self 에 담아 둔다. 없으면 조용히 건너뛴다(글 안내만)."""
        try:
            self.guide_img = tk.PhotoImage(master=self.root, file=str(BUNDLE / "steam_guide.png"))
            tk.Label(parent, image=self.guide_img, bd=0, bg=C_BG).pack(anchor="w", pady=pady)
            return True
        except Exception:
            return False

    def _on_choice(self):
        if self.screen == "game":
            self._game_buttons()

    # ---------------------------------------------------------------- 1단계
    def show_intro(self):
        m = self.man
        self.header("intro", APP_TITLE, "아래 내용을 보고 [다음]을 눌러 주세요.")
        self.clear(self.body)
        grid = ttk.Frame(self.body); grid.pack(fill="x"); grid.columnconfigure(1, weight=1)
        rows = [("게임", GAME),
                ("번역 상태", _round_text(m)),
                ("배포 번호", m.get("version") or "기록 없음"),
                ("만든 곳", "한글패치 스튜디오 (hangulpatchstudio.com)")]
        for i, (k, v) in enumerate(rows):
            ttk.Label(grid, text=k, foreground=C_MUTED, font=self.f_small).grid(row=i, column=0, sticky="w", pady=3, padx=(0, 16))
            ttk.Label(grid, text=v, font=self.f_bold if i == 0 else self.f_body).grid(row=i, column=1, sticky="w", pady=3)
        ttk.Separator(self.body).pack(fill="x", pady=14)
        self.label(self.body, "게임 속 글자와 이야기를 한글로 바꿔요.\n"
                              "한글 파일과 글꼴을 넣고, 실행 설정과 게임 언어를 자동으로 맞춰요.")
        left = None
        g = self.game()
        if is_installed(g):
            st = load_state(g) or {}
            now_ver = st.get("meta", {}).get("version") or ""
            new_ver = m.get("version") or ""
            if now_ver:
                txt = "지금 들어 있는 한글패치: %s\n[다음]을 누르면 위 배포 번호(%s)로 바꿔 넣어요." % (now_ver, new_ver)
            else:
                txt = "이 게임에는 한글패치가 이미 들어 있어요.\n[다음]을 누르면 위 배포 번호(%s)로 바꿔 넣어요." % new_ver
            self.label(self.body, txt, foreground=C_ACCENT_DARK, pady=(10, 0))
            left = ("한글패치 지우기", self.ask_uninstall)
        payload_ok = payload_path().exists()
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
            self.label(self.body, "[폴더 고르기]를 눌러 wildermyth.exe 가 들어 있는 폴더를 골라 주세요.",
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
        row = ttk.Frame(self.body); row.pack(fill="x", pady=(14, 0))
        ttk.Button(row, text="폴더 고르기" if not self.games else "다른 폴더 고르기", command=self.pick_folder).pack(side="left")
        self._game_buttons()

    def _game_buttons(self):
        g = self.game()
        left = ("한글패치 지우기", self.ask_uninstall) if is_installed(g) else None
        self.buttons([("< 이전", self.show_intro, False), ("다음 >", self.show_ready if g else None, True)], left=left)

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root, title="wildermyth.exe 가 있는 폴더를 골라 주세요", mustexist=True)
        if not d:
            return
        g = normalize_game_dir(d)
        if g is None:
            messagebox.showwarning(APP_TITLE, "그 폴더에는 wildermyth.exe 가 없어요.\n게임이 설치된 폴더를 골라 주세요.")
            return
        if os.path.normcase(str(g)) not in [os.path.normcase(x["path"]) for x in self.games]:
            self.games.append({"path": str(g), "source": "직접 고른 폴더"})
        self.choice.set(str(g))
        self.show_game()

    # ---------------------------------------------------------------- 3단계
    def show_ready(self):
        """게임 폴더 살피기(plan)는 작업 스레드에서 — 화면 스레드에서 돌리면 그동안 창이 굳는다(2026-10-15 주인: 멈칫)."""
        if self.planning or self.busy:
            return
        self.planning = True
        g = self.game()
        self.show_progress("게임 폴더를 살펴보는 중이에요", "잠깐만 기다려 주세요.")

        def work():
            try:
                self.events.put(("plan", True, plan(g)))
            except UserError as e:
                self.events.put(("plan", False, ("warn", str(e))))
            except Exception as e:
                file_log("준비 화면 실패: %s" % traceback.format_exc())
                self.events.put(("plan", False, ("error", "게임 폴더를 살펴보다 문제가 생겼어요.\n%s" % e)))
        threading.Thread(target=work, daemon=True).start()

    def _plan_done(self, ok, val):
        self.planning = False
        if not ok:
            self.show_game()
            (messagebox.showwarning if val[0] == "warn" else messagebox.showerror)(APP_TITLE, val[1])
            return
        self.render_ready(val)

    def render_ready(self, p):
        self.last_plan = p
        self.header("ready", "설치 준비가 됐어요", "[설치]를 누르면 아래 일을 해요.")
        self.clear(self.body)
        f = p["files"]
        n_new = f["add"] + f["update"]
        mb = max(1, round(f["bytes"] / 1_000_000)) if f["bytes"] else 0
        if (p["installed"] or f["adopt"]) and not f["add"] and not f["update"]:
            self.label(self.body, "· 한글 파일과 글꼴은 이미 최신이에요. (%d개)" % (f["same"] + f["adopt"]))
        elif p["installed"] or f["adopt"]:
            self.label(self.body, "· 바뀐 한글 파일 %d개를 새로 넣어요. (약 %dMB)" % (n_new, mb))
        else:
            self.label(self.body, "· 한글 파일과 글꼴 %d개를 게임 폴더에 넣어요. (약 %dMB)" % (n_new, mb))
        if f["adopt"]:
            self.label(self.body, "  예전에 넣은 한글 파일 %d개는 이어받아요." % f["adopt"],
                       foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        if f["skip"]:
            self.label(self.body, "  이미 있는 파일 %d개는 건드리지 않아요." % f["skip"], foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        if p["locale"]["will_set"]:
            self.label(self.body, "· 게임 언어를 한국어로 맞춰요.", pady=(6, 0))
        else:
            self.label(self.body, "· 게임 언어는 이미 한국어예요.", pady=(6, 0))
        la = p["launch"]
        mode = la.get("mode")
        show_consent = False
        if mode in ("config", "both"):
            self.label(self.body, "· 설치하면 바로 한글로 켜져요. (게임 실행 설정에 한글패치를 연결해요. 스팀은 켜 둬도 돼요)", pady=(6, 0))
        if mode in ("steam", "both"):
            steam = la.get("steam") or {}
            if steam.get("already"):
                self.label(self.body, "· 스팀 시작 옵션에는 한글패치를 더 단단히 켜는 한 줄이 이미 들어 있어요.", pady=(6, 0))
            elif steam.get("file") is None:
                self.label(self.body, "· 스팀 계정을 못 찾았어요. 설치가 끝나면 더 단단히 켜는 한 줄을 직접 넣는 법을 알려 드려요.", pady=(6, 0))
            else:
                self.label(self.body, "· 스팀 시작 옵션에도 한 줄을 넣어 둬요. 그래야 무결성 검사·업데이트 뒤에도 한글이 유지돼요.", pady=(6, 0))
                show_consent = steam.get("file") and la.get("steam_running")
        if show_consent:
            ttk.Checkbutton(self.body, variable=self.steam_consent, text="스팀을 잠깐 끄고 다시 켜기 (권장)").pack(anchor="w", pady=(12, 0))
            self.label(self.body, "스팀이 켜져 있으면 그 설정을 저장할 수 없어요. 설치 마법사가 스팀을 끄고 넣은 뒤 다시 켜요.\n"
                                  "끄지 않아도 설치하면 지금 바로 한글로 켜져요 — 그 한 줄은 나중에 직접 넣어도 돼요.",
                       foreground=C_MUTED, font=self.f_small, padding=(22, 0, 0, 0))
        ok = True
        if not p["writable"]:
            ok = False
            self.label(self.body, "이 폴더에 파일을 넣으려면 관리자 권한이 필요해요.", foreground=C_WARN, font=self.f_bold, pady=(12, 0))
            ttk.Button(self.body, text="관리자 권한으로 다시 열기", command=self.elevate).pack(anchor="w", pady=(6, 0))
        self.buttons([("< 이전", self.show_game, False), ("설치", self.start_install if ok else None, True)])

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

    def _consent(self, msg) -> bool:
        """스팀이 켜져 있으면 끄고 다시 켜도 되는지. 준비 화면에서 이미 골랐으면 그 값, 아니면 묻는다."""
        if not SYSTEM.steam_running():
            return True
        la = (self.last_plan or {}).get("launch") or {}
        steam = la.get("steam") or {}
        if la.get("steam_running") and not steam.get("already") and steam.get("file"):
            return bool(self.steam_consent.get())
        return messagebox.askyesno(APP_TITLE, msg)

    def start_install(self):
        if self.busy:
            return
        if running_game():
            messagebox.showwarning(APP_TITLE, RUNNING_MSG)
            return
        consent = self._consent(STEAM_ASK_MSG) if DEFAULT_ACTIVATION in ("steam", "both") else False
        self.busy = True
        game = self.game()
        opts = {"consent": consent}
        self.show_progress("설치하는 중이에요")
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
        if not messagebox.askyesno(APP_TITLE, "한글패치를 지우고 설치 전처럼 되돌릴까요?\n(넣었던 파일·게임 언어·스팀 시작 옵션을 되돌려요)"):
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
        consent = True
        _val, have, _lc = launch_option_now()
        if have and SYSTEM.steam_running():
            consent = messagebox.askyesno(APP_TITLE, STEAM_ASK_UNINSTALL_MSG)
            if not consent:
                messagebox.showinfo(APP_TITLE, STEAM_REFUSED_UNINSTALL_MSG)
                return
        self.busy = True
        self.show_progress("한글패치를 지우는 중이에요")
        log = make_log(lambda s: self.events.put(("log", s)))

        def work():
            try:
                res = uninstall(g, {"consent": consent}, log=log)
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
                elif ev[0] == "plan":
                    self._plan_done(ev[1], ev[2])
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
            if res.get("kind") == "admin":
                ttk.Button(self.body, text="관리자 권한으로 다시 열기", command=self.elevate).pack(anchor="w", pady=(10, 0))
            tail = "문제가 계속되면 사이트의 버그 제보에 이 화면을 올려 주세요."
            if res.get("rolled_back"):
                tail = "이번에 넣은 파일은 모두 되돌려 뒀어요.\n" + tail
            self.label(self.body, tail, foreground=C_MUTED, font=self.f_small, pady=(12, 0))
            self.buttons([("< 처음으로", self.show_intro, False), ("닫기", self.root.destroy, True)], left=("기록 보기", self.open_log))
            return
        f = res.get("files") or {}
        cfg = res.get("config") or {}
        la = res.get("launch") or {}
        loc = res.get("locale") or {}
        config_on = cfg.get("status") in ("changed", "unchanged")
        steam_manual = bool(la.get("manual"))
        steam_on = (not steam_manual) and la.get("status") in ("changed", "unchanged")
        self.header("done", "마지막으로 한 가지만 하면 더 단단해요" if steam_manual else "설치가 끝났어요")
        self.clear(self.body)
        n_put = f.get("add", 0) + f.get("update", 0)
        parts = []
        if n_put:
            parts.append("한글 파일·글꼴 %d개" % n_put)
        elif f:
            parts.append("한글 파일·글꼴(이미 최신)")
        if loc.get("set"):
            parts.append("게임 언어(한국어)")
        if config_on:
            parts.append("게임 실행 설정")
        if parts:
            self.label(self.body, "· " + " · ".join(parts) + _eul_reul(parts[-1]) + " 맞췄어요.")
        if loc and not loc.get("set"):
            self.label(self.body, "· 게임 언어는 맞추지 못했어요. 게임 옵션에서 '한국어'를 골라 주세요.", foreground=C_WARN, pady=(4, 0))
        if f.get("skip"):
            self.label(self.body, "  이미 있던 파일 %d개는 건드리지 않았어요." % f["skip"], foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        if steam_manual and config_on:
            # ①(config.json)이 됐으니 지금도 한글. ②(스팀 옵션)는 더 단단하게 하는 선택 — 이미지로 직접 넣는 법 안내.
            self.label(self.body, "지금도 스팀에서 [플레이]를 누르면 한글로 나와요.", font=self.f_bold, pady=(10, 0))
            self.label(self.body, "더 단단히 하려면 아래 한 줄을 스팀 시작 옵션에 넣어 두세요.\n"
                                  "(무결성 검사·게임 업데이트 뒤에도 한글이 유지돼요. 안 넣어도 지금은 한글로 나와요.)",
                       foreground=C_MUTED, font=self.f_small, pady=(2, 0))
            self._steam_guide(self.body)   # 그림 안에 넣는 자리·"이미 글이 있으면 한 칸 띄워 뒤에" 안내가 다 있다
            self.copy_row(self.body, LAUNCH_LINE)
            # (2026-10-15 그림 아래 같은 안내 한 줄을 더 두었다가 창 높이를 넘어 단추 줄에 가려졌다 — 그림이 같은 말을 한다)
        elif steam_manual:
            # 드문 경우: ①도 못 켰다(설정이 이상하거나 config 전용 모드 실패) — 한 줄을 꼭 넣어야 한다.
            self.label(self.body, "· 스팀 설정에 한글패치를 못 켰어요. 아래 한 줄을 스팀 시작 옵션에 넣어 주세요.", pady=(4, 0))
            self._steam_guide(self.body)
            self.copy_row(self.body, LAUNCH_LINE)
            self.label(self.body, "이 한 줄을 넣기 전에 게임을 켜면 글자가 ??? 로 보여요. 넣은 뒤 [플레이]를 누르면 한글로 나와요.",
                       font=self.f_bold, pady=(6, 0))
        else:
            if steam_on and la.get("status") == "changed":
                self.label(self.body, "· 스팀 시작 옵션에도 한 줄을 넣어 뒀어요.%s" % (" (스팀을 다시 켰어요.)" if la.get("restarted") else ""), pady=(4, 0))
                self.label(self.body, "  무결성 검사·업데이트 뒤에도 한글이 유지돼요.", foreground=C_MUTED, font=self.f_small, pady=(2, 0))
            elif steam_on:
                self.label(self.body, "· 스팀 시작 옵션에도 한글패치 줄이 들어 있어요. 무결성 검사·업데이트 뒤에도 유지돼요.", pady=(4, 0))
            self.label(self.body, "이제 스팀에서 [플레이]를 누르면 한글로 나와요.", font=self.f_bold, pady=(14, 0))
            self.label(self.body, "지우고 싶을 때는 이 마법사를 다시 열어 [한글패치 지우기]를 누르면 돼요.",
                       foreground=C_MUTED, font=self.f_small, pady=(10, 0))
        self.buttons([("닫기", self.root.destroy, True)])

    def show_removed(self, ok, msg, res):
        if ok:
            self.header("done", "한글패치를 지웠어요")
            self.clear(self.body)
            f = res.get("files") or {}
            self.label(self.body, "· 넣었던 한글 파일과 글꼴 %d개를 지웠어요." % f.get("removed", 0))
            if (res.get("config") or {}).get("status") in ("changed", "unchanged"):
                self.label(self.body, "· 게임 실행 설정을 설치 전으로 되돌렸어요.", pady=(4, 0))
            la = res.get("launch") or {}
            if la.get("status") == "changed":
                self.label(self.body, "· 스팀 설정에서 한글패치 줄을 뺐어요.%s" % (" (스팀을 다시 켰어요)" if la.get("restarted") else ""), pady=(4, 0))
            elif la.get("status") == "absent":
                self.label(self.body, "· 스팀 설정에는 한글패치 줄이 없었어요.", pady=(4, 0))
            loc = res.get("locale")
            if loc in ("restored", "deleted"):
                self.label(self.body, "· 게임 언어를 설치 전으로 되돌렸어요.", pady=(4, 0))
            elif loc == "kept":
                self.label(self.body, "· 게임 언어는 그 사이 바꾸신 대로 뒀어요.", pady=(4, 0))
            self.label(self.body, "이제 게임이 원래대로 켜져요.", font=self.f_bold, pady=(14, 0))
            self.buttons([("닫기", self.root.destroy, True)])
            return
        self.header("done", "지우지 못했어요")
        self.clear(self.body)
        self.label(self.body, msg, foreground=C_WARN)
        if res.get("kind") == "admin":
            ttk.Button(self.body, text="관리자 권한으로 다시 열기", command=self.elevate).pack(anchor="w", pady=(10, 0))
        elif res.get("kind") == "steam":
            self.copy_row(self.body, LAUNCH_LINE, pady=(10, 0))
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
    """작업 표시줄을 뺀 화면(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
    try:
        from ctypes import wintypes
        rc = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):
            return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def fit_window(root):
    """창을 작업 영역 안에 놓는다. 48·16 은 제목 표시줄과 테두리 몫이다."""
    left, top, aw, ah = workarea(root)
    w, h = max(1, min(WIN_W, aw - 16)), max(1, min(WIN_H, ah - 48))
    root.geometry("%dx%d+%d+%d" % (w, h, left + max(0, (aw - w) // 2 - 8), top + max(0, (ah - h - 48) // 3)))
    root.minsize(min(w, 520), min(h, 360))
    root.resizable(True, True)


def run_gui(preset_game=None):
    # DPI 인식은 켜지 않는다 — 창 폭(660)과 배너가 픽셀로 고정돼 있어, 켜면 150% 화면에서 글자만 커져 줄이 넘친다.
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
    global STEAM_ROOT_OVERRIDE, DEFAULT_ACTIVATION
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = _Parser(prog="Wildermyth_한글패치설치", description=APP_TITLE)
    act = ap.add_mutually_exclusive_group()
    act.add_argument("--install", action="store_true", help="설치")
    act.add_argument("--uninstall", action="store_true", help="제거(설치 전으로 되돌리기)")
    act.add_argument("--status", action="store_true", help="찾은 게임·설치 상태·스팀 시작 옵션만 보기")
    ap.add_argument("--yes", "-y", action="store_true", help="묻지 않고 바로 한다")
    ap.add_argument("--dry-run", action="store_true", help="무엇을 할지 보여 주기만 한다")
    ap.add_argument("--no-gui", action="store_true", help="창을 띄우지 않는다(동작이 없으면 --status 와 같다)")
    ap.add_argument("--game", help="게임 폴더(wildermyth.exe 가 있는 곳)")
    ap.add_argument("--steam-root", help="시험용: 레지스트리 대신 이 폴더를 스팀 설치 폴더로 본다(config/·userdata/)")
    ap.add_argument("--payload", help="한글패치 zip 또는 폴더 (기본: 이 프로그램 옆의 %s)" % PAYLOAD_ZIP)
    ap.add_argument("--activation", choices=("config", "steam"),
                    help="기본 config: 스팀을 끄지 않고 게임 실행 설정에 연결. steam: 기존 시작 옵션 방식")
    ap.add_argument("--no-steam-restart", action="store_true",
                    help="스팀이 켜져 있어도 끄지 않는다(설치: 시작 옵션 단계를 건너뜀 · 제거: 멈춤)")
    ap.add_argument("--adopt-identical", action="store_true",
                    help="지휘용: 목록에 없지만 내용이 똑같은 파일을 우리 것으로 받아들인다(손으로 넣어 둔 뒤 마법사로 잇기)")
    ap.add_argument("--json", action="store_true", help="마지막에 결과를 JSON 한 줄로 찍는다")
    cli_flags = ("--install", "--uninstall", "--status", "--dry-run", "--no-gui", "-h", "--help", "--json", "--yes", "-y")
    if any(a in cli_flags for a in argv):
        _setup_cli_output()
    a = ap.parse_args(argv)
    if a.activation:
        DEFAULT_ACTIVATION = a.activation
    if a.steam_root:
        STEAM_ROOT_OVERRIDE = a.steam_root
    if not (a.install or a.uninstall or a.status or a.dry_run or a.no_gui):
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
            result_path().write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf-8")
        except OSError:
            pass
        if a.json:
            say(json.dumps(res, ensure_ascii=False, default=str))
        return code

    if a.status or not (a.install or a.uninstall or a.dry_run):
        return finish(0, {"ok": True, "status": status()})
    if a.game:
        game = normalize_game_dir(a.game)
        if game is None:
            say("그 폴더에는 wildermyth.exe 가 없어요: %s" % a.game)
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
    opts = {"payload": a.payload, "consent": not a.no_steam_restart,
            "activation": DEFAULT_ACTIVATION, "adopt_identical": a.adopt_identical}
    try:
        if a.uninstall:
            pl = plan_uninstall(game)
            if a.dry_run or not a.yes:
                say(json.dumps(pl, ensure_ascii=False, indent=1, default=str))
                if not a.dry_run:
                    say("실제로 지우려면 --yes 를 붙여 주세요.")
                return finish(0 if a.dry_run else 2, {"ok": True, "dry_run": True, "plan": pl})
            res = uninstall(game, opts, log=log)
            say("다 지웠어요.")
            return finish(0, res)
        pl = plan(game, opts)
        if a.dry_run or not a.yes:
            say(json.dumps(pl, ensure_ascii=False, indent=1, default=str))
            if not a.dry_run:
                say("실제로 설치하려면 --yes 를 붙여 주세요.")
            return finish(0 if a.dry_run else 2, {"ok": True, "dry_run": True, "plan": pl})
        res = install(game, opts, log=log)
        if (res.get("launch") or {}).get("manual"):
            say("설치가 끝났어요. 스팀 시작 옵션에 이 한 줄을 붙여 넣은 뒤 [플레이]를 눌러 주세요: %s" % LAUNCH_LINE)
        else:
            say("설치가 끝났어요. 스팀에서 [플레이]를 누르면 한글로 나와요.")
        return finish(0, res)
    except UserError as e:
        say(str(e))
        return finish(1, {"ok": False, "error": str(e), "kind": e.kind, "game": str(game),
                          "rolled_back": getattr(e, "hps_rolled_back", None)})
    except Exception as e:
        file_log(traceback.format_exc())
        say("생각지 못한 문제: %r" % e)
        return finish(1, {"ok": False, "error": repr(e), "game": str(game), "rolled_back": getattr(e, "hps_rolled_back", None)})


if __name__ == "__main__":
    sys.exit(main())
