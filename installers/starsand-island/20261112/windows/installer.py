# -*- coding: utf-8 -*-
"""스타샌드 아일랜드 한글패치 설치 마법사.

## 무엇을 하나

이 게임에는 개발사가 공식으로 열어 둔 **언어팩(MOD) 통로**가 있다. 게임은 시작할 때
`%USERPROFILE%\\AppData\\LocalLow\\SeedLab\\StarsandIsland\\Mods` 안의 `*.mod.zip` 을 읽어
번역과 글꼴을 입힌다. 대부분의 번역은 그 폴더에 `.mod.zip`을 넣어 적용한다.
번역표 밖의 의뢰 중단 알림 한 줄은 원본 백업 후 게임 메타데이터에서 같은 공간 안에
치환한다. 제거할 때 해시가 설치 직후와 일치하는 경우만 원본을 복원한다.

그 밖에 사람이 헤맬 만한 세 가지를 같이 챙긴다(모두 되돌릴 수 있게 기록한다).

1. **다른 언어팩** — 다른 한글패치가 같은 영어 자리를 덮고 있으면 어느 쪽이 나올지 알 수 없다.
   고르면 `Mods` 옆의 `Mods_hps_disabled` 로 옮겨 둔다(지우지 않는다).
2. **MOD 모드** — 게임 설정에서 MOD 모드를 꺼 두었으면(`Mods\\mod_mode.json` 의 Enabled=false)
   번역을 아예 안 읽는다. 켜 둔다.
3. **글자 언어** — 한글패치는 영어 자리에 들어간다. 게임 글자 언어가 일본어·중국어로 돼 있으면
   한글이 안 보이므로 `steam\\<계정>\\global_setting.json` 의 TextLanguage 를 en 으로 바꾼다.
   게임 목록에는 "[M] 한국어" 로 보인다.

## 왜 tkinter + 스레드 + 큐인가

받는 사람 PC 에 무엇이 깔려 있는지 모른다. tkinter 는 파이썬 표준 라이브러리라 exe 가 작다.
파일 작업은 워커 스레드에서 돌리고, 워커는 큐에 메시지만 넣는다 — tkinter 위젯은 만든
스레드에서만 만져야 해서다(한글패치 스튜디오 build/wizard.py 와 같은 이유).

기록 파일: `...\\StarsandIsland\\hps-starsand-ko-install.json` (Mods 밖 — 게임이 읽지 않는 자리).
"""

import ctypes
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
import zipfile
from pathlib import Path
import code_patch

APP_TITLE = "스타샌드 아일랜드 한글패치 설치"
GAME = "스타샌드 아일랜드"
MOD_ID = "HPS-STARSAND-ISLAND-KOREAN"
MOD_FILE = MOD_ID + ".mod.zip"
STATE_FILE = "hps-starsand-ko-install.json"
DISABLED_DIR = "Mods_hps_disabled"
GAME_EXE = "StarsandIsland.exe"
STEAM_DIR = "StarsandIsland"
LANG_NAMES = {"en": "영어", "ja": "일본어", "zh-cn": "중국어 간체", "zh-hk": "중국어 번체", "zh-tw": "중국어 번체"}

FROZEN = getattr(sys, "frozen", False)
#: 배포 폴더 — exe 가 놓인 곳. onefile exe 는 임시 폴더(_MEIPASS)에서 돌기 때문에 __file__ 을 보면 안 된다.
HERE = Path(sys.executable if FROZEN else __file__).resolve().parent
#: exe 안에 같이 싼 것(배너·manifest) — onefile 이면 _MEIPASS, 소스로 돌면 이 폴더.
BUNDLE = Path(getattr(sys, "_MEIPASS", HERE))


# ================================================================ 경로

def local_low() -> Path:
    """%USERPROFILE%\\AppData\\LocalLow — 사용자 폴더를 옮긴 PC 도 있어 알려진 폴더 API 로 먼저 묻는다."""
    override = os.environ.get("HPS_STARSAND_LOCALLOW")  # 시험용
    if override:
        return Path(override)
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
        # FOLDERID_LocalAppDataLow {A520A1A4-1780-4FF6-BD18-167343C5AF16}
        g = GUID(0xA520A1A4, 0x1780, 0x4FF6, (ctypes.c_ubyte * 8)(0xBD, 0x18, 0x16, 0x73, 0x43, 0xC5, 0xAF, 0x16))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            path = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            if path:
                return Path(path)
    except Exception:
        pass
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "AppData" / "LocalLow"


def data_dir() -> Path:
    return local_low() / "SeedLab" / "StarsandIsland"


def mods_dir() -> Path:
    return data_dir() / "Mods"


def state_path() -> Path:
    return data_dir() / STATE_FILE


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> dict:
    for base in (BUNDLE, HERE):
        p = base / "manifest.json"
        if p.is_file():
            return json.loads(p.read_text("utf-8"))
    return {}


def payload() -> Path:
    return HERE / MOD_FILE


# ================================================================ 게임 찾기 (안내용)

def steam_libraries():
    roots = []
    try:
        import winreg
        for hive, sub, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(hive, sub) as k:
                    roots.append(Path(winreg.QueryValueEx(k, name)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    out = []
    for r in roots:
        if r not in out:
            out.append(r)
        vdf = r / "steamapps" / "libraryfolders.vdf"
        try:
            import re
            for s in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8", errors="replace")):
                p = Path(s.replace("\\\\", "\\"))
                if p not in out:
                    out.append(p)
        except OSError:
            pass
    return out


def find_game() -> str:
    override = os.environ.get("HPS_STARSAND_GAME")
    if override:
        return override
    for lib in steam_libraries():
        p = lib / "steamapps" / "common" / STEAM_DIR
        if (p / GAME_EXE).is_file():
            return str(p)
    return ""


def game_running() -> bool:
    try:
        flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW — 창 없는 exe 에서 콘솔이 번쩍이지 않게
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + GAME_EXE, "/NH"], capture_output=True,
                             text=True, errors="replace", creationflags=flags, timeout=15).stdout
        return GAME_EXE.lower() in out.lower()
    except Exception:
        return False


# ================================================================ Mods 폴더 살피기

def read_mod_json(p: Path):
    """Mods 안의 항목 하나(zip 이나 폴더)에서 mod.json 을 읽는다. 못 읽으면 None."""
    try:
        if p.is_file() and p.name.lower().endswith(".zip"):
            with zipfile.ZipFile(p) as z:
                names = z.namelist()
                top = [n for n in names if n.lower() == "mod.json"] or [n for n in names if n.lower().endswith("/mod.json") and n.count("/") == 1]
                if not top:
                    return None, names
                return json.loads(z.read(top[0]).decode("utf-8-sig")), names
        if p.is_dir() and (p / "mod.json").is_file():
            names = [str(q.relative_to(p)).replace("\\", "/") for q in p.rglob("*") if q.is_file()]
            return json.loads((p / "mod.json").read_text("utf-8-sig")), names
    except Exception:
        return None, []
    return None, []


def scan_mods():
    """(우리 것 목록, 다른 언어팩 목록, 그 밖의 모드 수)."""
    ours, langs, others = [], [], 0
    md = mods_dir()
    if not md.is_dir():
        return ours, langs, others
    for p in sorted(md.iterdir()):
        if p.name.startswith(".") or p.name.lower() == "mod_mode.json":
            continue
        m, names = read_mod_json(p)
        if m is None:
            continue
        if str(m.get("ModId", "")).upper() == MOD_ID:
            ours.append({"path": str(p), "version": str(m.get("ModVersion", ""))})
            continue
        ext = (m.get("Extensions") or {}).get("GameLocalization")
        has_loc = any("/localization/" in ("/" + n.lower()) for n in names)
        if ext or has_loc:
            langs.append({"path": str(p), "name": str(m.get("DisplayName") or m.get("ModId") or p.name)})
        else:
            others += 1
    return ours, langs, others


def mod_mode_state():
    """(파일 경로, 지금 값). 파일이 없으면 값은 None — 게임이 처음 켤 때 알아서 켠 채로 만든다."""
    p = mods_dir() / "mod_mode.json"
    if not p.is_file():
        return p, None
    try:
        return p, bool(json.loads(p.read_text("utf-8-sig")).get("Enabled", True))
    except Exception:
        return p, None


def language_files():
    """계정별 global_setting.json 과 그 안의 글자 언어. [(경로, 값)]"""
    out = []
    root = data_dir() / "steam"
    if not root.is_dir():
        return out
    for p in sorted(root.glob("*/global_setting.json")):
        try:
            d = json.loads(p.read_text("utf-8-sig"))
            out.append((p, str(((d.get("Language") or {}).get("TextLanguage")) or "")))
        except Exception:
            out.append((p, None))
    return out


def load_state():
    p = state_path()
    if p.is_file():
        try:
            return json.loads(p.read_text("utf-8"))
        except Exception:
            return None
    return None


def write_json_atomic(path: Path, obj, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".hps-tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=indent)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def set_text_language(path: Path, value: str):
    d = json.loads(path.read_text("utf-8-sig"))
    d.setdefault("Language", {})["TextLanguage"] = value
    write_json_atomic(path, d)


def set_mod_mode(path: Path, enabled: bool):
    try:
        d = json.loads(path.read_text("utf-8-sig"))
    except Exception:
        d = {}
    d["Enabled"] = bool(enabled)
    write_json_atomic(path, d, indent=4)


# ================================================================ 설치 · 제거

def install(options, log=print):
    """options: move_langs(bool), set_lang(bool). 실패하면 바꾼 것을 되돌리고 예외를 올린다."""
    man = load_manifest()
    src = payload()
    if not src.is_file():
        raise RuntimeError("한글패치 파일(%s)이 이 프로그램 옆에 없어요.\n압축을 전부 푼 폴더에서 실행해 주세요." % MOD_FILE)
    want = man.get("mod_sha256")
    if want and sha256(src) != want:
        raise RuntimeError("한글패치 파일이 손상됐어요. 사이트에서 다시 받아 주세요.")
    if game_running():
        raise RuntimeError("게임이 켜져 있어요. 게임을 끈 다음 다시 눌러 주세요.")

    code_rules = None
    code_game = None
    if man.get("code_patch_sha256"):
        with zipfile.ZipFile(src) as archive:
            raw_rules = archive.read("data/hps/code_strings.json")
        if hashlib.sha256(raw_rules).hexdigest() != man["code_patch_sha256"]:
            raise RuntimeError("알림 번역 데이터가 손상됐어요. 다시 받아 주세요.")
        code_rules = json.loads(raw_rules)
        code_game = options.get("game_dir") or find_game()
        if not code_game or not (Path(code_game) / code_patch.RELATIVE).is_file():
            raise RuntimeError("게임 설치 폴더를 찾지 못해 알림 번역을 넣을 수 없어요. 스팀에서 게임 파일을 확인해 주세요.")

    md = mods_dir()
    md.mkdir(parents=True, exist_ok=True)
    prev = load_state() or {}
    state = {
        "version": man.get("version", ""),
        "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mod_file": str(md / MOD_FILE),
        "mod_sha256": sha256(src),
        # 여러 번 설치해도 처음 상태를 잃지 않게 이전 기록을 이어받는다.
        "moved": list(prev.get("moved", [])),
        "mod_mode_before": prev.get("mod_mode_before", "untouched"),
        "language_before": dict(prev.get("language_before", {})),
    }
    undo = []
    try:
        if code_rules:
            info, changed = code_patch.install(code_game, data_dir() / "CodeStringBackups", code_rules, prev.get("code_patch"))
            state["code_patch"] = info
            if changed:
                undo.append(("codepatch", info))
            log("언어팩 밖의 의뢰 알림도 한국어로 맞췄어요.")
        # 1) 옛 우리 모드(이름이 다른 것) 치우기 — 같은 이름은 아래에서 덮는다.
        #    바로 지우지 않고 이름만 바꿔 두었다가, 설치가 끝나면 지운다(실패하면 되살린다).
        ours, langs, _ = scan_mods()
        stale = []
        for o in ours:
            p = Path(o["path"])
            if p.name != MOD_FILE and p.is_file():
                old = p.with_name(p.name + ".hps-old")
                os.replace(p, old)
                undo.append(("move", str(old), str(p)))
                stale.append(old)

        # 2) 다른 언어팩 옮기기
        if options.get("move_langs") and langs:
            dd = data_dir() / DISABLED_DIR
            dd.mkdir(parents=True, exist_ok=True)
            for l in langs:
                p = Path(l["path"])
                dst = dd / p.name
                if dst.exists():
                    dst = dd / ("%s.%s" % (p.name, uuid.uuid4().hex[:6]))
                shutil.move(str(p), str(dst))
                undo.append(("move", str(dst), str(p)))
                state["moved"].append({"from": str(p), "to": str(dst)})
                log("다른 언어팩을 옆 폴더로 옮겼어요: %s" % p.name)

        # 3) MOD 모드
        mp, enabled = mod_mode_state()
        if enabled is False:
            set_mod_mode(mp, True)
            undo.append(("modmode", str(mp)))
            if state["mod_mode_before"] == "untouched":
                state["mod_mode_before"] = False
            log("꺼져 있던 MOD 모드를 켰어요.")

        # 4) 글자 언어
        if options.get("set_lang"):
            for p, cur in language_files():
                if cur is None:
                    log("언어 설정 파일을 읽지 못해 그대로 뒀어요: %s" % p)
                    continue
                if cur != "en":
                    set_text_language(p, "en")
                    undo.append(("lang", str(p), cur))
                    state["language_before"].setdefault(str(p), cur)
                    log("게임 글자 언어를 한국어로 맞췄어요 (%s → 한국어)." % LANG_NAMES.get(cur, cur))

        # 5) 한글패치 넣기 — 임시 이름으로 복사한 뒤 바꿔 끼운다(반쯤 복사된 파일을 게임이 읽지 않게).
        dst = md / MOD_FILE
        tmp = md / (MOD_FILE + ".hps-new")
        shutil.copyfile(src, tmp)
        if sha256(tmp) != state["mod_sha256"]:
            tmp.unlink()
            raise RuntimeError("복사한 파일이 원본과 달라요. 디스크 공간을 확인해 주세요.")
        os.replace(tmp, dst)
        log("한글패치를 넣었어요: %s" % dst)

        write_json_atomic(state_path(), state)
        for old in stale:
            old.unlink()
            log("예전 한글패치 파일을 지웠어요: %s" % old.name[:-len(".hps-old")])
    except Exception:
        for step in reversed(undo):
            try:
                if step[0] == "move":
                    shutil.move(step[1], step[2])
                elif step[0] == "modmode":
                    set_mod_mode(Path(step[1]), False)
                elif step[0] == "lang":
                    set_text_language(Path(step[1]), step[2])
                elif step[0] == "codepatch":
                    code_patch.rollback(step[1])
            except Exception:
                pass
        raise
    return state


def uninstall(log=print):
    if game_running():
        raise RuntimeError("게임이 켜져 있어요. 게임을 끈 다음 다시 눌러 주세요.")
    st = load_state() or {}
    code_patch.restore(st.get("code_patch"), log=log)
    removed = 0
    ours, _, _ = scan_mods()
    for o in ours:
        p = Path(o["path"])
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
        removed += 1
        log("한글패치를 지웠어요: %s" % p.name)
    for m in st.get("moved", []):
        src, dst = Path(m["to"]), Path(m["from"])
        if src.exists() and not dst.exists():
            shutil.move(str(src), str(dst))
            log("옮겨 뒀던 언어팩을 제자리로 돌렸어요: %s" % dst.name)
    dd = data_dir() / DISABLED_DIR
    if dd.is_dir() and not any(dd.iterdir()):
        dd.rmdir()
    if st.get("mod_mode_before") is False:
        mp, _ = mod_mode_state()
        if mp.is_file():
            set_mod_mode(mp, False)
            log("MOD 모드를 설치 전처럼 껐어요.")
    for p, before in (st.get("language_before") or {}).items():
        p = Path(p)
        try:
            cur = json.loads(p.read_text("utf-8-sig")).get("Language", {}).get("TextLanguage")
        except Exception:
            continue
        if cur == "en":  # 그 사이 사람이 직접 바꿨으면 건드리지 않는다
            set_text_language(p, before)
            log("게임 글자 언어를 설치 전으로 돌렸어요 (%s)." % LANG_NAMES.get(before, before))
    if state_path().is_file():
        state_path().unlink()
    if not removed:
        log("지울 한글패치 파일이 없었어요.")
    return removed


# ================================================================ 화면

import tkinter as tk  # noqa: E402  (위 함수들은 화면 없이도 시험할 수 있게 먼저 둔다)
from tkinter import messagebox, ttk  # noqa: E402

WIN_W = 660
C_BG = "#fbfaf6"
C_PANEL = "#ffffff"
C_TEXT = "#2b2b2b"
C_MUTED = "#6f6a60"
C_ACCENT = "#4f9d52"
C_ACCENT_DARK = "#3e8241"
C_LINE = "#e3dfd4"
C_WARN = "#b5651d"


class Wizard:
    def __init__(self, root):
        self.root = root
        self.man = load_manifest()
        self.events = queue.Queue()
        self.busy = False
        self.qa_stage = 0
        self.qa_buttons = []
        self.move_langs = tk.BooleanVar(value=True)
        self.set_lang = tk.BooleanVar(value=True)
        self.steps = ["intro", "place", "ready", "done"]
        root.title(APP_TITLE)
        root.configure(bg=C_BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Map>", lambda event: self.root.after_idle(self.publish_qa_state)
                  if event.widget is self.root else None, add="+")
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

        st = ttk.Style(root)
        st.theme_use("clam")
        st.configure(".", background=C_BG, foreground=C_TEXT, font=self.f_body)
        st.configure("TFrame", background=C_BG)
        st.configure("TLabel", background=C_BG, foreground=C_TEXT)
        st.configure("TCheckbutton", background=C_BG, foreground=C_TEXT)
        st.map("TCheckbutton", background=[("active", C_BG)])
        st.configure("TSeparator", background=C_LINE)
        st.configure("TButton", padding=(10, 5))
        st.configure("Accent.TButton", background=C_ACCENT, foreground="#ffffff", bordercolor=C_ACCENT_DARK)
        st.map("Accent.TButton", background=[("disabled", "#b9c9b9"), ("active", C_ACCENT_DARK)],
               foreground=[("disabled", "#eef2ee")])
        st.configure("Horizontal.TProgressbar", background=C_ACCENT, troughcolor=C_LINE, bordercolor=C_LINE)

        self.banner_img = None
        self.banner_label = None
        try:
            self.banner_img = tk.PhotoImage(master=root, file=str(BUNDLE / "banner.png"))
            self.banner_label = tk.Label(root, image=self.banner_img, bd=0, bg=C_BG)
            self.banner_label.pack(fill="x")
        except Exception:
            pass
        outer = ttk.Frame(root, padding=(20, 14, 20, 12))
        outer.pack(fill="both", expand=True)
        self.head = ttk.Frame(outer); self.head.columnconfigure(0, weight=1)
        line_top = ttk.Separator(outer)
        self.body = ttk.Frame(outer, padding=(0, 14, 0, 8))
        line_foot = ttk.Separator(outer)
        self.foot = ttk.Frame(outer, padding=(0, 10, 0, 0))
        # 단추 줄을 먼저(아래에) 놓는다 — 창이 작업 영역보다 낮으면 본문이 줄고 단추는 늘 보인다(2026-11-03, README 작업 규칙 15).
        # 만드는 차례(Tab 이동 차례)는 예전 그대로 두고 놓는 차례만 바꾼다.
        self.foot.pack(side="bottom", fill="x")
        line_foot.pack(side="bottom", fill="x")
        self.head.pack(fill="x")
        line_top.pack(fill="x", pady=(12, 0))
        self.body.pack(fill="both", expand=True)
        self.show_intro()
        root.after(80, self.poll)

    # ---------------------------------------------------------------- 부품
    def clear(self, w):
        for c in w.winfo_children():
            c.destroy()

    def header(self, key, title, sub=""):
        self.qa_stage = self.steps.index(key) + 1 if key in self.steps else 0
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
        self.fit()
        self.qa_buttons = [(button, text, primary) for button, (text, _cmd, primary) in
                           zip(made[1:] if left else made, reversed(specs))]
        self.root.after_idle(self.publish_qa_state)
        return made

    def publish_qa_state(self):
        """Read-only stage/button properties for the approved elevated QA controller.

        No command receiver is installed. UIPI still protects this window from
        lower-integrity writes; the controller must own its process job.
        """
        try:
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            user32.GetAncestor.restype = wintypes.HWND
            user32.SetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE]
            hwnd = user32.GetAncestor(self.root.winfo_id(), 2)
            primary = back = 0
            for button, text, is_primary in self.qa_buttons:
                if not button.winfo_exists() or "disabled" in button.state():
                    continue
                if is_primary:
                    primary = button.winfo_id()
                if text == "< 이전":
                    back = button.winfo_id()
            for name, value in [("Version", 1), ("Stage", self.qa_stage),
                                ("Primary", primary), ("Back", back), ("Busy", int(self.busy))]:
                user32.SetPropW(hwnd, "HPS.PatchQA." + name, value)
        except (AttributeError, OSError, tk.TclError):
            pass

    def fit(self):
        """보이는 동안 내용이 창보다 길어지면(긴 오류 글 같은 예외) 그만큼만 늘린다 — 작업 영역은 넘기지 않는다.
        평소 높이는 place() 가 띄우기 전에 정하고, 단추 줄은 아래에 먼저 놓여 창이 낮아도 잘리지 않는다."""
        try:
            if not self.root.winfo_viewable():
                return
            self.root.update_idletasks()
            need = self.root.winfo_reqheight()
            limit = self.workarea()[3] - 48
            if need > self.root.winfo_height() and self.root.winfo_height() < limit:
                self.root.geometry("%dx%d" % (self.root.winfo_width(), min(need, limit)))
        except tk.TclError:
            pass

    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        try:
            from ctypes import wintypes
            rc = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):  # SPI_GETWORKAREA
                return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception:
            pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def place(self):
        """창을 작업 영역 안에 맞춰 띄울 자리·크기를 정한다(띄우기 전, 숨긴 채로).
        화면 배율이 100%보다 크면 Windows 가 창을 배율만큼 키워 작업 영역을 넘고, 고정 크기라 아래 단추가 잘렸다
        (2026-11-03, README 작업 규칙 15). 높이를 작업 영역으로 자르고 크기를 바꿀 수 있게 하며, 그래도 모자라면
        배너(660×201)를 절반으로, 더 모자라면 뺀다. 100% 화면에서는 예전과 같은 크기다."""
        left, top, aw, ah = self.workarea()
        avail = max(1, ah - 48)  # 제목 표시줄·테두리 몫을 남긴다
        need = self.measure()
        if need > avail and self.banner_label is not None:
            self.banner_small = self.banner_img.subsample(2)
            self.banner_label.configure(image=self.banner_small)
            need = self.measure()
            if need > avail:
                self.banner_label.pack_forget()
                need = self.measure()
        w = max(1, min(WIN_W, aw - 16))
        h = max(1, min(need, avail))
        self.h = h
        self.root.minsize(min(w, 520), min(h, 360))
        self.root.resizable(True, True)
        self.root.geometry("%dx%d+%d+%d" % (w, h, left + max(0, (aw - w) // 2), top + max(0, (ah - h) // 3)))

    def measure(self):
        """화면마다 필요한 높이를 재서 가장 큰 값을 돌려준다(창을 띄우기 전, 숨긴 채로).
        주인 지시(2026-09-30): 아래 단추가 잘려 보였고 위아래로 크기가 바뀌었다 —
        가장 긴 화면에 맞춘 높이로 띄운다(작업 영역 안으로 자르고 크기 조절은 막지 않는다 — 2026-11-03). 마지막에 첫 화면으로 돌아온다."""
        need = 0

        def take():
            nonlocal need
            self.root.update_idletasks()
            need = max(need, self.root.winfo_reqheight())

        self.show_place(); take()
        self.show_ready(); take()
        self.show_progress("설치하는 중이에요"); take()
        self.pb.stop()
        self.show_done("done", True, ""); take()
        self.show_intro(); take()
        return need

    def label(self, parent, text, pady=0, **kw):
        kw.setdefault("wraplength", WIN_W - 60)
        kw.setdefault("justify", "left")
        kw = {k: v for k, v in kw.items() if v is not None}
        l = ttk.Label(parent, text=text, **kw)
        l.pack(anchor="w", pady=pady)
        return l

    # ---------------------------------------------------------------- 1단계
    def show_intro(self):
        m = self.man
        self.header("intro", APP_TITLE, "아래 내용을 보고 [다음]을 눌러 주세요.")
        self.clear(self.body)
        grid = ttk.Frame(self.body); grid.pack(fill="x"); grid.columnconfigure(1, weight=1)
        rnd = m.get("tr_round") or 0
        rows = [("게임", GAME),
                ("번역한 문장", "%s개" % format(int(m.get("count") or 0), ",")),
                ("번역 상태", "%d차 검수" % rnd if rnd else "초벌 번역"),
                ("게임 버전", "%s 기준" % m.get("game_version") if m.get("game_version") else "기록 없음"),
                ("배포 번호", m.get("version") or "기록 없음"),
                ("만든 곳", "한글패치 스튜디오 (hangulpatchstudio.com)")]
        for i, (k, v) in enumerate(rows):
            ttk.Label(grid, text=k, foreground=C_MUTED, font=self.f_small).grid(row=i, column=0, sticky="w", pady=3, padx=(0, 16))
            ttk.Label(grid, text=v, font=self.f_bold if i == 0 else self.f_body).grid(row=i, column=1, sticky="w", pady=3)
        ttk.Separator(self.body).pack(fill="x", pady=14)
        self.label(self.body, "공식 언어팩(MOD)에 한글 번역과 글꼴을 넣어요.\n"
                              "중국어로 남던 의뢰 알림도 함께 고치며, 원본은 백업해 두었다가 제거할 때 복원해요.")
        st = load_state()
        ours, _, _ = scan_mods()
        left = None
        if st or ours:
            ver = (st or {}).get("version") or (ours[0]["version"] if ours else "")
            self.label(self.body, "이 컴퓨터에는 한글패치가 이미 설치돼 있어요%s. [다음]을 누르면 이 버전으로 바꿔 넣어요." %
                       (" (%s)" % ver if ver else ""), foreground=C_ACCENT_DARK, pady=(8, 0))
            left = ("한글패치 지우기", self.ask_uninstall)
        self.label(self.body, "게임이 켜져 있다면 먼저 꺼 주세요.", foreground=C_MUTED, font=self.f_small, pady=(8, 0))
        self.buttons([("취소", self.close, False), ("다음 >", self.show_place, True)], left=left)

    # ---------------------------------------------------------------- 2단계
    def show_place(self):
        self.header("place", "한글패치를 넣을 곳", "게임과 언어팩 폴더를 확인해요.")
        self.clear(self.body)
        game = find_game()
        if game:
            self.label(self.body, "게임을 찾았어요.", font=self.f_bold)
            self.label(self.body, game, foreground=C_MUTED, font=self.f_small, pady=(2, 10))
        else:
            self.label(self.body, "스팀에서 게임 폴더를 찾지 못했어요.", font=self.f_bold, foreground=C_WARN)
            self.label(self.body, "그래도 설치할 수 있어요. 한글패치는 게임 폴더가 아니라 아래 언어팩 폴더에 들어가요.",
                       foreground=C_MUTED, font=self.f_small, pady=(2, 10))
        self.label(self.body, "언어팩 폴더", font=self.f_bold)
        row = ttk.Frame(self.body); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=str(mods_dir()), foreground=C_MUTED, font=self.f_small, wraplength=WIN_W - 170,
                  justify="left").pack(side="left", fill="x", expand=True, anchor="w")
        ttk.Button(row, text="폴더 열기", command=self.open_mods).pack(side="right")
        ours, langs, others = scan_mods()
        notes = []
        if ours:
            notes.append("예전에 넣은 한글패치가 있어요. 새 버전으로 바꿔 넣어요.")
        if langs:
            notes.append("다른 언어팩이 %d개 있어요: %s" % (len(langs), ", ".join(l["name"] for l in langs[:3]) + (" 외" if len(langs) > 3 else "")))
        if others:
            notes.append("다른 모드 %d개는 그대로 둬요." % others)
        if not mods_dir().is_dir():
            notes.append("아직 게임을 한 번도 켜지 않았다면 폴더가 없을 수 있어요. 설치할 때 만들어요.")
        for n in notes:
            self.label(self.body, "· " + n, pady=(8, 0))
        self.buttons([("< 이전", self.show_intro, False), ("다음 >", self.show_ready, True)])

    def open_mods(self):
        p = mods_dir() if mods_dir().is_dir() else data_dir()
        try:
            os.startfile(str(p))  # noqa: S606
        except Exception:
            messagebox.showinfo(APP_TITLE, "아직 폴더가 없어요. 설치하면 만들어져요.")

    # ---------------------------------------------------------------- 3단계
    def show_ready(self):
        self.header("ready", "설치 준비가 됐어요", "[설치]를 누르면 아래 일을 해요.")
        self.clear(self.body)
        ours, langs, _ = scan_mods()
        self.label(self.body, "· 한글패치 파일을 언어팩 폴더에 넣어요.")
        _, mm = mod_mode_state()
        if mm is False:
            self.label(self.body, "· 꺼져 있는 MOD 모드를 켜요. (꺼져 있으면 게임이 언어팩을 읽지 않아요)", pady=(6, 0))
        lf = [(p, v) for p, v in language_files() if v and v != "en"]
        if lf:
            names = sorted({LANG_NAMES.get(v, v) for _, v in lf})
            ttk.Checkbutton(self.body, variable=self.set_lang,
                            text="게임 글자 언어를 한국어로 맞춰요 (지금: %s)" % ", ".join(names)).pack(anchor="w", pady=(8, 0))
            self.label(self.body, "한글패치는 게임의 영어 자리에 들어가요. 게임 언어 목록에는 '[M] 한국어'로 보여요.",
                       foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        if langs:
            ttk.Checkbutton(self.body, variable=self.move_langs,
                            text="다른 언어팩 %d개는 옆 폴더(%s)로 옮겨 둬요" % (len(langs), DISABLED_DIR)).pack(anchor="w", pady=(8, 0))
            self.label(self.body, "같은 자리를 덮는 언어팩이 둘이면 어느 쪽이 나올지 알 수 없어요. 지우지 않고 옮기기만 해요.",
                       foreground=C_MUTED, font=self.f_small, pady=(2, 0))
        self.label(self.body, "바꾼 것은 모두 기록해 두고, [한글패치 지우기]로 설치 전처럼 되돌릴 수 있어요.",
                   foreground=C_MUTED, font=self.f_small, pady=(12, 0))
        self.buttons([("< 이전", self.show_place, False), ("설치", self.start_install, True)])

    # ---------------------------------------------------------------- 진행 (단계로 세지 않는다)
    def show_progress(self, title):
        self.header("progress", title, "잠깐이면 끝나요. 창을 닫지 말아 주세요.")
        self.clear(self.body)
        self.pb = ttk.Progressbar(self.body, mode="indeterminate", length=WIN_W - 60)
        self.pb.pack(fill="x"); self.pb.start(12)
        wrap = ttk.Frame(self.body); wrap.pack(fill="both", expand=True, pady=(12, 0))
        self.logbox = tk.Text(wrap, height=7, wrap="word", font=self.f_small, relief="flat", bd=0,
                              bg=C_PANEL, fg=C_TEXT, highlightthickness=1, highlightbackground=C_LINE,
                              padx=8, pady=6, state="disabled")
        self.logbox.pack(fill="both", expand=True)
        self.buttons([("닫기", None, False)])

    def log(self, s):
        self.events.put(("log", s))

    def start_install(self):
        if self.busy:
            return
        if game_running():
            messagebox.showwarning(APP_TITLE, "게임이 켜져 있어요. 게임을 끈 다음 다시 눌러 주세요.")
            return
        self.busy = True
        opts = {"move_langs": self.move_langs.get(), "set_lang": self.set_lang.get()}
        self.show_progress("설치하는 중이에요")

        def work():
            try:
                install(opts, log=self.log)
                self.events.put(("done", True, ""))
            except Exception as e:
                traceback.print_exc()
                self.events.put(("done", False, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def ask_uninstall(self):
        if not messagebox.askyesno(APP_TITLE, "한글패치를 지우고 설치 전처럼 되돌릴까요?\n(옮겨 둔 언어팩과 언어 설정도 되돌려요)"):
            return
        if game_running():
            messagebox.showwarning(APP_TITLE, "게임이 켜져 있어요. 게임을 끈 다음 다시 눌러 주세요.")
            return
        self.busy = True
        self.show_progress("한글패치를 지우는 중이에요")

        def work():
            try:
                uninstall(log=self.log)
                self.events.put(("removed", True, ""))
            except Exception as e:
                self.events.put(("removed", False, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "log":
                    box = getattr(self, "logbox", None)
                    if box is not None and box.winfo_exists():
                        box.configure(state="normal"); box.insert("end", ev[1] + "\n"); box.see("end"); box.configure(state="disabled")
                elif ev[0] in ("done", "removed"):
                    self.busy = False
                    self.show_done(ev[0], ev[1], ev[2])
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    # ---------------------------------------------------------------- 4단계
    def show_done(self, kind, ok, msg):
        if kind == "removed":
            self.header("done", "한글패치를 지웠어요" if ok else "지우지 못했어요")
            self.clear(self.body)
            self.label(self.body, "게임을 켜면 원래 언어로 나와요." if ok else msg, foreground=None if ok else C_WARN)
            self.buttons([("닫기", self.root.destroy, True)])
            return
        if not ok:
            self.header("done", "설치하지 못했어요")
            self.clear(self.body)
            self.label(self.body, msg, foreground=C_WARN)
            self.label(self.body, "바꾼 것은 모두 되돌려 뒀어요. 문제가 계속되면 사이트의 버그 제보에 이 화면을 올려 주세요.",
                       foreground=C_MUTED, font=self.f_small, pady=(10, 0))
            self.buttons([("< 처음으로", self.show_intro, False), ("닫기", self.root.destroy, True)])
            return
        self.header("done", "설치가 끝났어요")
        self.clear(self.body)
        self.label(self.body, "스팀에서 평소처럼 게임을 켜면 한글로 나와요.", font=self.f_bold)
        self.label(self.body, "게임 설정의 언어 목록에는 '[M] 한국어'로 보여요. 다른 언어로 바꿨다가 돌아올 때는 그걸 고르면 돼요.",
                   pady=(8, 0))
        self.label(self.body, "새 버전이 나오면 새 설치 마법사를 한 번 더 실행하면 돼요. 지우고 싶을 때도 이 마법사를 열어 [한글패치 지우기]를 누르면 돼요.",
                   foreground=C_MUTED, font=self.f_small, pady=(12, 0))
        self.buttons([("닫기", self.root.destroy, True)])

    def close(self):
        if self.busy:
            messagebox.showinfo(APP_TITLE, "작업이 끝난 뒤 닫아 주세요.")
            return
        self.root.destroy()


def main():
    # DPI 인식은 켜지 않는다 — 창 폭(660)과 배너가 픽셀로 고정돼 있어, 켜면 150% 화면에서
    # 글자만 커지고 창은 그대로라 줄이 넘친다. 한글패치 스튜디오 마법사도 켜지 않는다.
    root = tk.Tk()
    root.withdraw()  # 높이를 다 잰 뒤에 보인다 — 창이 커졌다 작아졌다 하지 않게
    wiz = Wizard(root)
    wiz.place()
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
