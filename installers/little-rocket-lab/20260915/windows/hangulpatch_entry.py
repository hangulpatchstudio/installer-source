"""한글패치 설치 마법사 — 배포물 폴더 안에서 실행한다.

## 왜 tkinter 인가

받는 사람 PC 에 무엇이 깔려 있는지 알 수 없다. tkinter 는 파이썬 표준
라이브러리라 따로 설치할 것이 없고, PyInstaller 로 exe 를 말아도 몇 MB 밖에
늘지 않는다. 같은 화면을 PySide6/Qt 로 만들면 exe 가 150MB 넘게 불어나는데,
한글패치 하나 받자고 그걸 내려받게 할 수는 없다.
보기 좋은 위젯보다 **어느 PC 에서나 일단 뜨는 것**이 이 프로그램의 요구사항이다.

## 왜 스레드 + 큐인가

패치 적용은 게임 번들을 통째로 읽고 다시 쓰는 작업이라 수 초에서 수십 초가
걸린다. 그걸 UI 스레드에서 그냥 돌리면 창이 하얗게 굳어 "죽은 프로그램"으로
보이고, 사람들은 그 시점에 창을 강제로 닫는다 — 게임 파일이 반쯤 덮인 채로.

그래서 적용은 워커 스레드에서 돌린다. 다만 **tkinter 위젯은 만든 스레드에서만
만져야 한다.** 다른 스레드에서 위젯을 건드리면 조용히 깨지거나 프로세스가
그대로 죽는다. 그래서 워커는 queue.Queue 에 메시지만 넣고, UI 스레드가
root.after(50, ...) 로 큐를 비우면서 화면을 갱신한다.

applier.apply_patch() 는 진행 상황을 print() 로 알리므로,
contextlib.redirect_stdout 으로 가로채 같은 큐에 흘려보낸다.
(redirect_stdout 은 sys.stdout 을 통째로 바꾸므로 적용이 도는 동안에는
 이 프로세스의 모든 print 가 로그 상자로 간다. 그 사이 UI 쪽은 print 를
 쓰지 않으니 문제가 없다.)

## 배포물 폴더를 어디서 찾는가

PyInstaller onefile exe 는 실행할 때마다 자기 내용물을 임시 폴더(sys._MEIPASS)에
풀고 거기서 코드를 돈다. __file__ 기준으로 manifest.json 을 찾으면 배포물 폴더가
아니라 그 임시 폴더를 보게 되어 "파일이 없다"며 죽는다. exe 일 때는 반드시
exe 파일이 놓인 자리를 봐야 한다 (_here 참고).

## 왜 화면이 두 갈래인가

적용 방식이 둘이고, 받는 사람이 해야 할 일이 서로 다르다.

- 파일 패치: 게임 번들을 다시 쓴다. 원본은 patch_backup 에 백업하고, 다 되면
  게임 옵션에서 언어를 골라야 한다.
- BepInEx 후킹: 게임 파일을 하나도 바꾸지 않는다. 대신 모드 로더와 플러그인을
  게임 폴더에 **추가**하고, 언어를 고를 필요 없이 그냥 실행하면 된다.
  대신 백신 경고라는 새 걱정거리가 생기므로 설치 전에 미리 알리고 동의를 받는다.

같은 화면에 두 안내를 다 적으면 어느 쪽 사람도 자기 얘기를 못 찾는다.
그래서 방식은 manifest 의 strategy 하나로 판단하고(bepinex_info),
안내 문구·단계 수·적용 로직을 통째로 갈라 놓았다.
"""

import contextlib
import io
import json
import os
import queue
import re
import shutil
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

#: 빌더가 게임 이름으로 갈아끼운다.
APP_NAME = "Little Rocket Lab"

# ---------------------------------------------------------------- 색
#
# **빌더가 게임마다 갈아끼운다.** 한때 사막 흙 톤과 공룡 실루엣 배너를 이 파일에
# 하드코딩했는데, 그건 Prehistoric Kingdom 한 게임의 컨셉이라 나머지 게임에서
# 전부 어긋났다. 그래서 색을 밖으로 빼고 스튜디오의 테마 탭에서 정하게 했다.
#
# 빈 dict 면 **중립** — 아래 기본값이 그대로 쓰이고 창은 OS 기본 모양으로 뜬다.
# 색을 안 고른 게임이 이상해 보이지 않아야 해서, 기본값 자체가 완성된 조합이다.
THEME = {"bg": "#F4EFE6", "panel": "#EBE6DE", "line": "#C7C2BA", "text": "#2B2620", "title": "#201C18", "muted": "#7F7A73", "accent": "#B06A2C", "accent_dim": "#CEA57F", "ok": "#3A8F51", "bad": "#B93A32"}
if not isinstance(THEME, dict):  # 치환 전 원본을 그냥 실행한 경우
    THEME = {}


def _c(key, fallback):
    v = THEME.get(key)
    return v if isinstance(v, str) and v.strip() else fallback


COLOR_OK = _c("ok", "#1a7f37")            # 성공 — 초록
COLOR_BAD = _c("bad", "#b3261e")          # 실패·경고 — 빨강
COLOR_MUTED = _c("muted", "#666666")      # 보조 설명
COLOR_ACCENT = _c("accent", "#0f5faa")    # 강조 문구
COLOR_ACCENT_DIM = _c("accent_dim", "#CCE0F5")   # 선택 영역 바탕

# tk.Text · tk.Entry 는 ttk 위젯이 아니라 테마가 안 먹어서 직접 칠해야 한다.
COLOR_PANEL = _c("panel", "#FFFFFF")      # 입력칸·로그 상자 바탕
COLOR_TEXT = _c("text", "#1A1A1A")        # 그 위의 글자
COLOR_LINE = _c("line", "#C4C4C4")        # 테두리
COLOR_BG = _c("bg", "")                   # 비어 있으면 창 배경을 건드리지 않는다
COLOR_TITLE = _c("title", COLOR_TEXT)

#: 배너 그림. 빌더가 잘라 넣은 PNG 가 옆에 있으면 창 위에 깔린다.
BANNER_FILE = "theme/banner.png"

#: 배너가 차지하는 높이. **그림을 읽은 뒤 그 그림의 실제 높이로 채운다**
#: (_make_banner). 여기에 숫자를 박아 두면 스튜디오에서 배너 높이를 바꿨을 때
#: 창만 그대로여서 그림이 위아래로 잘린다 — 실제로 116 이 박혀 있었다.
#: 그림이 없거나 못 읽으면 0 으로 남고, 그때는 창이 배너 없이 뜬다.
BANNER_H = 0

WIN_W, WIN_H = 660, 460


def _here():
    """배포물 폴더 — manifest.json / translations.json / fonts 가 있는 자리."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


HERE = _here()


def _clean_path(raw):
    """사람이 붙여넣은 경로를 다듬는다 (탐색기의 '경로로 복사'는 따옴표를 붙인다)."""
    return str(raw or "").strip().strip('"').strip("'").strip()


def _bepinex_zip_mb(here, bep):
    """동봉된 BepInEx 압축 파일 크기(MB, 문자열). 없으면 "?"."""
    try:
        n = (Path(here) / (bep.get("zip") or "")).stat().st_size
    except OSError:
        return "?"
    return "%.0f" % max(1.0, n / 1048576.0)


#: 약관 창을 넘겨 뒀을 때 남기는 말. 완료 화면이 이 말을 찾아 한 줄을 더 보여준다.
EULA_DONE = "게임 이용약관에 동의한 것으로 표시해 뒀어요"

#: 설치 전에 보여주는 안내. 게임 설정 파일을 손대는 일이라 말없이 하지 않는다.
EULA_NOTICE = (
    "게임을 처음 켜면 나오는 이용약관 창은 동의한 것으로 두고 건너뛸게요. "
    "그 창이 뜨면 한글패치를 켠 게임이 꺼지거든요."
)

#: 설정 파일에 그대로 박히는 값이라 쓸 수 있는 글자를 못박는다.
_EULA_TAG = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_EULA_NAME = re.compile(r"^[0-9A-Za-z_. -]+$")
_EULA_VALUE = re.compile(r"^[0-9A-Za-z_.+-]+$")


def eula_info(manifest):
    """첫 실행 이용약관 창을 미리 넘겨야 하는 게임이면 설정 묶음, 아니면 None.

    그 창이 뜬 상태에서 게임을 켜면, 한글패치(BepInEx)가 올라가 있을 때 게임이
    켜지다 말고 그대로 꺼지는 게임이 있다. 게임 쪽 코드가 그 화면에서 스택을 다
    써 버리는데, 로더가 올라가 있으면 여유가 모자라 넘치기 때문이다(ASKA 실측).
    그래서 설치할 때 '약관에 동의했다'는 표시를 미리 남겨 그 창을 건너뛴다.

    값은 전부 검사한다. 이 값들은 사용자의 설정 파일에 그대로 들어가는 데다,
    경로는 게임 폴더 밖을 가리키므로 잘못 들어오면 남의 파일을 망가뜨린다.
    """
    raw = (manifest or {}).get("eula")
    if not isinstance(raw, dict):
        return None
    rel = str(raw.get("file") or "").strip().replace("\\", "/").strip("/")
    tag = str(raw.get("entry") or "Bool").strip()
    name = str(raw.get("name") or "").strip()
    val = str(raw.get("value") or "False").strip()
    parts = [p for p in rel.split("/") if p]
    if not parts or not rel:
        return None
    # 상위로 올라가거나(..) 드라이브·UNC 로 빠져나가는 경로는 받지 않는다
    for p in parts:
        if p in (".", "..") or ":" in p:
            return None
    if not (_EULA_TAG.match(tag) and _EULA_NAME.match(name) and _EULA_VALUE.match(val)):
        return None
    return {"file": "/".join(parts), "entry": tag, "name": name, "value": val}


def unity_save_dir(game):
    """게임이 설정을 저장하는 자리. 못 찾으면 None.

    유니티는 `%USERPROFILE%\\AppData\\LocalLow\\<회사>\\<게임>` 에 쓰고, 그 두 이름은
    게임 폴더의 `*_Data/app.info` 첫 줄·둘째 줄에 그대로 적혀 있다. 폴더 이름에서
    지어내면 안 된다 — 설치 폴더 이름과 제품 이름이 다른 게임이 실제로 있다
    ("DIVE or DIE - Children of Rain" 의 제품 이름은 "Dive or Die").
    """
    game = Path(game)
    try:
        pool = [d for d in sorted(game.glob("*_Data")) if (d / "app.info").is_file()]
        # 런처를 따로 두는 게임은 *_Data 가 둘 이상이다. 실행 파일과 짝인 쪽이 본체다.
        paired = [
            game / (exe.stem + "_Data")
            for exe in sorted(game.glob("*.exe"))
            if (game / (exe.stem + "_Data") / "app.info").is_file()
        ]
    except OSError:
        return None
    info_dir = paired[0] if paired else (pool[0] if pool else None)
    if info_dir is None:
        return None
    try:
        raw = (info_dir / "app.info").read_bytes().decode("utf-8", "replace")
    except OSError:
        return None
    # BOM 은 공백이 아니라 strip() 으로 안 지워진다. 남겨두면 눈에 안 보이는 폴더가 생긴다.
    parts = [p.lstrip("\ufeff").strip() for p in raw.lstrip("\ufeff").splitlines()]
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return None
    home = os.environ.get("USERPROFILE") or str(Path.home())
    return Path(home) / "AppData" / "LocalLow" / parts[0] / parts[1]


#: 스팀덱·리눅스에서 약관 창을 대신 넘길 수 없을 때 하는 말.
EULA_LINUX = (
    "스팀덱·리눅스에서는 이용약관 창을 대신 넘겨 줄 수 없어요. "
    "실행 옵션을 넣기 전에 게임을 한 번 켜서 약관 창을 넘겨 주세요."
)


def _root_level(text, pos):
    """`pos` 자리가 루트 <Object> 바로 아래인가 (하위 객체 안이 아닌가)."""
    head = text[:pos]
    return head.count("<Object") - head.count("</Object") == 1


def accept_eula(game, info, log=print):
    """이용약관에 동의한 것으로 표시한다. 바꿨으면 그 파일 경로, 아니면 None.

    여기서 손대는 것은 게임 폴더가 아니라 **사용자가 만든 설정 파일**이다.
    그래서 규칙이 세 가지다.
      1. UTF-8 로 못 읽으면 손대지 않는다. 통째로 다시 쓰는 방식이라, 못 읽은
         글자를 물음표로 바꿔 저장하면 사용자의 다른 설정이 영영 깨진다.
      2. 고치기 전에 한 번 복사해 두고, 임시 파일에 다 쓴 뒤 os.replace 로
         갈아끼운다. 쓰는 도중에 꺼져도 반쪽짜리 파일이 남지 않는다.
      3. 설치가 이것 때문에 실패하지는 않는다 — 못 하면 알리고 그냥 넘어간다.

    읽고 쓸 때 newline="" 을 주는 것은 게임이 쓴 줄끝(CRLF)을 그대로 두기
    위해서다. 그냥 읽고 쓰면 파일 전체가 LF 로 바뀐다.
    """
    if _is_wine():
        # 스팀덱·리눅스에서는 이 설치기가 게임과 다른 Wine 프리픽스에서 돈다.
        # 여기서 쓰면 게임이 아니라 설치기 쪽 폴더에 쓰이고, 게임은 그대로 꺼진다.
        log("  [!] " + EULA_LINUX)
        return None
    root = unity_save_dir(game)
    if root is None:
        log("  [!] 게임이 설정을 저장하는 폴더를 찾지 못했어요. 약관 표시는 넘어갑니다.")
        return None
    path = root / info["file"]
    try:
        inside = str(path.resolve()).startswith(str(root.resolve()))
    except OSError:
        inside = False
    if not inside:
        log("  [!] 설정 파일 경로가 이상해서 약관 표시는 넘어갑니다.")
        return None

    tag, key, val = info["entry"], info["name"], info["value"]
    want = '<%s name="%s">%s</%s>' % (tag, key, val, tag)
    backup = None
    try:
        if path.is_file():
            try:
                text = path.read_bytes().decode("utf-8")
            except (UnicodeDecodeError, OSError):
                log("  [!] 설정 파일을 읽지 못해 약관 표시는 넘어갑니다.")
                return None
            pat = re.compile(
                r'<%s\s+name="%s"\s*>[^<]*</%s\s*>'
                % (re.escape(tag), re.escape(key), re.escape(tag))
            )
            # 이 형식은 <Object> 안에 <Object> 를 또 담는다. 루트에 있는 항목만
            # 게임이 읽으므로, 하위 객체 안의 같은 이름을 잘못 고치면 안 된다.
            hit = None
            for m in pat.finditer(text):
                if _root_level(text, m.start()):
                    hit = m
                    break
            end = text.rfind("</Object>")   # 루트를 닫는 태그는 맨 마지막 것이다
            if hit is not None:
                if hit.group(0) == want:
                    log("  게임 이용약관 창은 이미 안 뜨게 돼 있어요.")
                    return None
                new = text[: hit.start()] + want + text[hit.end() :]
            elif end >= 0:
                eol = "\r\n" if "\r\n" in text else "\n"
                new = text[:end] + "  " + want + eol + text[end:]
            else:
                log("  [!] 설정 파일이 예상과 달라 약관 표시는 넘어갑니다.")
                return None
            backup = path.parent / (path.name + ".한글패치백업")
            if not backup.exists():
                shutil.copy2(str(path), str(backup))
        else:
            # 게임을 한 번도 켠 적이 없는 사람 — 파일도 폴더도 아직 없다.
            new = "<Object>\r\n  " + want + "\r\n</Object>"
            path.parent.mkdir(parents=True, exist_ok=True)

        tmp = path.parent / (path.name + ".한글패치임시")
        with open(str(tmp), "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
        os.replace(str(tmp), str(path))
        log(EULA_DONE + " — 그 창이 뜨면 게임이 켜지다 말고 그대로 꺼지거든요.")
        return path
    except OSError as exc:
        log("  [!] 약관 표시를 저장하지 못했어요: %s" % exc)
        return None


def native_platform(game):
    """게임 폴더에 **무엇이 깔려 있는가** — "windows" 또는 "linux".

    돌고 있는 OS 가 아니라 게임 폴더를 본다. 스팀덱은 리눅스 빌드가 있는 게임이면
    리눅스판을 받고, 호환 도구를 강제하면 윈도우판을 받는다 — 같은 기계에서 둘 다
    나올 수 있으므로 폴더에 있는 실행 파일로 판단해야 맞다.
    """
    try:
        p = Path(game)
        if any(p.glob("*.exe")):
            return "windows"
        if any(p.glob("*.x86_64")) or any(p.glob("*.x86")):
            return "linux"
    except OSError:
        pass
    return "windows"


def bepinex_info(manifest, game=None):
    """BepInEx 방식이면 설정 묶음, 아니면 None. 방식 분기는 전부 이 함수로 한다.

    manifest 에 값이 빠져 있어도 빈 dict 가 아니라 기본값을 채운 dict 를 돌려준다.
    빈 dict 는 거짓이라, 호출부가 `if bepinex_info(m):` 라고만 써도 파일 패치로
    잘못 흘러가는 사고를 막으려는 것이다.

    `game` 을 주면 **그 폴더에 깔린 빌드에 맞는** 로더를 고른다. 리눅스 네이티브
    빌드는 `winhttp.dll` 이 아니라 `libdoorstop.so` + `run_bepinex.sh` 를 쓰고
    실행 옵션도 다르다. manifest 의 `bepinex.linux` 에 그 갈래를 적어 둔다.
    """
    if (manifest or {}).get("strategy") != "bepinex_hook":
        return None
    raw = manifest.get("bepinex")
    if not isinstance(raw, dict):
        raw = {}

    # 배포물이 어느 쪽을 위한 것인지. 세 가지 꼴을 다 받는다.
    #   1) `bepinex.linux` 가 있다 → 로더 두 벌을 다 담은 배포물. 게임 폴더를 보고 고른다.
    #   2) `bepinex.os` 가 "linux" 다 → 리눅스 전용 배포물.
    #   3) 둘 다 없다 → 예전과 같은 윈도우 전용 배포물.
    linux = raw.get("linux")
    chmod = []
    if isinstance(linux, dict) and linux.get("zip"):
        plat = native_platform(game) if game else "windows"
        if plat == "linux":
            raw = dict(raw)
            raw.update({k: v for k, v in linux.items() if k != "chmod"})
            chmod = [str(x).strip().replace("\\", "/") for x in (linux.get("chmod") or []) if str(x).strip()]
    elif str(raw.get("os") or "").strip().lower() == "linux":
        plat = "linux"
        chmod = [str(x).strip().replace("\\", "/") for x in (raw.get("chmod") or []) if str(x).strip()]
    else:
        plat = "windows"

    zip_rel = str(raw.get("zip") or "").strip().replace("\\", "/")
    lic_rel = str(raw.get("license") or "").strip().replace("\\", "/")
    if not lic_rel:
        # 라이선스 파일은 zip 옆에 둔다는 약속이다 (LGPL 이라 같이 배포해야 한다)
        base = zip_rel.rsplit("/", 1)[0] if "/" in zip_rel else ""
        lic_rel = (base + "/LICENSE.txt") if base else "bepinex/LICENSE.txt"

    return {
        "zip": zip_rel,
        "license": lic_rel,
        "version": str(raw.get("version") or "").strip(),
        "plugin_dir": str(raw.get("plugin_dir") or "plugin").strip().replace("\\", "/"),
        "plugin_name": _safe_folder(raw.get("plugin_name") or "HangulPatch"),
        # 갈래(Mono / IL2CPP). 옛 배포물에는 없으므로 비어 있을 수 있고,
        # 그때는 예전처럼 '있으면 그대로 둔다'로 동작한다.
        "flavor": str(raw.get("flavor") or "").strip(),
        "flavor_label": str(raw.get("flavor_label") or "").strip() or "BepInEx",
        "marker": str(raw.get("marker") or "").strip().replace("\\", "/"),
        # 아래 셋은 리눅스 갈래에서만 값이 찬다.
        "platform": plat,
        "chmod": chmod,
        "launch_option": str(raw.get("launch_option") or "").strip(),
    }


def launch_option_for(game, manifest):
    """이 게임 폴더에 넣을 스팀 실행 옵션 한 줄.

    - 윈도우 빌드(프로톤): Wine 이 게임 폴더의 `winhttp.dll` 보다 자기 것을 먼저 쓴다.
      그래서 override 를 켜 줘야 Doorstop 이 주입된다.
    - 리눅스 네이티브 빌드: 주입이라는 게 없고 `run_bepinex.sh` 가 직접 띄운다.
    """
    bep = bepinex_info(manifest, game)
    if not bep:
        return LINUX_LAUNCH_OPTION
    return bep.get("launch_option") or LINUX_LAUNCH_OPTION


def rpgmaker_info(manifest):
    """RPG Maker 플러그인 방식이면 설정 묶음, 아니면 None.

    게임 파일 중 고치는 것은 js/plugins.js 한 줄뿐이고 나머지는 새 파일이다.
    적용은 applier.apply_patch 가 하고(파일 패치와 같은 경로), 화면 문구만 다르다.
    """
    if (manifest or {}).get("strategy") != "rpgmaker_plugin":
        return None
    raw = manifest.get("rpgmaker")
    if not isinstance(raw, dict):
        raw = {}
    return {
        "base": str(raw.get("base") or "").strip().replace("\\", "/").strip("/"),
        "plugin": str(raw.get("plugin") or "hangulpatch/HangulPatch.js").strip().replace("\\", "/"),
        "plugin_name": _safe_folder(raw.get("plugin_name") or "HangulPatch"),
        "font": str(raw.get("font") or "").strip().replace("\\", "/"),
        "engine": str(raw.get("engine") or "").strip(),
    }


def _safe_folder(name):
    """폴더 이름으로 쓸 수 없는 글자를 걷어낸다.

    manifest 값이 그대로 경로에 붙는 자리다. 여기에 '..\\..' 이 들어오면
    게임 폴더 밖에 폴더를 만들게 된다.
    """
    bad = '<>:"/\\|?*'
    out = "".join("_" if (c in bad or ord(c) < 32) else c for c in str(name or ""))
    out = out.strip().strip(".").strip()
    return out or "HangulPatch"


# ---------------------------------------------------------------- 게임 찾기

_LIBPATH_RE = re.compile(r'"path"\s+"([^"]+)"')

#: 레지스트리를 못 읽는 경우를 위한 기본 설치 위치
_DEFAULT_STEAM = (
    r"C:\Program Files (x86)\Steam",
    r"C:\Program Files\Steam",
)


def _steam_library_roots():
    """설치된 모든 스팀 라이브러리의 steamapps 폴더.

    게임이 C: 의 기본 라이브러리에 있으리라는 보장이 없다. 라이브러리를 다른
    드라이브에 추가한 사람이 많아서, libraryfolders.vdf 까지 봐야 실제로 찾는다.
    """
    roots = []
    seen = set()

    def add(p):
        try:
            sa = p if p.name.lower() == "steamapps" else p / "steamapps"
        except (OSError, ValueError):
            return
        key = str(sa).lower()
        if key in seen:
            return
        try:
            if sa.is_dir():
                seen.add(key)
                roots.append(sa)
        except OSError:
            pass

    candidates = [Path(p) for p in _DEFAULT_STEAM]
    try:
        import winreg

        for hive, key in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
        ):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for name in ("SteamPath", "InstallPath"):
                        try:
                            candidates.append(Path(winreg.QueryValueEx(k, name)[0]))
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass  # 윈도우가 아니면 레지스트리는 없다

    for c in candidates:
        add(c)

    # vdf 는 정식 파서 없이 정규식으로 본다 — 필요한 건 "path" 값들뿐이다.
    for sa in list(roots):
        vdf = sa / "libraryfolders.vdf"
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _LIBPATH_RE.finditer(text):
            add(Path(m.group(1).replace("\\\\", "\\")))
    return roots


def validate_game(path, manifest):
    """이 폴더에 패치를 적용할 수 있는가. (통과여부, 한국어 사유)"""
    raw = _clean_path(path)
    if not raw:
        return False, "게임 폴더를 골라 주세요."

    p = Path(raw)
    try:
        if p.is_file():
            # 게임 실행 파일을 골라 오는 사람이 많다 — 그 폴더로 받아준다
            p = p.parent
        if not p.is_dir():
            return False, "그런 폴더가 없어요. 경로를 다시 확인해 주세요."
    except OSError as exc:
        return False, "폴더를 읽지 못했습니다: %s" % exc

    if bepinex_info(manifest) is not None:
        # 후킹은 게임 번들을 건드리지 않아 manifest 에 aa_dir/bundle 이 없을 수 있다.
        # 확인할 게 그것뿐이면 폴더 생김새로 판단하는 수밖에 없다.
        return _validate_unity_root(p)
    if rpgmaker_info(manifest) is not None:
        return _validate_rpgmaker_root(p)

    aa_rel = manifest.get("aa_dir") or ""
    if not aa_rel:
        return True, "확인됐습니다."

    try:
        if not (p / aa_rel).is_dir():
            return False, (
                "이 폴더는 이 게임이 아닌 것 같습니다 — 게임 실행 파일이 있는 폴더를 골라주세요."
            )
        bundle = manifest.get("bundle") or ""
        if bundle and not (p / aa_rel / bundle).is_file():
            return False, (
                "게임은 맞는데 패치할 파일이 없습니다 (%s) — 게임 버전이 다를 수 있습니다." % bundle
            )
    except OSError as exc:
        return False, "폴더를 읽지 못했습니다: %s" % exc

    return True, "확인됐습니다. 이 폴더에 패치를 적용합니다."


def _validate_unity_root(p):
    """유니티 게임이 설치된 폴더인가. 실행 파일과 *_Data 폴더가 짝으로 있어야 한다.

    실행 파일은 윈도우(`*.exe`)뿐 아니라 리눅스 네이티브(`*.x86_64`)도 받는다 —
    스팀은 리눅스판이 있는 게임이면 스팀덱에 그쪽을 받는다. 어느 로더를 넣을지는
    `bepinex_info(manifest, game)` 가 따로 판단한다.
    """
    try:
        has_exe = any(f.is_file() for f in p.glob("*.exe")) or any(
            f.is_file() for f in p.glob("*.x86_64")
        ) or any(f.is_file() for f in p.glob("*.x86"))
        has_data = any(d.is_dir() for d in p.glob("*_Data"))
    except OSError as exc:
        return False, "폴더를 읽지 못했습니다: %s" % exc

    if not has_exe:
        return False, (
            "이 폴더에는 게임 실행 파일이 없어요. 게임이 설치된 폴더를 골라 주세요."
        )
    if not has_data:
        return False, (
            "이 게임 폴더가 아닌 것 같아요. 게임 실행 파일이 있는 폴더를 골라 주세요."
        )
    return True, "이 폴더에 한글패치를 설치할게요."


#: 원문 언어 이름. 업데이트로 패치가 풀리면 **그 게임의 원래 언어**로 돌아간다 —
#: 영어라고 못박아 두면 일본어 게임(야리모노)에서 틀린 말이 된다.
_SOURCE_LANG_NAMES = {
    "ja": "일본어", "jp": "일본어", "en": "영어", "zh": "중국어",
    "cn": "중국어", "tc": "중국어", "ko": "한국어",
}


def _source_lang_name(manifest):
    code = str((manifest or {}).get("source_lang") or "en").strip().lower()
    return _SOURCE_LANG_NAMES.get(code, "원래 언어")


def _validate_rpgmaker_root(p):
    """RPG Maker 게임 폴더인가. data/System.json 과 js/plugins.js 가 있어야 한다.

    어디를 보는지는 `build/rpgmaker.py` 의 `find_base`, 배포물 `applier.py` 의 `find_base` 와 **같아야 한다.**
    NW.js 를 한 겹 더 감싼 배포(야리모노)는 `<게임>/data/www/` 다 — 이 줄이 빠져 있어서 정작 파일은
    넣을 줄 아는데 검사에서 막혔다(덱 실측 2026-09-11).
    """
    try:
        for base in (p, p / "www", p / "data" / "www"):
            if (base / "data" / "System.json").is_file() and (base / "js" / "plugins.js").is_file():
                return True, "이 폴더에 한글패치를 설치할게요."
    except OSError as exc:
        return False, "폴더를 읽지 못했습니다: %s" % exc
    return False, (
        "이 게임 폴더가 아닌 것 같아요. data 폴더와 js 폴더가 있는 게임 폴더를 골라 주세요."
    )


def find_game(manifest):
    """스팀 라이브러리에서 게임 폴더를 찾는다. 못 찾으면 None.

    스팀이 아닌 경로(에픽, 직접 설치)에 있을 수도 있으므로, 못 찾았다고
    실패로 취급하지 않는다. 그때는 사람이 직접 고른다.
    """
    bep = bepinex_info(manifest)
    rm = rpgmaker_info(manifest)
    aa_rel = (manifest.get("aa_dir") or "").strip()
    if bep is None and rm is None and not aa_rel:
        return None
    folder = (manifest.get("game_folder") or "").strip()

    # 후킹 방식의 검사(실행 파일 + *_Data)는 유니티 게임이면 전부 통과한다.
    # 라이브러리를 훑으면 엉뚱한 게임을 "찾았습니다"라고 들이밀게 되므로,
    # 이 방식에서는 빌드 때 기록해 둔 폴더 이름만 확인한다.
    # RPG Maker 도 마찬가지다 — data/ + js/ 는 RPG Maker 게임이면 전부 있다.
    only_known = bep is not None or rm is not None
    if only_known and not folder:
        return None

    # 폴더 이름은 맞는데 버전이 달라 대상 번들이 없는 경우. 빈 칸을 주는 것보다
    # 이걸 채워 넣고 2단계에서 "버전이 다릅니다"를 보여주는 쪽이 친절하다.
    weak = None

    for steamapps in _steam_library_roots():
        common = steamapps / "common"
        try:
            if not common.is_dir():
                continue
        except OSError:
            continue

        names = []
        if folder:
            names.append(folder)
        if not only_known:
            try:
                for d in sorted(common.iterdir()):
                    if d.is_dir() and d.name not in names:
                        names.append(d.name)
            except OSError:
                pass

        for name in names:
            cand = common / name
            ok, _why = validate_game(cand, manifest)
            if ok:
                return str(cand)
            if weak is None and aa_rel and folder and name.lower() == folder.lower():
                try:
                    if (cand / aa_rel).is_dir():
                        weak = str(cand)
                except OSError:
                    pass
    return weak


# ------------------------------------------------------------- BepInEx 설치


def bepinex_installed(game):
    """이 게임 폴더에 BepInEx 가 이미 깔려 있는가.

    로더와 코어가 둘 다 있어야 '쓰고 있는 설치'로 본다.
    한쪽만 있으면 설치가 덜 된 상태라, 없는 파일만 채워 넣는 편이 낫다.

    로더 파일 이름은 빌드마다 다르다 — 윈도우는 `winhttp.dll`,
    리눅스 네이티브는 `libdoorstop.so` 다. 둘 중 하나만 있으면 깔린 것으로 본다.
    """
    try:
        game = Path(game)
        if not (game / "BepInEx" / "core").is_dir():
            return False
        return (game / "winhttp.dll").is_file() or (game / "libdoorstop.so").is_file()
    except OSError:
        return False


def installed_flavor(game, bep):
    """이미 깔린 BepInEx 가 이 패치와 맞는가. `"none"` / `"match"` / `"other"`

    종류를 안 보고 넘어가면 사고가 난다. Mono 게임용 BepInEx 5 가 깔린 PC 에
    IL2CPP 패치를 적용하면, 마법사는 "이미 있네" 하고 플러그인만 복사하고
    **오류 하나 없이 한글이 안 나온다.** 사용자는 뭐가 잘못됐는지 알 길이 없다.

    표식은 배포물이 알려준다(`manifest.bepinex.marker`). 옛 배포물에는 그 값이
    없으므로, 없으면 예전대로 '있으면 맞다'로 본다 — 새 검사를 넣느라 이미
    잘 돌던 배포물을 못 쓰게 만들 이유는 없다.
    """
    if not bepinex_installed(game):
        return "none"
    marker = (bep or {}).get("marker") or ""
    if not marker:
        return "match"
    try:
        return "match" if (Path(game) / marker).is_file() else "other"
    except OSError:
        return "match"


def _zip_entries(zf, dest):
    """압축 안에서 꺼내도 되는 항목만 (엔트리, 상대경로) 로 넘긴다.

    zip 은 엔트리 이름에 무엇이든 적을 수 있다. `..\\..\\Windows\\system32\\x.dll`
    같은 이름을 그대로 풀면 게임 폴더 바깥 파일을 덮어쓴다(Zip Slip).
    우리가 넣은 zip 은 멀쩡하지만, 남의 PC 에 파일을 쓰는 코드에서 그걸 믿을 이유가 없다.
    """
    root = Path(dest).resolve()
    for info in zf.infolist():
        name = (info.filename or "").replace("\\", "/")
        if not name or name.endswith("/"):
            continue  # 폴더 항목 — 파일을 쓸 때 부모 폴더를 같이 만든다
        if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
            continue  # 절대경로 / 드라이브 문자
        parts = [x for x in name.split("/") if x not in ("", ".")]
        if not parts or ".." in parts:
            continue
        rel = "/".join(parts)
        # 위 검사로 충분하지만, 실제로 만들 경로가 게임 폴더 안인지 한 번 더 본다
        try:
            full = (root / rel).resolve()
        except OSError:
            continue
        if full != root and root not in full.parents:
            continue
        yield info, rel


def extract_zip(zip_path, dest, log=None):
    """zip 을 게임 폴더 루트에 푼다. **이미 있는 파일은 건드리지 않는다.**

    덮어쓰면 이미 다른 모드를 쓰고 있던 사람의 로더와 설정이 날아간다.
    (추가한 상대경로 목록, 건너뛴 개수) 를 돌려준다.
    """
    dest = Path(dest)
    added = []
    skipped = 0
    with zipfile.ZipFile(str(zip_path)) as zf:
        for info, rel in _zip_entries(zf, dest):
            target = dest / rel
            if target.exists():
                skipped += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src:
                with open(str(target), "wb") as dst:
                    shutil.copyfileobj(src, dst)
            added.append(rel)
    if log is not None and skipped:
        log("  이미 있는 파일 %d개는 건드리지 않았습니다." % skipped)
    return added, skipped


def _write_installed_list(plugin_dir, game, added, bep, log=None, eula_path=None):
    """추가한 파일 목록을 남긴다.

    게임 파일을 바꾸지 않으므로 patch_backup 이 필요 없다. 대신 **무엇을 넣었는지**를
    모르면 지우고 싶을 때 손댈 데가 없다. 이 목록이 곧 원복 방법이다.
    """
    lines = [
        "# 한글패치 설치기가 게임 폴더에 추가한 파일 목록입니다.",
        "# 게임 원본 파일은 하나도 바꾸지 않았습니다 —",
        "# 아래 항목을 지우면 설치 전 상태로 완전히 돌아갑니다.",
        "# (이 파일도 플러그인 폴더 안에 있어 폴더째 지우면 같이 사라집니다.)",
        "#",
        "# 게임 폴더 : %s" % game,
        "# BepInEx   : %s" % (bep.get("version") or "버전 기록 없음"),
        "# 설치 시각 : %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
    ]
    if eula_path is not None:
        # 게임 폴더 밖(사용자 설정 파일)이라 아래 목록에 넣으면 안 된다 —
        # 그 목록은 '지우면 원래대로' 라는 뜻이고, 이건 지울 파일이 아니다.
        lines += [
            "#",
            "# 아래 설정 파일에서 이용약관 창이 뜨지 않게 한 줄을 고쳤습니다.",
            "# (그 창이 뜨면 게임이 켜지다 말고 꺼집니다. 이 파일은 지우지 마세요.)",
            "#   %s" % eula_path,
            "#   고치기 전 사본: %s.한글패치백업" % eula_path,
        ]
    lines.append("")
    lines.extend(added)
    try:
        (Path(plugin_dir) / "installed_files.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        # 목록을 못 남겨도 설치 자체는 끝났다. 실패로 되돌리면 오히려 손해다.
        if log is not None:
            log("  [!] 설치 파일 목록을 남기지 못했습니다: %s" % exc)


def _disable_console(cfg):
    """BepInEx.cfg 의 [Logging.Console] Enabled 를 false 로 둔다. 파일이 없으면 그 항목만 적어 만든다.

    BepInEx 는 설정 파일에 있는 항목만 읽고 나머지는 기본값으로 채우므로 한 항목만 있어도 된다.
    """
    cfg = Path(cfg)
    if not cfg.exists():
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(
            "[Logging.Console]\n\n## Enables showing a console for log output.\nEnabled = false\n",
            encoding="utf-8",
        )
        return True
    text = cfg.read_text(encoding="utf-8", errors="replace")
    head, sep, rest = text.partition("[Logging.Console]")
    if not sep:
        text = text.rstrip() + "\n\n[Logging.Console]\nEnabled = false\n"
    else:
        # 이 섹션 안의 첫 Enabled 만 바꾼다 — [Logging.Disk] 에도 같은 이름의 항목이 있다.
        body, sep2, tail = rest.partition("\n[")
        lines = body.split("\n")
        for i, line in enumerate(lines):
            if line.strip().replace(" ", "").lower().startswith("enabled="):
                lines[i] = "Enabled = false"
                break
        else:
            lines.append("Enabled = false")
        text = head + sep + "\n".join(lines) + sep2 + tail
    cfg.write_text(text, encoding="utf-8")
    return True


def install_bepinex(game, here, manifest, log=print):
    """BepInEx + 한글패치 플러그인을 게임 폴더에 넣는다. 0 이면 성공.

    하는 일이 전부 '없는 파일 추가'라서 게임 파일이 반쯤 덮이는 상태가 없다.
    """
    bep = bepinex_info(manifest, game)
    if bep is None:
        log("BepInEx 방식의 배포물이 아닙니다.")
        return 1

    game = Path(game)
    here = Path(here)
    added = []

    # 배포물이 겨냥한 쪽과 게임 폴더가 다르면 여기서 멈춘다. 그냥 넣으면 오류 하나 없이
    # 한글만 안 나오고, 받는 사람은 무엇이 잘못됐는지 알 길이 없다.
    here_plat = native_platform(game)
    if here_plat != bep["platform"]:
        want = "리눅스판" if bep["platform"] == "linux" else "윈도우판"
        have = "리눅스판" if here_plat == "linux" else "윈도우판"
        log("이 한글패치는 %s 전용인데 게임 폴더에는 %s이 깔려 있어요." % (want, have))
        log("사이트에서 %s 한글패치를 받아 주세요." % have)
        return 1
    if bep["platform"] == "linux":
        log("리눅스 네이티브 빌드로 보입니다 — 리눅스용 로더를 넣어요.")

    state = installed_flavor(game, bep)
    if state == "other":
        # 종류가 다른 BepInEx 다. 이대로 플러그인만 넣으면 아무 일도 안 일어나는데
        # 오류도 안 나서 "적용은 됐다는데 한글이 안 나온다"가 된다. 여기서 멈춘다.
        log("[!] 지금 들어 있는 BepInEx 는 이 한글패치와 종류가 달라요.")
        log("    이 한글패치에는 %s 가 필요해요 (확인 파일: %s)." % (bep["flavor_label"], bep["marker"]))
        log("    다른 모드 때문에 넣어 두신 거라면, 그 모드와 이 한글패치는 같이 쓸 수 없어요.")
        log("    게임 폴더에서 BepInEx 폴더와 winhttp.dll 을 지운 다음 다시 실행하면 돼요.")
        return 1
    if state == "match":
        # 다른 모드를 쓰는 사람의 설치다. 덮어쓰면 그 모드가 통째로 날아간다.
        log("%s 가 이미 있어서 그대로 두고 한글패치 파일만 넣어요." % bep["flavor_label"])
    else:
        zip_path = (here / bep["zip"]) if bep["zip"] else None
        if zip_path is None or not zip_path.is_file():
            log("BepInEx 압축 파일을 배포물에서 찾지 못했습니다: %s" % (bep["zip"] or "(경로 없음)"))
            return 1
        log("BepInEx %s넣는 중..." % (bep["version"] + " " if bep["version"] else ""))
        try:
            new, _skipped = extract_zip(zip_path, game, log)
        except (OSError, zipfile.BadZipFile) as exc:
            log("BepInEx 압축을 풀지 못했습니다: %s" % exc)
            return 1
        added.extend(new)
        log("  파일 %d개를 게임 폴더에 넣었어요." % len(new))

        # zip 안의 run_bepinex.sh 는 권한이 0644 라 그냥 풀면 실행이 안 된다.
        # (윈도우에서 chmod 는 아무 일도 안 하므로 갈래를 나눌 필요가 없다.)
        for rel in bep["chmod"]:
            f = game / rel
            try:
                if f.is_file():
                    os.chmod(str(f), os.stat(str(f)).st_mode | 0o111)
                    log("  %s 에 실행 권한을 줬어요." % rel)
            except OSError as exc:
                log("  [!] %s 에 실행 권한을 주지 못했습니다: %s" % (rel, exc))

        # LGPL 이라 라이선스 전문을 같이 둬야 한다. 배포물에 없으면 건너뛴다.
        lic = (here / bep["license"]) if bep["license"] else None
        if lic is not None and lic.is_file():
            dst = game / "BepInEx" / "LICENSE_BepInEx.txt"
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists():
                    shutil.copy2(str(lic), str(dst))
                    added.append("BepInEx/LICENSE_BepInEx.txt")
            except OSError as exc:
                log("  [!] BepInEx 라이선스 파일을 넣지 못했습니다: %s" % exc)

        # BepInEx 6 은 기본으로 콘솔 창을 띄운다. 게임과 같이 검은 창이 뜨면 사람들이
        # 놀라므로 꺼 둔다. BepInEx 는 설정 파일에 있는 항목만 읽고 나머지는 기본값으로
        # 채우므로 이 항목 하나만 적어도 된다. 이미 있으면(남의 설정) 건드리지 않는다.
        cfg_rel = "BepInEx/config/BepInEx.cfg"
        cfg = game / "BepInEx" / "config" / "BepInEx.cfg"
        if cfg_rel in new or not cfg.exists():
            try:
                if _disable_console(cfg):
                    if cfg_rel not in new:
                        added.append(cfg_rel)
                    log("  콘솔 창은 뜨지 않게 설정했어요.")
            except OSError as exc:
                log("  [!] 콘솔 끄기 설정을 넣지 못했습니다: %s" % exc)

    src = here / (bep["plugin_dir"] or "plugin")
    if not src.is_dir():
        log("플러그인 폴더를 배포물에서 찾지 못했습니다: %s" % bep["plugin_dir"])
        return 1

    name = bep["plugin_name"]
    dst = game / "BepInEx" / "plugins" / name
    try:
        if dst.exists():
            # 우리가 만든 폴더라 통째로 갈아끼워도 남의 모드가 날아가지 않는다.
            # 지우지 않고 덮으면 이전 버전의 파일이 섞여 남는다.
            log("예전 한글패치 파일을 지우고 새로 넣어요.")
            shutil.rmtree(str(dst))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(str(src), str(dst))
    except OSError as exc:
        log("한글패치 파일을 넣지 못했어요: %s" % exc)
        log("게임이 켜져 있으면 파일을 넣을 수 없어요. 게임을 끄고 다시 실행해 주세요.")
        return 1

    plugin_files = sorted(
        "BepInEx/plugins/%s/%s" % (name, p.relative_to(dst).as_posix())
        for p in dst.rglob("*")
        if p.is_file()
    )
    added.extend(plugin_files)
    log("한글패치 파일 %d개를 넣었어요 → BepInEx\\plugins\\%s" % (len(plugin_files), name))

    eula = eula_info(manifest)
    eula_where = accept_eula(game, eula, log) if eula is not None else None

    _write_installed_list(dst, game, added, bep, log, eula_where)
    log("설치가 끝났어요.")
    return 0


# ------------------------------------------------- 리눅스(스팀덱) 실행 옵션
#
# 이 배포물은 윈도우 게임용이지만, 스팀덱은 그 윈도우 빌드를 Proton 으로 돌린다.
# 그래서 BepInEx win_x64 와 폰트 번들(StandaloneWindows64)이 그대로 맞고,
# 파일을 넣는 것까지는 여기서 하는 일이 윈도우와 완전히 같다.
#
# 딱 하나가 다르다. Wine 은 게임 폴더의 winhttp.dll 보다 **자기 내장 winhttp**
# 를 먼저 쓴다. 그래서 Doorstop 이 아예 주입되지 않고, 게임은 멀쩡히 켜지는데
# 번역만 안 나온다 — 원인을 찾기 제일 어려운 형태의 실패다.
#
# 이걸 뒤집는 방법이 실행 옵션 한 줄인데, 덱에서 이걸 손으로 치는 건 고문이다.
# 그래서 리눅스로 감지되면 클립보드에 올려주고 파일로도 남긴다.

#: 게임 실행 옵션에 넣어야 하는 한 줄.
LINUX_LAUNCH_OPTION = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'

#: 클립보드가 날아갔을 때 리눅스 쪽에서 열어볼 파일 이름.
LINUX_NOTE_NAME = "한글패치_실행옵션.txt"


def _is_wine():
    """Wine/Proton 안에서 돌고 있는가.

    Wine 안에서는 platform.system() 도 os.name 도 윈도우라고 답한다 — 그게
    Wine 이 하는 일이다. 이 레지스트리 키는 Wine 이 자기 프리픽스에만 만든다.
    """
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Wine"):
            return True
    except (OSError, ImportError):
        return False


def _linux_root():
    """Wine 이 리눅스 루트(/)에 붙여 놓은 드라이브. 없으면 None."""
    try:
        z = Path("Z:\\")
        if (z / "etc").is_dir():
            return z
    except OSError:
        pass
    return None


def _is_steamdeck():
    """스팀덱인가. (리눅스이긴 한데 덱이 아닐 수도 있어서 문구를 나눈다)"""
    root = _linux_root()
    if root is None:
        return False
    try:
        text = (root / "etc" / "os-release").read_text("utf-8", errors="ignore")
    except OSError:
        return False
    low = text.lower()
    return "steamdeck" in low or "steamos" in low


def _set_clipboard(text):
    """윈도우 클립보드에 글자를 올린다. 성공하면 True.

    tkinter 의 clipboard_append 를 쓰지 않는다. Tk 는 '내가 소유자다' 라고만
    등록해 두고 실제 데이터는 요청이 올 때 넘기는 **지연 렌더링** 방식이라,
    창을 닫으면 복사한 내용도 같이 사라진다 (bpo-40452). 실제 데이터를 올려
    두는 Win32 호출이라야 붙여넣을 때까지 남는다.
    """
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return False

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    try:
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except (OSError, AttributeError):
        return False

    # 반환형을 안 박아 두면 64비트에서 핸들이 int 로 잘려 조용히 실패한다.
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
        handle = k32.GlobalAlloc(GMEM_MOVEABLE, size)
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
            if not u32.SetClipboardData(CF_UNICODETEXT, handle):
                # 소유권이 안 넘어갔으니 우리가 푼다. 성공했으면 건드리면 안 된다 —
                # 그때부터 그 메모리는 클립보드 것이다.
                k32.GlobalFree(handle)
                return False
        finally:
            u32.CloseClipboard()
    except OSError:
        return False
    return True


def _linux_note_text(option=None):
    option = option or LINUX_LAUNCH_OPTION
    if option == LINUX_LAUNCH_OPTION:
        why = (
            "이걸 넣지 않으면 게임은 정상적으로 실행되지만 번역이 나오지 않습니다.\n"
            "Wine 이 게임 폴더의 winhttp.dll 대신 자기 내장 winhttp 를 쓰기 때문입니다.\n"
            "\n"
            "주의: 스팀에서 Proton 버전을 바꾸면 프리픽스가 새로 만들어지지만,\n"
            "실행 옵션은 그대로 남으므로 다시 넣을 필요는 없습니다.\n"
        )
    else:
        why = (
            "이걸 넣지 않으면 게임은 정상적으로 실행되지만 번역이 나오지 않습니다.\n"
            "리눅스 네이티브 빌드는 run_bepinex.sh 가 게임을 대신 띄우는 방식이라,\n"
            "스팀이 그 스크립트를 거쳐 실행하게 해야 합니다.\n"
        )
    return (
        "%s 한글패치 — 리눅스/스팀덱 실행 옵션\n"
        "\n"
        "스팀 → %s 우클릭 → 속성 → 일반 → 실행 옵션 에 아래 한 줄을 붙여넣으세요.\n"
        "\n"
        "%s\n"
        "\n"
        "%s"
        % (APP_NAME, APP_NAME, option, why)
    )


def _write_linux_note(option=None):
    """실행 옵션을 리눅스 쪽에서 열어볼 수 있는 자리에 파일로 남긴다.

    게임 모드(gamescope)에는 클립보드 매니저가 없다. X11 은 복사한 쪽이
    데이터를 들고 있는 구조라, 이 창이 닫히면 소유권이 풀리면서 복사한 내용이
    사라진다. 데스크톱 모드(KDE)에는 Klipper 가 있어 살아남지만 그걸 전제할 수
    없어서, 나중에 열어 복사할 수 있는 자리를 만들어 둔다.

    쓴 파일 경로 목록을 돌려준다. 게임 폴더에는 쓰지 않는다 — 이 방식의 약속이
    '게임 폴더에 넣은 것은 전부 installed_files.txt 에 적혀 있다' 라서다.
    """
    text = _linux_note_text(option)
    targets = []
    root = _linux_root()
    if root is not None:
        try:
            for user in sorted((root / "home").iterdir()):
                desk = user / "Desktop"
                if desk.is_dir():
                    targets.append(desk / LINUX_NOTE_NAME)
        except OSError:
            pass
    targets.append(HERE / LINUX_NOTE_NAME)

    written = []
    for t in targets:
        try:
            t.write_text(text, encoding="utf-8")
            written.append(t)
        except OSError:
            continue
    return written


# ---------------------------------------------------------------- 적용 워커


class _QueueWriter(io.TextIOBase):
    """print() 출력을 줄 단위로 큐에 넣는다. 워커 스레드에서만 쓴다."""

    def __init__(self, q):
        self._q = q
        self._buf = ""

    def write(self, s):
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self._q.put(("log", line.rstrip()))
        return len(s)

    def flush(self):
        if self._buf:
            self._q.put(("log", self._buf.rstrip()))
            self._buf = ""


def _load_applier():
    """적용 로직을 가져온다. 새로 짜지 않고 배포물의 applier.py 를 그대로 쓴다."""
    if not getattr(sys, "frozen", False):
        p = str(HERE)
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        from applier import apply_patch
    except ImportError as exc:
        name = (getattr(exc, "name", "") or "").lower()
        if "unitypy" in name:
            raise RuntimeError(
                "UnityPy 가 필요합니다.\n명령 프롬프트에서  pip install UnityPy  를 실행한 뒤 "
                "다시 시도하세요.\n(exe 로 받은 경우에는 이 메시지가 나오면 안 됩니다 — "
                "제작자에게 알려주세요.)"
            ) from exc
        raise RuntimeError("적용 로직(applier.py)을 불러오지 못했습니다: %s" % exc) from exc
    return apply_patch


# ---------------------------------------------------------------- 마법사


def apply_theme(root):
    """창을 이 게임의 테마 색으로 맞춘다.

    색이 안 정해진 게임(THEME 이 비어 COLOR_BG 가 없는 경우)은 **손대지 않는다.**
    OS 기본 모양이 그대로 나오고, 받는 사람에겐 익숙한 설치 마법사처럼 보인다.

    색이 있으면 `clam` 으로 갈아탄다 — 윈도우 기본 `vista` 는 배경색 지정을
    상당 부분 무시해서, 제목은 어두운데 버튼 주변만 흰 채로 남는 반쪽짜리 창이
    된다(실제로 밟았다).
    """
    try:
        style = ttk.Style(root)
    except tk.TclError:
        return None

    if not COLOR_BG:
        try:
            if "vista" in style.theme_names():
                style.theme_use("vista")
        except tk.TclError:
            pass
        return style

    root.configure(bg=COLOR_BG)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        ".",
        background=COLOR_BG,
        foreground=COLOR_TEXT,
        fieldbackground=COLOR_PANEL,
        bordercolor=COLOR_LINE,
        lightcolor=COLOR_LINE,
        darkcolor=COLOR_BG,
        focuscolor=COLOR_ACCENT,
    )
    style.configure("TFrame", background=COLOR_BG)
    style.configure("TLabel", background=COLOR_BG, foreground=COLOR_TEXT)
    style.configure("TSeparator", background=COLOR_LINE)
    style.configure("TCheckbutton", background=COLOR_BG, foreground=COLOR_TEXT)
    style.map(
        "TCheckbutton",
        background=[("active", COLOR_BG)],
        indicatorcolor=[("selected", COLOR_ACCENT), ("!selected", COLOR_PANEL)],
    )
    style.configure(
        "TEntry",
        fieldbackground=COLOR_PANEL,
        foreground=COLOR_TEXT,
        insertcolor=COLOR_TEXT,
        bordercolor=COLOR_LINE,
        padding=4,
    )
    style.configure(
        "TButton",
        background=COLOR_PANEL,
        foreground=COLOR_TEXT,
        bordercolor=COLOR_LINE,
        padding=(12, 6),
    )
    style.map(
        "TButton",
        background=[("active", COLOR_LINE), ("disabled", COLOR_BG)],
        foreground=[("disabled", COLOR_MUTED)],
    )
    # 주 행동 버튼 — 강조색 위에 읽히는 글자를 올린다. 강조색이 밝을 수도
    # 어두울 수도 있어서 어느 쪽을 올릴지 밝기로 정한다.
    style.configure("Accent.TButton", background=COLOR_ACCENT, foreground=_on_accent())
    style.map(
        "Accent.TButton",
        background=[("active", COLOR_ACCENT), ("disabled", COLOR_ACCENT_DIM)],
        foreground=[("disabled", COLOR_MUTED)],
    )
    style.configure(
        "TProgressbar",
        background=COLOR_ACCENT,
        troughcolor=COLOR_PANEL,
        bordercolor=COLOR_LINE,
        lightcolor=COLOR_ACCENT,
        darkcolor=COLOR_ACCENT_DIM,
    )
    return style


def _on_accent():
    """강조색 위에 올릴 글자색. 밝은 강조색에 흰 글자를 올리면 안 읽힌다."""
    s = COLOR_ACCENT.lstrip("#")
    if len(s) != 6:
        return "#FFFFFF"
    try:
        r, g, b = (int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return "#FFFFFF"
    return "#1A1A1A" if (0.2126 * r + 0.7152 * g + 0.0722 * b) > 0.55 else "#FFFFFF"


class Wizard:
    def __init__(self, root, manifest, initial_path=""):
        self.root = root
        self.manifest = manifest
        self.result_ok = False
        self.busy = False
        self.game_path = ""
        self.log_lines = []
        self.queue = queue.Queue()
        self._logged = 0
        self._expect = 6
        self._on_step2 = False
        self._detect_thread = None
        self._detect_result = queue.Queue()

        # BepInEx 방식이면 '설치 확인' 화면이 하나 늘어난다. 단계 번호를 손으로 세면
        # 두 갈래를 고칠 때마다 어긋나므로, 이 목록 하나에서 번호를 뽑아 쓴다.
        self.bepinex = bepinex_info(manifest)
        self.bep_present = False  # 게임 폴더에 BepInEx 가 이미 있는가
        self.bep_ready = False  # 다음으로 넘어가도 되는가 (동의 또는 이미 설치됨)
        self.agree_var = None
        # 설치 진행 화면("apply")은 단계로 세지 않는다 — 금방 지나가는 화면이라 번호를 주면
        # 사람이 그 단계를 놓친 것처럼 느낀다. 진행 화면에는 단계 표시를 붙이지 않는다.
        self._step_keys = ["intro", "game", "done"]
        if self.bepinex is not None:
            self._step_keys.insert(2, "bepinex")

        self.log_box = None
        self.status_lbl = None
        self.next_btn = None
        self.pb = None
        self.task_lbl = None
        self.copy_status = None  # 리눅스 완료 화면의 '복사했습니다' 줄

        game = manifest.get("game") or APP_NAME
        root.title("%s 한글패치 설치" % game)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        # 폰트는 이름을 박지 않는다 — 없는 PC 에서 통째로 깨진다.
        # tkinter 기본 폰트를 복사해 크기만 조절한다.
        import tkinter.font as tkfont

        base = tkfont.nametofont("TkDefaultFont")
        self.f_body = base.copy()
        self.f_title = base.copy()
        self.f_title.configure(size=max(13, base.cget("size") + 5), weight="bold")
        self.f_small = base.copy()
        self.f_small.configure(size=max(8, base.cget("size") - 1))
        self.f_bold = base.copy()
        self.f_bold.configure(weight="bold")

        self._banner_img = None
        self._make_banner(root)

        outer = ttk.Frame(root, padding=(18, 14, 18, 12))
        outer.pack(fill="both", expand=True)

        self.head = ttk.Frame(outer)
        self.head.pack(fill="x")
        self.head.columnconfigure(0, weight=1)
        ttk.Separator(outer).pack(fill="x", pady=(12, 0))

        self.body = ttk.Frame(outer, padding=(0, 14, 0, 8))
        self.body.pack(fill="both", expand=True)

        ttk.Separator(outer).pack(fill="x")
        self.foot = ttk.Frame(outer, padding=(0, 10, 0, 0))
        self.foot.pack(fill="x")

        self.path_var = tk.StringVar(value=_clean_path(initial_path))
        try:
            self.path_var.trace_add("write", self._on_path_changed)
        except AttributeError:  # 아주 오래된 tkinter
            self.path_var.trace("w", lambda *a: self._on_path_changed())

        self.show_step1()

    def _make_banner(self, root):
        """창 맨 위에 배너 그림을 깐다. 그림이 없으면 아무것도 안 한다.

        여백 없이 붙인다 — 안쪽 여백이 있으면 그림이 액자처럼 떠 보인다.
        그래서 outer 바깥에 따로 깐다.

        배너는 **장식이다.** 여기서 예외가 나 설치를 막으면 안 되므로 통째로 감싼다.
        """
        path = HERE / BANNER_FILE
        try:
            if not path.is_file():
                return
            # PhotoImage 는 PNG 만 읽는다(Tk 8.6). 빌더가 원본이 뭐였든 PNG 로 구워
            # 넣기 때문에 여기서 형식을 따질 일이 없다. Pillow 도 필요 없다.
            img = tk.PhotoImage(master=root, file=str(path))
        except Exception:
            return

        # **참조를 붙들어 둔다.** tkinter 의 고전적인 함정 — 지역변수로 두면
        # 가비지 컬렉터가 가져가면서 배너 자리가 빈 칸으로 남는다.
        self._banner_img = img

        # 그림의 실제 높이를 그대로 쓴다. PhotoImage 는 이미지를 줄이지 못하므로
        # (정수 배율 축소만 있다) 자리를 그림보다 작게 잡으면 잘려 나간다.
        global BANNER_H
        BANNER_H = img.height()

        cv = tk.Canvas(root, height=BANNER_H, highlightthickness=0, bd=0,
                       bg=COLOR_BG or COLOR_PANEL)
        cv.pack(fill="x")
        # 그림은 창 폭(WIN_W)에 맞춰 구워져 있다. 창을 넓히면 가운데로 오고
        # 양옆에 바탕색이 보인다 — 그림을 늘릴 방법이 없어서 그게 최선이다.
        cv.create_image(0, 0, image=img, anchor="nw", tags="banner")
        cv.bind("<Configure>", self._recenter_banner)
        self.banner = cv

    def _recenter_banner(self, event=None):
        img = self._banner_img
        if img is None:
            return
        try:
            w = event.width if event is not None else self.banner.winfo_width()
            self.banner.coords("banner", (w - img.width()) // 2, (BANNER_H - img.height()) // 2)
        except (tk.TclError, AttributeError):
            pass

    # ------------------------------------------------------------ 공통 부품

    def _head(self, key, title, subtitle, color=None):
        for w in self.head.winfo_children():
            w.destroy()
        lbl = ttk.Label(self.head, text=title, font=self.f_title)
        if color:
            lbl.configure(foreground=color)
        lbl.grid(row=0, column=0, sticky="w")
        counted = key in self._step_keys
        step = self._step_keys.index(key) + 1 if counted else 0
        ttk.Label(
            self.head,
            text="%d / %d 단계" % (step, len(self._step_keys)) if counted else "",
            font=self.f_small,
            foreground=COLOR_MUTED,
        ).grid(row=0, column=1, sticky="e", padx=(8, 0))
        if subtitle:
            ttk.Label(
                self.head,
                text=subtitle,
                font=self.f_small,
                foreground=COLOR_MUTED,
                wraplength=WIN_W - 60,
                justify="left",
            ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(5, 0))

    def _clear(self, frame):
        for w in frame.winfo_children():
            w.destroy()

    def _buttons(self, specs):
        """오른쪽 정렬 버튼들. specs = [(문구, 콜백 또는 None, 기본버튼여부), ...]"""
        self._clear(self.foot)
        made = []
        for text, cmd, primary in reversed(specs):
            # 주 행동 버튼만 사암빛으로 강조한다 — 어두운 창에서 '다음' 을 찾기 쉽게.
            b = ttk.Button(
                self.foot, text=text, command=cmd, width=13,
                style="Accent.TButton" if primary else "TButton",
            )
            b.pack(side="right", padx=(8, 0))
            if cmd is None:
                b.state(["disabled"])
            if primary:
                b.focus_set()
            made.append(b)
        return list(reversed(made))

    def _log(self, line):
        self.log_lines.append(line)
        box = self.log_box
        if box is None:
            return
        try:
            if not box.winfo_exists():
                return
            box.configure(state="normal")
            box.insert("end", line + "\n")
            box.see("end")
            box.configure(state="disabled")
        except tk.TclError:
            pass

    def _log_widget(self, parent, height=8):
        wrap = ttk.Frame(parent)
        bar = ttk.Scrollbar(wrap, orient="vertical")
        box = tk.Text(
            wrap,
            height=height,
            wrap="word",
            font=self.f_small,
            state="disabled",
            relief="flat",
            borderwidth=1,
            padx=8,
            pady=6,
            yscrollcommand=bar.set,
            # tk.Text 는 ttk 위젯이 아니라 스타일이 안 먹는다. 직접 칠한다 —
            # 안 하면 어두운 창 가운데에 흰 상자가 뚫린 것처럼 보인다.
            background=COLOR_PANEL,
            foreground=COLOR_TEXT,
            insertbackground=COLOR_TEXT,
            selectbackground=COLOR_ACCENT_DIM,
            highlightthickness=1,
            highlightbackground=COLOR_LINE,
            highlightcolor=COLOR_LINE,
        )
        bar.configure(command=box.yview)
        box.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return wrap, box

    # ------------------------------------------------------------ 1단계

    def show_step1(self):
        m = self.manifest
        self._head("intro", "%s 한글패치 설치" % (m.get("game") or APP_NAME), "아래 내용을 보고 [다음] 을 눌러 주세요.")
        self._clear(self.body)

        grid = ttk.Frame(self.body)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)

        rows = [
            ("게임", m.get("game") or APP_NAME),
            ("번역한 문장", "%s개" % format(int(m.get("count") or 0), ",")),
            ("게임 버전", m.get("game_build") or "기록 없음"),
            ("만든 사람", m.get("author") or "기록 없음"),
        ]
        if self.bepinex is None and m.get("strategy_label"):
            rows.append(("설치 방식", m["strategy_label"]))
        if m.get("built_at"):
            rows.append(("만든 날짜", str(m["built_at"])[:10]))

        for i, (k, v) in enumerate(rows):
            ttk.Label(grid, text=k, foreground=COLOR_MUTED, font=self.f_small).grid(
                row=i, column=0, sticky="w", pady=3, padx=(0, 16)
            )
            ttk.Label(grid, text=str(v), font=self.f_bold if i == 0 else self.f_body).grid(
                row=i, column=1, sticky="w", pady=3
            )

        ttk.Separator(self.body).pack(fill="x", pady=14)
        if self.bepinex is not None:
            notice = (
                "게임 폴더에 한글패치 파일을 넣어 두고,\n"
                "게임을 켤 때 한글로 보여 주는 방식이에요.\n"
                "게임이 업데이트돼도 다시 설치할 필요가 없어요.\n"
                "지우고 싶을 때는 넣은 파일만 지우면 돼요."
            )
        else:
            notice = (
                "이 패치는 게임 파일을 바꿉니다. 원본은 게임 폴더의 patch_backup 폴더에\n"
                "자동으로 백업되며, 함께 들어 있는 restore.py 로 되돌릴 수 있습니다."
            )
        ttk.Label(self.body, text=notice, justify="left").pack(anchor="w")
        ttk.Label(
            self.body,
            text="게임이 켜져 있다면 먼저 꺼 주세요.",
            foreground=COLOR_MUTED,
            font=self.f_small,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

        self._buttons([("취소", self._on_close, False), ("다음 >", self.show_step2, True)])

    # ------------------------------------------------------------ 2단계

    def show_step2(self):
        self._on_step2 = True
        self._head("game", "게임이 설치된 폴더", "게임이 컴퓨터 어디에 설치돼 있는지 확인해요.")
        self._clear(self.body)

        self.status_lbl = ttk.Label(
            self.body, text="게임이 어디 있는지 찾는 중이에요...", font=self.f_bold, wraplength=WIN_W - 60,
            justify="left",
        )
        self.status_lbl.pack(anchor="w")

        row = ttk.Frame(self.body)
        row.pack(fill="x", pady=(12, 0))
        entry = ttk.Entry(row, textvariable=self.path_var, font=self.f_body)
        entry.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="찾아보기...", command=self._browse, width=13).pack(
            side="left", padx=(8, 0)
        )

        self.detail_lbl = ttk.Label(
            self.body,
            text="",
            foreground=COLOR_MUTED,
            font=self.f_small,
            wraplength=WIN_W - 60,
            justify="left",
        )
        self.detail_lbl.pack(anchor="w", pady=(10, 0))

        # 후킹 방식은 그 경로를 보지 않으므로 적어 두면 헷갈리기만 한다
        hint = "" if self.bepinex is not None else (self.manifest.get("aa_dir") or "")
        ttk.Label(
            self.body,
            text=(
                "폴더를 모르겠다면 스팀 라이브러리에서 게임을 오른쪽 클릭 →\n"
                "관리 → 로컬 파일 보기. 그때 열리는 폴더를 고르면 돼요."
                + ("\n확인 기준 경로: " + hint if hint else "")
            ),
            foreground=COLOR_MUTED,
            font=self.f_small,
            justify="left",
        ).pack(anchor="w", side="bottom")

        btns = self._buttons(
            [
                ("< 이전", self.show_step1, False),
                ("취소", self._on_close, False),
                ("다음 >", self._go_apply, True),
            ]
        )
        self.next_btn = btns[2]

        if self.path_var.get().strip():
            # 콘솔 호환 — 인자로 받은 경로가 있으면 자동 탐색 대신 그것부터 검증한다
            self._on_path_changed()
        else:
            self._start_detect()

    def _start_detect(self):
        self._set_status("게임이 어디 있는지 찾는 중이에요...", COLOR_MUTED, "")
        self._set_next(False)

        def work():
            try:
                self._detect_result.put(find_game(self.manifest))
            except Exception:
                self._detect_result.put(None)

        self._detect_thread = threading.Thread(target=work, daemon=True)
        self._detect_thread.start()
        self.root.after(80, self._poll_detect)

    def _poll_detect(self):
        if not self._on_step2:
            return
        try:
            found = self._detect_result.get_nowait()
        except queue.Empty:
            self.root.after(80, self._poll_detect)
            return
        if found:
            self.path_var.set(found)  # trace 가 검증까지 돌린다
        else:
            self._set_status(
                "게임 폴더를 직접 골라 주세요.",
                COLOR_MUTED,
                "자동으로 찾지 못했어요. [찾아보기] 를 눌러 게임이 설치된 폴더를 골라 주세요.",
            )
            self._set_next(False)

    def _browse(self):
        start = _clean_path(self.path_var.get())
        if not start or not Path(start).is_dir():
            start = str(Path.home())
        picked = filedialog.askdirectory(
            parent=self.root, title="게임 폴더 선택", initialdir=start, mustexist=True
        )
        if picked:
            self.path_var.set(os.path.normpath(picked))

    def _on_path_changed(self, *_args):
        if not self._on_step2 or self.status_lbl is None:
            return
        try:
            if not self.status_lbl.winfo_exists():
                return
        except tk.TclError:
            return

        raw = _clean_path(self.path_var.get())
        if not raw:
            self._set_status("게임 폴더를 직접 골라 주세요.", COLOR_MUTED, "")
            self._set_next(False)
            return

        ok, why = validate_game(raw, self.manifest)
        if ok:
            self._set_status("게임을 찾았어요", COLOR_OK, why)
        else:
            self._set_status("이 폴더가 아닌 것 같아요", COLOR_BAD, why)
        self._set_next(ok)

    def _set_status(self, text, color, detail):
        try:
            self.status_lbl.configure(text=text, foreground=color)
            self.detail_lbl.configure(text=detail)
        except tk.TclError:
            pass

    def _set_next(self, enabled):
        if self.next_btn is None:
            return
        try:
            self.next_btn.state(["!disabled"] if enabled else ["disabled"])
        except tk.TclError:
            pass

    def _go_apply(self):
        raw = _clean_path(self.path_var.get())
        ok, why = validate_game(raw, self.manifest)
        if not ok:
            messagebox.showwarning("폴더를 확인해 주세요", why, parent=self.root)
            return
        p = Path(raw)
        if p.is_file():
            p = p.parent
        self.game_path = str(p)
        self._on_step2 = False
        if self.bepinex is not None:
            self.show_step_bepinex()
        else:
            self.show_step3()

    # ------------------------------------------------- BepInEx 확인 (후킹 전용)

    def show_step_bepinex(self):
        """설치할 것이 무엇인지 미리 알리고 동의를 받는다.

        모드 로더를 넣는 일은 사람들이 "게임에 뭘 깐다"고 느끼는 지점이고,
        실제로 백신이 winhttp.dll 을 물고 늘어지는 일이 잦다. 적용이 끝난 뒤에
        경고창을 보면 패치를 의심하게 되므로, 그 전에 말해 둔다.
        """
        game = Path(self.game_path)
        state = installed_flavor(game, self.bepinex)
        self.bep_present = state != "none"
        self._head(
            "bepinex",
            "같이 설치되는 것",
            "한글패치를 게임에 붙이려면 BepInEx 라는 프로그램이 필요해서 같이 설치해요.",
        )
        self._clear(self.body)

        if state == "other":
            # 여기서 넘어가면 적용은 '성공'했는데 한글이 안 나온다. 그전에 막는다.
            ttk.Label(
                self.body,
                text="지금 들어 있는 BepInEx 는 이 한글패치와 종류가 달라요",
                font=self.f_bold,
                foreground=COLOR_BAD,
            ).pack(anchor="w")
            for t in (
                "이 한글패치에는 %s 가 필요해요." % self.bepinex["flavor_label"],
                "다른 모드 때문에 넣어 두신 거라면, 아쉽지만 그 모드와 이 한글패치는 같이 쓸 수 없어요.",
                "게임 폴더에서 BepInEx 폴더와 winhttp.dll 을 지운 다음, 이 설치 프로그램을 다시 실행하면 돼요.",
            ):
                ttk.Label(
                    self.body, text="· " + t, justify="left", wraplength=WIN_W - 70
                ).pack(anchor="w", pady=(8, 0))
            self.bep_ready = False
        elif state == "match":
            ttk.Label(
                self.body,
                text="BepInEx 가 이미 들어 있어요",
                font=self.f_bold,
                foreground=COLOR_OK,
            ).pack(anchor="w")
            ttk.Label(
                self.body,
                text=(
                    "다른 모드를 쓰고 계신 것 같아요. 있는 건 그대로 두고 "
                    "한글패치 파일만 넣을게요.\n쓰시던 모드는 건드리지 않아요."
                ),
                justify="left",
                wraplength=WIN_W - 60,
            ).pack(anchor="w", pady=(6, 0))
            if eula_info(self.manifest) is not None:
                # 이 사람에게도 설정 파일은 고친다. 말없이 하면 안 된다.
                ttk.Label(
                    self.body,
                    text="· " + EULA_NOTICE,
                    justify="left",
                    wraplength=WIN_W - 70,
                ).pack(anchor="w", pady=(10, 0))
            # 새로 깔 것이 없으니 동의를 받을 이유도 없다
            self.bep_ready = True
        else:
            ver = self.bepinex["version"]
            size = _bepinex_zip_mb(HERE, self.bepinex)
            title = (
                "BepInEx %s 를 같이 설치해요 (약 %sMB)" % (ver, size)
                if ver
                else "BepInEx 를 같이 설치해요 (약 %sMB)" % size
            )
            ttk.Label(self.body, text=title, font=self.f_bold).pack(anchor="w")
            bullets = [
                "BepInEx 는 게임에 모드를 붙일 때 널리 쓰는 프로그램이에요. 게임 파일을 고치지는 않아요.",
                "백신이 winhttp.dll 파일을 경고할 수 있어요. 잘못 잡는 것이니 '허용' 해 주세요.",
                "지우고 싶으면 게임 폴더에서 BepInEx 폴더, winhttp.dll, doorstop_config.ini 를 지우면 돼요.",
            ]
            if eula_info(self.manifest) is not None:
                bullets.append(EULA_NOTICE)
            for t in bullets:
                ttk.Label(
                    self.body,
                    text="· " + t,
                    justify="left",
                    wraplength=WIN_W - 70,
                ).pack(anchor="w", pady=(8, 0))

            self.bep_ready = False
            self.agree_var = tk.BooleanVar(value=False)
            ttk.Checkbutton(
                self.body,
                text="확인했어요. 이대로 설치할게요.",
                variable=self.agree_var,
                command=self._on_agree,
            ).pack(anchor="w", pady=(16, 0))

        btns = self._buttons(
            [
                ("< 이전", self.show_step2, False),
                ("취소", self._on_close, False),
                ("다음 >", self._go_install, True),
            ]
        )
        self.next_btn = btns[2]
        self._set_next(self.bep_ready)
        # 안내가 한 줄 늘면 기본 창 높이(460)를 넘겨 [다음] 이 화면 밖으로 밀린다.
        self._grow_to_fit()

    def _on_agree(self):
        self.bep_ready = bool(self.agree_var.get())
        self._set_next(self.bep_ready)

    def _go_install(self):
        if not self.bep_ready:
            messagebox.showwarning(
                "확인이 필요해요",
                "아래 확인란에 체크해 주셔야 설치를 이어갈 수 있어요.",
                parent=self.root,
            )
            return
        self.show_step3()

    # ------------------------------------------------------------ 3단계

    def show_step3(self):
        bep = self.bepinex is not None
        if bep:
            self._head("apply", "설치하는 중이에요", "게임 폴더에 파일을 넣고 있어요. 잠시만 기다려 주세요.")
        else:
            self._head("apply", "적용 중입니다", "게임 파일을 바꾸고 있습니다. 잠시만 기다려주세요.")
        self._clear(self.body)

        self.pb = ttk.Progressbar(self.body, orient="horizontal", mode="determinate", maximum=100)
        self.pb.pack(fill="x")
        self.pb["value"] = 5

        first = "파일을 넣는 중이에요..." if bep else "게임 파일을 읽는 중입니다..."
        self.task_lbl = ttk.Label(self.body, text=first, font=self.f_bold)
        self.task_lbl.pack(anchor="w", pady=(10, 10))

        wrap, self.log_box = self._log_widget(self.body, height=9)
        wrap.pack(fill="both", expand=True)

        if bep:
            caution = "혹시 중간에 멈추더라도 게임은 원래대로 켜져요."
        else:
            caution = (
                "중간에 멈출 수 없습니다 — 번들을 다시 쓰는 도중에 끊으면 게임 파일이 "
                "반쯤 덮인 상태로 남아 게임이 실행되지 않습니다."
            )
        ttk.Label(
            self.body,
            text=caution,
            foreground=COLOR_MUTED,
            font=self.f_small,
            wraplength=WIN_W - 60,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

        self._buttons([("적용 중..." if not bep else "설치 중...", None, False)])

        # 진행률은 정확히 알 수 없다. 적용기가 뱉는 줄 수로 어림잡되, 끝나기 전에는
        # 절대 100% 로 보이지 않게 95% 에서 멈춘다.
        if bep:
            self._expect = 7 if eula_info(self.manifest) is not None else 6
        else:
            fonts = len(self.manifest.get("font_bundles") or [])
            credit = 1 if (self.manifest.get("credit") or {}).get("overlay") else 0
            self._expect = max(4, min(12, 3 + fonts + credit))
        self._logged = 0
        self.busy = True

        game = self.game_path
        work = self._work_bepinex if bep else self._work
        threading.Thread(target=work, args=(game,), daemon=True).start()
        self.root.after(50, self._pump)

    def _work_bepinex(self, game):
        """워커 스레드(후킹 방식). 위젯은 건드리지 않고 큐에만 넣는다."""

        def log(line):
            self.queue.put(("log", str(line)))

        try:
            log("게임 폴더: %s" % game)
            code = install_bepinex(Path(game), HERE, self.manifest, log)
            if code == 0:
                self.queue.put(("done", ""))
            else:
                self.queue.put(
                    ("fail", "설치가 되지 않았어요. 아래 기록의 마지막 줄에 이유가 적혀 있어요.")
                )
        except Exception as exc:
            for line in traceback.format_exc().splitlines():
                self.queue.put(("log", line))
            self.queue.put(("fail", "%s: %s" % (type(exc).__name__, exc)))

    def _work(self, game):
        """워커 스레드. 여기서는 위젯을 절대 건드리지 않는다 — 큐에만 넣는다."""
        writer = _QueueWriter(self.queue)
        try:
            apply_patch = _load_applier()
            self.queue.put(("log", "게임 폴더: %s" % game))
            with contextlib.redirect_stdout(writer):
                code = apply_patch(Path(game), HERE, self.manifest)
            writer.flush()
            if code == 0:
                self.queue.put(("done", ""))
            else:
                self.queue.put(
                    ("fail", "적용에 실패했습니다. 아래 기록의 마지막 줄을 확인해주세요.")
                )
        except Exception as exc:
            try:
                writer.flush()
            except Exception:
                pass
            # 트레이스백을 그냥 잃어버리면 제보를 받아도 원인을 알 수 없다
            for line in traceback.format_exc().splitlines():
                self.queue.put(("log", line))
            self.queue.put(("fail", "%s: %s" % (type(exc).__name__, exc)))

    def _pump(self):
        """UI 스레드. 큐를 비우면서 화면을 갱신한다."""
        done = None
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "log":
                    if payload:
                        self._log(payload)
                        self._logged += 1
                        self._bump(payload)
                else:
                    done = (kind, payload)
        except queue.Empty:
            pass

        if done is None:
            if self.busy:
                self.root.after(50, self._pump)
            return

        self.busy = False
        kind, payload = done
        try:
            self.pb["value"] = 100
        except tk.TclError:
            pass
        if kind == "done":
            self.show_step4(True, "")
        else:
            self.show_step4(False, payload)

    def _bump(self, line):
        pct = min(95, 5 + int(90.0 * self._logged / self._expect))
        try:
            self.pb["value"] = pct
            short = line.strip()
            if short and not short.startswith(("Traceback", "  File ")):
                self.task_lbl.configure(text=short[:80])
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 4단계

    def show_step4(self, ok, message):
        bep = self.bepinex is not None
        self.result_ok = ok
        self._clear(self.body)
        if ok:
            if bep and _is_wine():
                # 리눅스에서는 파일만 넣어서는 안 나온다. 아래 안내가 남았다.
                sub = "아래 한 줄까지 넣어야 한글로 나와요."
            elif bep or rpgmaker_info(self.manifest) is not None:
                # RPG Maker 플러그인 방식은 언어 설정이 없다. 본문(_fill_success_rpgmaker)도
                # "언어 설정은 따로 없어요" 라고 말하는데, 부제만 고르라고 하면 서로 어긋난다.
                sub = "이제 게임을 켜면 한글로 나와요."
            else:
                sub = "게임을 실행해 한국어를 선택하세요."
            self._head("done", "설치가 끝났어요", sub, COLOR_OK)
            self._fill_success()
        else:
            sub = (
                "게임 폴더는 그대로예요. 게임은 원래대로 켜져요."
                if bep
                else "게임 파일은 원래대로 되돌릴 수 있습니다."
            )
            self._head("done", "설치하지 못했어요", sub, COLOR_BAD)
            self._fill_failure(message)
        # 줄이 늘어난 화면에서 [닫기] 가 창 밖으로 밀리지 않게 한다.
        self._grow_to_fit()

    def _fill_success(self):
        if self.bepinex is not None:
            self._fill_success_bepinex()
            return
        if rpgmaker_info(self.manifest) is not None:
            self._fill_success_rpgmaker()
            return

        m = self.manifest
        lines = ["번역 %s개를 게임에 넣었습니다." % format(int(m.get("count") or 0), ",")]
        if m.get("font_files") or m.get("font_bundles"):
            lines.append("한글 글꼴을 게임 폰트 에셋에 넣었습니다.")
        if (m.get("credit") or {}).get("overlay"):
            lines.append("메인화면에 제작자 표기를 넣었습니다.")
        lines.append("원본은 다음 폴더에 백업했습니다:")
        for t in lines:
            ttk.Label(self.body, text="· " + t, justify="left", wraplength=WIN_W - 60).pack(
                anchor="w", pady=1
            )
        ttk.Label(
            self.body,
            text="   %s" % (Path(self.game_path) / "patch_backup"),
            foreground=COLOR_MUTED,
            font=self.f_small,
            wraplength=WIN_W - 60,
            justify="left",
        ).pack(anchor="w")

        ttk.Separator(self.body).pack(fill="x", pady=12)

        if m.get("strategy") == "file_patch_slot":
            slot = m.get("slot_label") or m.get("slot_locale") or "다른 언어"
            how = (
                "게임 옵션 → 언어에서 [%s] 을(를) 고르세요.\n"
                "한국어 항목이 게임에 없어서, 쓰지 않는 언어 자리를 빌려 한국어를 넣었습니다.\n"
                "그 언어를 고르면 한국어로 나옵니다." % slot
            )
        else:
            how = "게임 옵션 → 언어에서 [한국어] 를 고르세요."
        ttk.Label(self.body, text="언어 선택 방법", font=self.f_bold).pack(anchor="w")
        ttk.Label(
            self.body, text=how, justify="left", wraplength=WIN_W - 60
        ).pack(anchor="w", pady=(4, 0))

        self._buttons(
            [
                ("게임 폴더 열기", self._open_game_dir, False),
                ("닫기", self._finish, True),
            ]
        )

    def _fill_success_rpgmaker(self):
        m = self.manifest
        rm = rpgmaker_info(m) or {}
        lines = ["번역 %s개를 플러그인(js/plugins/%s.js)으로 넣었습니다." % (
            format(int(m.get("count") or 0), ","), rm.get("plugin_name") or "HangulPatch")]
        if rm.get("font"):
            lines.append("한글 글꼴을 게임의 fonts 폴더에 넣었습니다.")
        lines.append("js/plugins.js 에 플러그인을 등록했습니다. 원본은 다음 폴더에 백업했습니다:")
        for t in lines:
            ttk.Label(self.body, text="· " + t, justify="left", wraplength=WIN_W - 60).pack(
                anchor="w", pady=1
            )
        ttk.Label(
            self.body,
            text="   %s" % (Path(self.game_path) / "patch_backup"),
            foreground=COLOR_MUTED,
            font=self.f_small,
            wraplength=WIN_W - 60,
            justify="left",
        ).pack(anchor="w")

        ttk.Separator(self.body).pack(fill="x", pady=12)

        ttk.Label(self.body, text="이제 어떻게 하면 되나요?", font=self.f_bold).pack(anchor="w")
        ttk.Label(
            self.body,
            text=(
                "평소처럼 게임을 켜면 바로 한국어로 나와요. 언어 설정은 따로 없어요.\n"
                "게임이 업데이트된 뒤 전부 %s로 돌아오면 이 설치기를 한 번 더 실행하면 돼요.\n"
                "되돌리려면 함께 들어 있는 restore.py 를 실행하세요." % _source_lang_name(m)
            ),
            justify="left",
            wraplength=WIN_W - 60,
        ).pack(anchor="w", pady=(4, 0))

        self._buttons(
            [
                ("게임 폴더 열기", self._open_game_dir, False),
                ("닫기", self._finish, True),
            ]
        )

    def _fill_success_bepinex(self):
        m = self.manifest
        name = self.bepinex["plugin_name"]

        lines = ["한글 번역 %s개를 게임 폴더에 넣었어요." % format(int(m.get("count") or 0), ",")]
        if self.bep_present:
            lines.append("원래 있던 BepInEx 와 모드는 그대로 두었어요.")
        elif self.bepinex["version"]:
            lines.append("BepInEx %s 도 같이 설치했어요." % self.bepinex["version"])
        else:
            lines.append("BepInEx 도 같이 설치했어요.")
        if any(EULA_DONE in ln for ln in self.log_lines):
            lines.append("게임 이용약관 창은 뜨지 않게 해 뒀어요. 안 그러면 처음 켤 때 꺼지거든요.")
        elif eula_info(m) is not None:
            lines.append(
                "게임 이용약관 창은 손대지 못했어요. 게임이 처음 켤 때 꺼지면, "
                "한글패치를 지우고 게임을 한 번 켜서 약관에 동의한 뒤 다시 설치해 주세요."
            )
        for t in lines:
            ttk.Label(self.body, text="· " + t, justify="left", wraplength=WIN_W - 60).pack(
                anchor="w", pady=1
            )
        ttk.Label(
            self.body,
            text="   설치한 파일 목록: BepInEx\\plugins\\%s\\installed_files.txt" % name,
            foreground=COLOR_MUTED,
            font=self.f_small,
            wraplength=WIN_W - 60,
            justify="left",
        ).pack(anchor="w")

        ttk.Separator(self.body).pack(fill="x", pady=12)

        # 리눅스에서는 이 블록을 **대신한다**. 덧붙이면 창 밖으로 밀려 [닫기] 를
        # 누를 수 없고, 내용도 절반은 거짓말이 된다 — 실행 옵션을 넣기 전까지는
        # '그냥 실행하면 됩니다' 가 성립하지 않는다.
        if _is_wine():
            self._fill_linux_step()
            return

        ttk.Label(self.body, text="이제 어떻게 하면 되나요?", font=self.f_bold).pack(anchor="w")
        ttk.Label(
            self.body,
            text=(
                "평소처럼 게임을 켜면 돼요. 언어 설정은 따로 안 바꿔도 돼요.\n"
                "처음 켤 때는 게임 화면이 뜨기까지 1~2분 정도 걸릴 수 있어요. 기다리면 시작돼요.\n"
                "한글이 안 나오면 게임 폴더의 BepInEx\\LogOutput.log 파일을 한글패치 받은 곳에 올려 주세요."
            ),
            justify="left",
            wraplength=WIN_W - 60,
        ).pack(anchor="w", pady=(4, 0))

        self._buttons(
            [
                ("게임 폴더 열기", self._open_game_dir, False),
                ("닫기", self._finish, True),
            ]
        )

    # -------------------------------------------- 리눅스(스팀덱) 추가 안내

    def _fill_linux_step(self):
        """실행 옵션 한 줄을 클립보드에 올려주고, 붙여넣는 자리를 알려준다.

        완료 화면에서 창을 바로 닫지 못하게 만드는 게 핵심이다. X11 클립보드는
        복사한 프로세스가 살아 있는 동안만 확실하고, 게임 모드에는 그걸 대신
        받아줄 클립보드 매니저가 없다.
        """
        where = "스팀덱" if _is_steamdeck() else "리눅스"
        option = self._launch_option()
        notes = _write_linux_note(option)

        ttk.Label(
            self.body,
            text="%s에서는 한 가지가 더 필요합니다" % where,
            font=self.f_bold,
            foreground=COLOR_ACCENT,
        ).pack(anchor="w")
        if eula_info(self.manifest) is not None:
            # 여기서는 게임 프리픽스에 손을 못 대서 약관 창을 대신 넘기지 못했다.
            ttk.Label(
                self.body,
                text=EULA_LINUX,
                justify="left",
                wraplength=WIN_W - 60,
                foreground=COLOR_BAD,
            ).pack(anchor="w", pady=(6, 0))
        ttk.Label(
            self.body,
            text=(
                "Wine 은 게임 폴더의 winhttp.dll 보다 자기 것을 먼저 씁니다.\n"
                "그래서 아래 한 줄을 게임 실행 옵션에 넣어야 번역이 나옵니다."
                if option == LINUX_LAUNCH_OPTION
                else "리눅스 빌드는 run_bepinex.sh 가 게임을 대신 띄웁니다.\n"
                     "그래서 아래 한 줄을 게임 실행 옵션에 넣어야 번역이 나옵니다."
            ),
            justify="left",
            wraplength=WIN_W - 60,
        ).pack(anchor="w", pady=(4, 6))

        # readonly Entry 라야 클립보드가 실패해도 손으로 긁어 복사할 수 있다.
        var = tk.StringVar(value=option)
        tk.Entry(
            self.body,
            textvariable=var,
            state="readonly",
            readonlybackground=COLOR_PANEL,
            foreground=COLOR_TEXT,
            selectbackground=COLOR_ACCENT_DIM,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_LINE,
            highlightcolor=COLOR_LINE,
            font=self.f_small,
        ).pack(fill="x", ipady=5)

        self.copy_status = ttk.Label(
            self.body, text="", font=self.f_small, foreground=COLOR_MUTED
        )
        self.copy_status.pack(anchor="w", pady=(5, 0))

        ttk.Label(
            self.body,
            text=(
                "스팀 → %s 우클릭 → 속성 → 일반 → 실행 옵션 에 붙여넣으세요 (Ctrl+V)." % APP_NAME
            ),
            justify="left",
            wraplength=WIN_W - 60,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            self.body,
            text="붙여넣기 전에 이 창을 닫지 마세요 — 닫으면 복사한 내용이 사라질 수 있습니다.",
            justify="left",
            wraplength=WIN_W - 60,
            foreground=COLOR_BAD,
        ).pack(anchor="w", pady=(2, 0))

        if notes:
            # 전체 경로를 그대로 박으면 두 줄로 접히면서 아래 버튼을 밀어낸다.
            # 어차피 사람이 찾아갈 곳은 '데스크톱' 아니면 '이 폴더' 둘 중 하나다.
            spot = "데스크톱" if notes[0].parent.name == "Desktop" else "이 패치 폴더"
            ttk.Label(
                self.body,
                text="같은 내용을 %s의 %s 에도 적어 두었습니다." % (spot, LINUX_NOTE_NAME),
                font=self.f_small,
                foreground=COLOR_MUTED,
                justify="left",
                wraplength=WIN_W - 60,
            ).pack(anchor="w", pady=(6, 0))

        self._copy_launch_option()
        self._buttons(
            [
                ("다시 복사", self._copy_launch_option, False),
                ("닫기", self._finish, True),
            ]
        )
        self._grow_to_fit()

    def _grow_to_fit(self):
        """내용이 창보다 길면 창을 늘린다.

        창 높이가 WIN_H 로 고정돼 있어서, 안내가 한 줄만 길어져도 아래 버튼이
        화면 밖으로 밀려 [닫기] 를 누를 수 없게 된다. 덱의 데스크톱 모드는
        세로가 800px 이라 여유가 없어서 특히 잘 밟는다.
        """
        try:
            self.root.update_idletasks()
            need = self.root.winfo_reqheight()
            if need <= self.root.winfo_height():
                return
            h = min(need, max(480, self.root.winfo_screenheight() - 120))
            y = max(0, min(self.root.winfo_y(), self.root.winfo_screenheight() - h - 60))
            self.root.geometry("%dx%d+%d+%d" % (WIN_W, h, self.root.winfo_x(), y))
        except tk.TclError:
            pass

    def _launch_option(self):
        """이 게임 폴더에 맞는 실행 옵션. 윈도우 빌드와 리눅스 빌드가 서로 다르다."""
        return launch_option_for(_clean_path(self.path_var.get()), self.manifest)

    def _copy_launch_option(self):
        ok = _set_clipboard(self._launch_option())
        label = getattr(self, "copy_status", None)
        if label is None:
            return
        try:
            if ok:
                label.configure(text="클립보드에 복사했습니다.", foreground=COLOR_OK)
            else:
                label.configure(
                    text="클립보드에 복사하지 못했습니다 — 위 칸의 글자를 직접 긁어 복사해주세요.",
                    foreground=COLOR_BAD,
                )
        except tk.TclError:
            pass

    def _fill_failure(self, message):
        ttk.Label(
            self.body,
            text=message or "무슨 문제인지 알 수 없어요.",
            foreground=COLOR_BAD,
            wraplength=WIN_W - 60,
            justify="left",
        ).pack(anchor="w")
        if self.bepinex is not None:
            after = (
                "게임은 원래대로 켜져요.\n"
                "게임이 켜져 있으면 파일을 넣을 수 없어요. 게임을 끄고 다시 실행해 주세요."
            )
        else:
            after = (
                "원본은 게임 폴더의 patch_backup 폴더에 그대로 있습니다.\n"
                "restore.py 로 되돌리거나, 스팀의 [게임 파일 무결성 검사] 를 돌리면 복구됩니다."
            )
        ttk.Label(
            self.body,
            text=after,
            justify="left",
            wraplength=WIN_W - 60,
        ).pack(anchor="w", pady=(10, 10))

        wrap, self.log_box = self._log_widget(self.body, height=9)
        wrap.pack(fill="both", expand=True)
        self.log_box.configure(state="normal")
        self.log_box.insert("end", "\n".join(self.log_lines) + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

        self._buttons(
            [
                ("기록 복사", self._copy_log, False),
                ("닫기", self._finish, True),
            ]
        )

    def _copy_log(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(self.log_lines))
            messagebox.showinfo(
                "복사했어요", "기록을 복사했어요. 한글패치를 받은 곳에 붙여넣어 알려 주세요.",
                parent=self.root,
            )
        except tk.TclError:
            pass

    def _open_game_dir(self):
        target = self.game_path
        if not target:
            return
        try:
            os.startfile(target)  # 윈도우 전용 — 이 배포물은 윈도우 게임용이다
        except (AttributeError, OSError) as exc:
            messagebox.showinfo("게임 폴더", "%s\n\n(폴더를 열지 못했습니다: %s)" % (target, exc),
                                parent=self.root)

    # ------------------------------------------------------------ 종료

    def _finish(self):
        self.root.destroy()

    def _on_close(self):
        if self.busy:
            if self.bepinex is not None:
                title, why = "설치하는 중이에요", "지금 창을 닫으면 파일이 덜 들어간 채로 남아요."
            else:
                title, why = "적용 중입니다", "지금 창을 닫으면 게임 파일이 반쯤 덮인 상태로 남습니다."
            messagebox.showwarning(
                title, why + "\n끝날 때까지 잠시만 기다려 주세요.", parent=self.root
            )
            return
        self.root.destroy()


# ---------------------------------------------------------------- 진입점


def _load_manifest():
    """(manifest, 오류 문구). 오류가 있으면 manifest 는 None."""
    path = HERE / "manifest.json"
    if not path.is_file():
        return None, (
            "manifest.json 을 찾지 못했습니다.\n\n%s\n\n"
            "압축을 푼 배포물 폴더 안에서, 다른 파일들과 같은 자리에 두고 실행하세요." % HERE
        )
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except (OSError, ValueError) as exc:
        return None, "manifest.json 을 읽지 못했습니다: %s" % exc


def _center(root):
    root.update_idletasks()
    # 배너가 깔리면 그만큼 본문이 눌린다. 창을 같이 키워야 아래 버튼이
    # 화면 밖으로 밀려나지 않는다.
    # BANNER_H 는 배너를 실제로 깔았을 때만 0 이 아니다 (_make_banner 가 채운다).
    # 파일이 있는지로 판단하면, 그림을 못 읽어 배너가 안 깔린 경우에도 창만
    # 그만큼 길어져 아래가 텅 빈다.
    h = WIN_H + BANNER_H
    try:
        x = (root.winfo_screenwidth() - WIN_W) // 2
        y = max(0, (root.winfo_screenheight() - h) // 3)
    except tk.TclError:
        x = y = 100
    root.geometry("%dx%d+%d+%d" % (WIN_W, h, x, y))
    root.minsize(600, 420)


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    initial = _clean_path(args[0]) if args else ""

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        # 화면이 없는 환경 — 콘솔판(apply.py)을 쓰라고 알린다
        sys.stderr.write("창을 띄우지 못했습니다: %s\n" % exc)
        sys.stderr.write("apply.py 로 적용해보세요.\n")
        return 1

    root.withdraw()
    # 게임 톤으로 맞춘다. 실패해도 창은 떠야 하므로 조용히 넘어간다
    # (테마가 없으면 tkinter 기본 모양으로 뜰 뿐이다).
    try:
        apply_theme(root)
    except Exception:
        pass

    manifest, err = _load_manifest()
    if err:
        messagebox.showerror("한글패치 설치", err)
        root.destroy()
        return 1

    try:
        wiz = Wizard(root, manifest, initial)
    except Exception:
        messagebox.showerror("한글패치 설치", "설치 창을 열지 못했습니다.\n\n%s" % traceback.format_exc())
        root.destroy()
        return 1

    _center(root)
    root.deiconify()
    try:
        root.lift()
        root.focus_force()
    except tk.TclError:
        pass
    root.mainloop()
    return 0 if wiz.result_ok else 1


if __name__ == "__main__":
    try:
        rc = main()
    except Exception:
        # 여기까지 온 예외는 보여줄 창도 없다. 그래도 흔적은 남긴다.
        traceback.print_exc()
        try:
            import tkinter.messagebox as _mb

            _mb.showerror("한글패치 설치", traceback.format_exc())
        except Exception:
            pass
        rc = 1
    raise SystemExit(rc)
