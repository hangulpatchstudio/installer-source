#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""와일더미스(Wildermyth) 한글패치 — 스팀덱 설치기 (한글패치 스튜디오).

스팀덱 Decky 플러그인이 덱 설치 규약(deck/CONTRACT_DECK_SCRIPT.md)으로 부른다. 덱의 python3
(표준 라이브러리만) 로 돌고, 작업 폴더(cwd)는 이 파일이 있는 폴더다. 그 폴더 옆의 `game/` 하위
파일(=윈도우 빌더의 build/out/game 그대로, 2,333개 — 2026-10-13 밤 메인 메뉴 그림 1개 더함)을 게임 폴더에 **새 파일로만** 넣는다.

덱의 와일더미스는 윈도우 빌드를 프로톤으로 돌리므로 PC 와 똑같은 파일·방식이 그대로 통한다
(리눅스용 따로 없음 — 2026-10-13 덱 실측). 그래서 윈도우 설치 마법사(①config.json)와 같은 길을 쓰되,
덱에서는 작업 폴더가 게임 폴더라 `-javaagent` 를 **상대 경로**(`wildermyth-ko.jar`)로 넣는다.

설치가 하는 일:
  1) `game/` 의 파일을 게임 폴더에 넣는다 — 이미 있는 경로는 **절대 덮지 않고 건너뛴다**(게임 원본 보호).
     넣은 경로는 영수증(게임 폴더 안 wildermyth-ko-deck-receipt.json)에 적는다.
  2) `config.json` 의 vmArgs 에 `-javaagent:wildermyth-ko.jar` 를 1개 더한다(이미 있으면 그대로).
     원본은 `config.json.wildermyth-ko.bak` 로 1회 백업한다. 스팀 [플레이] → 프로톤이 config.json 을
     읽어 에이전트를 붙여 바로 한글로 켜진다(실행 옵션 한 줄 필요 없음).
  3) `players/_recent_/interfaceOptions.json` 의 `locale` 을 ko 로(없으면 파일째 만든다. 원래 값은 기록).

제거는 설치 전으로 되돌린다: config.json 복원 → 넣은 파일 삭제 → 언어 되돌림 → 빈 폴더 정리.
게임 폴더 밖은 건드리지 않는다(스팀 설정도 안 건드린다). 표준입력은 쓰지 않는다 — --yes 가 그 뜻이다.

    python3 deck_install.py --status    --json --game <게임폴더> [--steam-root <스팀>]
    python3 deck_install.py --install  --yes --json --game <게임폴더> [--steam-root <스팀>]
    python3 deck_install.py --uninstall --yes --json --game <게임폴더> [--steam-root <스팀>]
"""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time
from pathlib import Path

GAME_EXE = "wildermyth.exe"
APPID = "763890"
JAR = "wildermyth-ko.jar"
AGENT_ARG = "-javaagent:" + JAR           # 덱: 작업 폴더가 게임 폴더라 상대 경로가 먹는다(실측)
CONFIG = "config.json"
CONFIG_BAK = "config.json.wildermyth-ko.bak"
IFACE_DIR = "players/_recent_"
IFACE_REL = IFACE_DIR + "/interfaceOptions.json"
IFACE_BAK = IFACE_DIR + "/interfaceOptions.json.wildermyth-ko.bak"
RECEIPT = "wildermyth-ko-deck-receipt.json"   # 게임 폴더 안. --uninstall 의 근거
RUNTIME_LEFTOVERS = ("wildermyth-ko.json",)   # 실행기가 켤 때마다 만드는 것(우리 목록 밖, 제거 때 같이 지운다)

HERE = Path(__file__).resolve().parent


class Stop(Exception):
    """사람에게 보여 줄 말과 함께 멈춘다. code: 1 오류, 2 게임이 켜져 있음, 3 게임을 못 찾음."""

    def __init__(self, msg, code=1, kind="", detail=None):
        super().__init__(msg)
        self.code = code
        self.kind = kind     # 결과 JSON 의 code (규약 3.4 — game_running · no_game · bad_config …)
        self.detail = detail


# ================================================================ 출력

class Out:
    def __init__(self, json_mode=False):
        self.stream = sys.stderr if json_mode else sys.stdout
        self.warnings = []

    def say(self, msg=""):
        try:
            print(msg, file=self.stream, flush=True)
        except (OSError, ValueError):
            pass

    def warn(self, msg):
        self.warnings.append(msg)
        self.say("  [!] " + msg)


def deck_mode():
    """플러그인이 덱 설치 규약으로 불렀나 — 플러그인이 HPS_DECK=1 을 준다."""
    return os.environ.get("HPS_DECK") == "1"


def progress(pct, text):
    """덱 화면 게이지 한 줄(규약 2.5). 표준출력이되 '@hps' 로 시작해 JSON 과 안 섞인다."""
    if deck_mode():
        try:
            print("@hps progress %d %s" % (max(0, min(100, int(pct))), text), flush=True)
        except (OSError, ValueError):
            pass


# ================================================================ 작은 도구

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def b64(data):
    return None if data is None else base64.b64encode(data).decode("ascii")


def unb64(s):
    return None if s is None else base64.b64decode(s)


def snap(path):
    """파일 내용(바이트). 없으면 None."""
    return path.read_bytes() if path.is_file() else None


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".hps-tmp")
    with open(str(tmp), "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if path.exists():
        try:
            shutil.copymode(str(path), str(tmp))
        except OSError:
            pass
    os.replace(str(tmp), str(path))


def put(path, data):
    """data 가 None 이면 지우고, 아니면 그 바이트로 되돌린다."""
    if data is None:
        if path.is_file():
            path.unlink()
    else:
        write_atomic(path, data)


def is_link(p):
    """심볼릭 링크(윈도우 시험 때는 정션도)인가 — 따라 들어가지도, 지우지도 않는다."""
    try:
        st = os.lstat(str(p))
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def walk_files(root):
    """root 아래 (폴더 목록, 파일 목록) — 링크는 따라가지 않는다."""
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


def rmdir_if_empty(d):
    try:
        d.rmdir()
        return True
    except OSError:
        return False


def prune_dirs(game, rel_dirs):
    """우리가 만든 폴더만 깊은 것부터 비었으면 지운다(상대 경로 목록)."""
    for rel in sorted(set(rel_dirs), key=lambda s: s.count("/"), reverse=True):
        p = game.joinpath(*rel.split("/"))
        if p.is_dir() and not is_link(p):
            rmdir_if_empty(p)


# ================================================================ JSON 모양 보존 (config.json · interfaceOptions.json)

def dump_like(obj, raw):
    """raw(원래 파일)의 들여쓰기·줄바꿈·끝 줄바꿈·BOM 을 따라 JSON 바이트를 만든다."""
    text = raw.decode("utf-8", errors="replace") if raw else ""
    m = re.search(r"\n([ \t]+)\S", text)
    indent = (m.group(1) if ("\t" in m.group(1)) else len(m.group(1))) if m else 2
    nl = "\r\n" if "\r\n" in text else "\n"
    s = json.dumps(obj, ensure_ascii=False, indent=indent)
    if nl != "\n":
        s = s.replace("\n", nl)
    bom = b"\xef\xbb\xbf" if raw and raw.startswith(b"\xef\xbb\xbf") else b""
    tail = nl if (text.endswith("\n") or not text) else ""
    return bom + (s + tail).encode("utf-8")


def load_json(raw):
    """바이트 → dict. BOM 을 봐준다. 못 읽으면 ValueError."""
    return json.loads(raw.decode("utf-8-sig"))


# ================================================================ 게임 찾기

def steam_roots(explicit):
    if explicit:
        return [Path(explicit)]
    h = Path(os.environ.get("HOME") or os.path.expanduser("~"))
    cands = [h / ".local/share/Steam", h / ".steam/steam", h / ".steam/root",
             h / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
             h / ".var/app/com.valvesoftware.Steam/data/Steam"]
    out, seen = [], set()
    for c in cands:
        try:
            if not (c / "steamapps").is_dir():
                continue
            key = os.path.realpath(str(c))
        except OSError:
            continue
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def libraries(root):
    libs = [root]
    for vdf in (root / "steamapps" / "libraryfolders.vdf", root / "config" / "libraryfolders.vdf"):
        try:
            text = vdf.read_text("utf-8", errors="replace")
        except OSError:
            continue
        for s in re.findall(r'"path"\s+"((?:[^"\\]|\\.)*)"', text):
            libs.append(Path(s.replace("\\\\", "\\")))
    out, seen = [], set()
    for lib in libs:
        try:
            key = os.path.realpath(str(lib))
        except OSError:
            continue
        if key not in seen and (lib / "steamapps").is_dir():
            seen.add(key)
            out.append(lib)
    return out


def find_exe(folder):
    try:
        for name in os.listdir(str(folder)):
            if name.lower() == GAME_EXE:
                return folder / name
    except OSError:
        pass
    return None


def locate(args):
    """게임 폴더를 찾는다. --game 이 있으면 그것(검증), 없으면 스팀 라이브러리를 훑는다."""
    if args.game:
        g = Path(args.game).expanduser()
        if not find_exe(g):
            raise Stop("그 폴더에 %s 가 없어요: %s" % (GAME_EXE, g), 3, kind="no_game")
        return g
    roots = steam_roots(args.steam_root)
    libs = []
    for r in roots:
        for lib in libraries(r):
            if lib not in libs:
                libs.append(lib)
    for lib in libs:
        sa = lib / "steamapps"
        names = []
        try:
            m = re.search(r'"installdir"\s+"([^"]+)"',
                          (sa / ("appmanifest_%s.acf" % APPID)).read_text("utf-8", errors="replace"))
            if m:
                names.append(m.group(1))
        except OSError:
            pass
        names.append("Wildermyth")
        for n in names:
            g = sa / "common" / n
            if find_exe(g):
                return g
    raise Stop("와일더미스를 찾지 못했어요. 스팀에서 먼저 설치해 주세요.", 3, kind="no_game",
               detail={"steam_roots": [str(r) for r in roots], "libraries": [str(x) for x in libs]})


def _procs():
    if not os.path.isdir("/proc"):
        return []
    me = os.getpid()
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        try:
            with open("/proc/%s/cmdline" % d, "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        out.append(cmd)
    return out


def game_running():
    if os.environ.get("HPS_WM_TEST_RUNNING") == "1":
        return True
    for cmd in _procs():
        low = cmd.lower()
        if "deck_install.py" in low:
            continue
        if "wildermyth.exe" in low:
            return True
    return False


# ================================================================ 영수증(게임 폴더 안)

def load_receipt(game):
    try:
        return json.loads((game / RECEIPT).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def save_receipt(game, rec):
    write_atomic(game / RECEIPT, json.dumps(rec, ensure_ascii=False, indent=2).encode("utf-8"))


# ================================================================ 묶음(payload)

def payload_root(args):
    p = Path(args.payload).expanduser() if args.payload else (HERE / "game")
    if not (p / JAR).is_file():
        raise Stop("한글패치 묶음(%s)이 설치기 옆에 없어요. 압축을 전부 푼 폴더에서 실행해 주세요." % JAR, kind="bad_payload")
    return p


def payload_files(root):
    """(상대 posix 경로, 원본 Path) 목록. 링크는 뺀다."""
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and not is_link(p):
            out.append((p.relative_to(root).as_posix(), p))
    return out


def package_manifest():
    for name in ("manifest.json",):
        try:
            m = json.loads((HERE / name).read_text("utf-8-sig"))
            if isinstance(m, dict):
                return m
        except (OSError, ValueError):
            pass
    return {}


def manifest_version():
    m = package_manifest()
    return str(m.get("version") or "") or ""


# ================================================================ 상태

def base_result(action):
    return {"ok": False, "action": action, "installed": False, "version": "",
            "blocked": "", "code": "", "error": None, "notes": [], "warnings": [], "launch_line": ""}


def is_installed(game):
    rec = load_receipt(game)
    if rec:
        return True, str(rec.get("version") or "")
    # 영수증이 없어도 우리 jar 이 있으면 설치된 것으로 본다(영수증만 지워진 경우)
    if (game / JAR).is_file():
        return True, ""
    return False, ""


def status(args, out):
    game = locate(args)
    res = base_result("status")
    res["game"] = str(game)
    installed, ver = is_installed(game)
    res["installed"] = installed
    res["version"] = ver or manifest_version()
    out.say("와일더미스를 찾았어요: %s" % game)
    out.say("한글패치: %s" % ("설치됨" if installed else "없음"))
    res["ok"] = True
    return res


# ================================================================ 설치

def read_config(game):
    """(원본 바이트, dict, vmArgs 리스트). config.json 이 없거나 모양이 이상하면 Stop."""
    raw = snap(game / CONFIG)
    if raw is None:
        raise Stop("게임 폴더에 config.json 이 없어요. 와일더미스가 제대로 설치됐는지 확인해 주세요.", kind="bad_config")
    try:
        doc = load_json(raw)
    except ValueError:
        raise Stop("config.json 을 읽지 못했어요(모양이 이상함). 게임을 한 번 정상으로 켰다가 다시 해 주세요.", kind="bad_config")
    if not isinstance(doc, dict) or not isinstance(doc.get("vmArgs"), list):
        raise Stop("config.json 에 vmArgs 가 없어요. 와일더미스 설치가 온전한지 확인해 주세요.", kind="bad_config")
    return raw, doc, doc["vmArgs"]


def install(args, out):
    game = locate(args)
    res = base_result("install")
    res["game"] = str(game)
    out.say("와일더미스를 찾았어요: %s" % game)
    if game_running():
        raise Stop("게임이 켜져 있어요. 와일더미스를 끈 다음 다시 해 주세요.", 2, kind="game_running")

    src = payload_root(args)
    files = payload_files(src)
    prev = load_receipt(game) or {}
    prev_installed = set((prev.get("files") or []))
    prev_locale = prev.get("locale") or {}
    prev_config = prev.get("config") or {}

    undo = []
    installed = []        # 지금 게임 폴더에 있는 우리 파일(상대 posix)
    dirs_created = list(prev.get("dirs_created") or [])
    skipped = []
    copied = 0
    updated = 0

    rec = {"schema": 1, "tool": "deck_install.py", "game": str(game),
           "version": manifest_version(),
           "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "first_installed_at": prev.get("first_installed_at") or time.strftime("%Y-%m-%d %H:%M:%S")}

    try:
        # 1) 파일 넣기 — 새 파일만 --------------------------------------------------
        progress(5, "한글패치 파일 넣는 중")
        total = len(files) or 1
        for i, (rel, srcp) in enumerate(files):
            dst = game.joinpath(*rel.split("/"))
            if is_link(dst):
                skipped.append(rel)
                continue
            if dst.is_file():
                if rel in prev_installed:
                    if sha256_file(dst) != sha256_file(srcp):
                        cur = snap(dst)
                        undo.append(lambda p=dst, b=cur: put(p, b))
                        write_atomic(dst, srcp.read_bytes())
                        updated += 1
                    installed.append(rel)
                else:
                    skipped.append(rel)   # 게임 원본 — 절대 안 덮는다
                continue
            # 없는 파일: 만든 폴더를 적어 두고 넣는다
            chain = []
            parent = dst.parent
            while parent != game and not parent.exists():
                chain.append(parent)
                parent = parent.parent
            for d in reversed(chain):
                d.mkdir()
                rd = d.relative_to(game).as_posix()
                if rd not in dirs_created:
                    dirs_created.append(rd)
                undo.append(lambda d=d: rmdir_if_empty(d) if d.is_dir() and not any(d.iterdir()) else None)
            write_atomic(dst, srcp.read_bytes())
            undo.append(lambda p=dst: p.unlink() if p.is_file() else None)
            installed.append(rel)
            copied += 1
            if i % 400 == 0:
                progress(5 + i * 70 // total, "한글패치 파일 넣는 중 (%d/%d)" % (i, total))
        rec["files"] = installed
        rec["dirs_created"] = dirs_created
        if skipped:
            out.warn("게임에 이미 있던 파일 %d개는 그대로 뒀어요." % len(skipped))
        out.say("파일 %d개를 넣었어요%s." % (copied, (" (바꿔 끼운 것 %d개)" % updated) if updated else ""))

        # 2) config.json 에 에이전트 붙이기 -----------------------------------------
        progress(80, "게임 실행 설정 연결")
        raw, doc, vmargs = read_config(game)
        bak = game / CONFIG_BAK
        if AGENT_ARG in vmargs:
            # 이미 붙어 있다. 지난번에 우리가 붙인 것(기록의 original 또는 .bak 가 있음)이면 'added' 로 이어받아
            # 제거 때 되돌리게 한다. 우리가 붙인 게 아니면(남이 넣음) 건드리지 않는다('already').
            ours = prev_config.get("action") == "added" or bak.is_file()
            rec["config"] = {"action": "added" if ours else "already",
                             "original": prev_config.get("original"),
                             "backup": CONFIG_BAK if bak.is_file() else None,
                             "after": sha256_bytes(raw)}
            out.say("실행 설정에 한글패치가 이미 연결돼 있어요.")
        else:
            if not bak.is_file():
                undo.append(lambda p=bak: p.unlink() if p.is_file() else None)
                write_atomic(bak, raw)
            new_vmargs = list(vmargs)
            new_vmargs.append(AGENT_ARG)
            doc["vmArgs"] = new_vmargs
            body = dump_like(doc, raw)
            undo.append(lambda p=(game / CONFIG), b=raw: put(p, b))
            write_atomic(game / CONFIG, body)
            rec["config"] = {"action": "added",
                             "original": prev_config.get("original") or b64(raw),
                             "backup": CONFIG_BAK, "after": sha256_bytes(body)}
            out.say("게임 실행 설정에 한글패치를 연결했어요.")

        # 3) 언어 ko ------------------------------------------------------------------
        progress(90, "언어를 한국어로")
        ipath = game.joinpath(*IFACE_REL.split("/"))
        cur = snap(ipath)
        made_by_us = bool(prev_locale.get("created_file"))   # 지난 설치 때 우리가 만든 파일이면 이어받는다
        if cur is None or made_by_us:
            # 파일이 없거나(처음) 지난번에 우리가 만든 것(재설치) — 우리 파일로 둔다. 만든 폴더도 적어 둔다.
            made_dirs = list(prev_locale.get("created_dirs") or [])
            chain = []
            parent = ipath.parent
            while parent != game and not parent.exists():
                chain.append(parent)
                parent = parent.parent
            for d in reversed(chain):
                d.mkdir()
                rd = d.relative_to(game).as_posix()
                if rd not in made_dirs:
                    made_dirs.append(rd)
                undo.append(lambda d=d: rmdir_if_empty(d) if d.is_dir() and not any(d.iterdir()) else None)
            # 재설치인데 그 사이 게임이 이 파일에 다른 설정(화면 크기 등)을 써 뒀으면 locale 칸만 바꾼다
            d = None
            if cur is not None:
                try:
                    d = load_json(cur)
                except ValueError:
                    d = None
            if isinstance(d, dict):
                d["locale"] = "ko"
                body = dump_like(d, cur)
            else:
                body = dump_like({"locale": "ko"}, cur or b'{\n "x": 0\n}\n')
            prev_body = cur
            undo.append(lambda p=ipath, b=prev_body: put(p, b))
            write_atomic(ipath, body)
            rec["locale"] = {"existed": False, "created_file": True, "created_dirs": made_dirs,
                             "original": prev_locale.get("original"), "had_key": False,
                             "after": sha256_bytes(body)}
            out.say("게임 언어를 한국어로 맞췄어요(새 설정 파일).")
        else:
            try:
                d = load_json(cur)
            except ValueError:
                d = None
            if not isinstance(d, dict):
                out.warn("언어 설정 파일을 읽지 못해 언어는 바꾸지 못했어요. 게임 옵션에서 한국어를 골라 주세요.")
                rec["locale"] = {"existed": True, "created_file": False, "unreadable": True}
            elif d.get("locale") == "ko":
                rec["locale"] = {"existed": True, "created_file": False, "already": True,
                                 "original": "ko", "had_key": True}
                out.say("게임 언어가 이미 한국어예요.")
            else:
                ibak = game.joinpath(*IFACE_BAK.split("/"))
                if not ibak.is_file():
                    undo.append(lambda p=ibak: p.unlink() if p.is_file() else None)
                    write_atomic(ibak, cur)
                had_key = "locale" in d
                orig = d.get("locale")
                d["locale"] = "ko"
                body = dump_like(d, cur)
                undo.append(lambda p=ipath, b=cur: put(p, b))
                write_atomic(ipath, body)
                rec["locale"] = {"existed": True, "created_file": False,
                                 "original": prev_locale.get("original") if prev_locale.get("existed") else orig,
                                 "had_key": prev_locale.get("had_key", had_key),
                                 "backup": IFACE_BAK, "after": sha256_bytes(body)}
                out.say("게임 언어를 한국어로 맞췄어요.")

        # 끝 -------------------------------------------------------------------------
        progress(96, "마무리")
        save_receipt(game, rec)
        res["receipt"] = build_deck_receipt(game, rec)
    except BaseException as e:
        for step in reversed(undo):
            try:
                step()
            except Exception as ue:
                out.warn("되돌리다 실패한 곳이 있어요: %s" % ue)
        try:
            e.hps_rolled_back = True
        except Exception:
            pass
        raise

    res["installed"] = True
    res["version"] = rec["version"]
    res["launch_line"] = ""   # 덱은 실행 옵션이 필요 없다 — config.json 으로 바로 켜진다
    res["counts"] = {"copied": copied, "updated": updated, "skipped": len(skipped), "total": len(files)}
    res["notes"] = ["스팀에서 [플레이]를 누르면 바로 한국어로 나와요.",
                    "스팀 무결성 검사나 큰 업데이트 뒤 한글이 깨지면 플러그인에서 다시 설치해 주세요."]
    res["ok"] = True
    return res


def build_deck_receipt(game, rec):
    """덱 설치 규약 3.2 영수증 — 게임 폴더 기준 상대 경로만. 스크립트 사본이 사라졌을 때
    플러그인이 대신 되돌리는 근거다(보통 제거는 --uninstall 가 영수증 파일로 한다)."""
    files = []
    for rel in rec.get("files") or []:
        p = game.joinpath(*rel.split("/"))
        if p.is_file() and not is_link(p):
            files.append({"path": rel, "before": None, "after": sha256_file(p), "on_change": "keep"})
    cfg = rec.get("config") or {}
    if cfg.get("action") == "added" and (game / CONFIG).is_file():
        item = {"path": CONFIG, "before": None, "after": cfg.get("after") or sha256_file(game / CONFIG),
                "on_change": "restore"}
        if cfg.get("original") is not None:
            item["before"] = sha256_bytes(unb64(cfg["original"]))
            item["backup"] = CONFIG_BAK
        files.append(item)
    loc = rec.get("locale") or {}
    ipath = game.joinpath(*IFACE_REL.split("/"))
    if loc.get("after") and ipath.is_file():
        item = {"path": IFACE_REL, "before": None, "after": loc["after"], "on_change": "keep"}
        if loc.get("backup"):
            ibak = game.joinpath(*IFACE_BAK.split("/"))
            if ibak.is_file():
                item["before"] = sha256_file(ibak)
                item["backup"] = IFACE_BAK
                item["on_change"] = "restore"
        files.append(item)
    cleanup = [RECEIPT]
    if cfg.get("backup"):
        cleanup.append(CONFIG_BAK)
    if loc.get("backup"):
        cleanup.append(IFACE_BAK)
    return {"markers": [JAR], "files": files, "cleanup": cleanup}


# ================================================================ 제거

def unset_locale(ipath, had_key, original):
    """언어 설정 파일의 locale 이 아직 우리가 넣은 ko 면 원래 값으로(없던 칸이면 뺀다). 바꿨으면 True.
    사람이 다른 언어로 바꿨거나 파일을 못 읽으면 손대지 않는다."""
    cur = snap(ipath)
    if cur is None:
        return False
    try:
        d = load_json(cur)
    except ValueError:
        return False
    if not isinstance(d, dict) or d.get("locale") != "ko":
        return False
    if had_key:
        d["locale"] = original
    else:
        d.pop("locale", None)
    write_atomic(ipath, dump_like(d, cur))
    return True


def uninstall(args, out):
    game = locate(args)
    res = base_result("uninstall")
    res["game"] = str(game)
    out.say("와일더미스를 찾았어요: %s" % game)
    rec = load_receipt(game)
    if not rec:
        res["installed"] = False
        res["removed"] = 0
        res["ok"] = True
        out.say("설치 기록이 없어요. 지울 것이 없습니다.")
        return res
    if game_running():
        raise Stop("게임이 켜져 있어요. 와일더미스를 끈 다음 다시 해 주세요.", 2, kind="game_running")

    removed = 0
    kept = []

    # 1) config.json 되돌리기 (먼저 — 에이전트가 사라지면 JVM 이 깨끗이 뜬다) --------------
    cfg = rec.get("config") or {}
    cpath = game / CONFIG
    cbak = game / CONFIG_BAK
    if cfg.get("action") == "added":
        cur = snap(cpath)
        if cur is not None:
            restored = False
            if cbak.is_file() and cfg.get("after") and sha256_bytes(cur) == cfg["after"]:
                put(cpath, cbak.read_bytes())            # 우리가 쓴 그대로 → 원본 바이트로
                restored = True
            elif cfg.get("original") is not None and cfg.get("after") and sha256_bytes(cur) == cfg["after"]:
                put(cpath, unb64(cfg["original"]))
                restored = True
            if not restored:
                # 업데이트로 config.json 이 바뀌었다 — 우리 에이전트 줄만 뺀다
                try:
                    doc = load_json(cur)
                    if isinstance(doc, dict) and isinstance(doc.get("vmArgs"), list) and AGENT_ARG in doc["vmArgs"]:
                        doc["vmArgs"] = [a for a in doc["vmArgs"] if a != AGENT_ARG]
                        write_atomic(cpath, dump_like(doc, cur))
                    else:
                        kept.append(CONFIG)
                except ValueError:
                    kept.append(CONFIG)
            out.say("게임 실행 설정을 되돌렸어요.")
    if cbak.is_file():
        cbak.unlink()

    # 2) 넣은 파일 삭제 ------------------------------------------------------------------
    for rel in rec.get("files") or []:
        p = game.joinpath(*rel.split("/"))
        if is_link(p):
            kept.append(rel)
            continue
        if p.is_file():
            try:
                p.unlink()
                removed += 1
            except OSError:
                kept.append(rel)
    # 실행기가 켤 때마다 만든 것 + 에이전트 로그
    for name in RUNTIME_LEFTOVERS:
        p = game / name
        if p.is_file() and not is_link(p):
            p.unlink()
            removed += 1
    logs = game / "logs"
    if logs.is_dir() and not is_link(logs):
        for f in sorted(logs.glob("wildermyth-ko.log*")):
            if f.is_file() and not is_link(f):
                f.unlink()
                removed += 1

    # 3) 언어 되돌리기 ------------------------------------------------------------------
    loc = rec.get("locale") or {}
    ipath = game.joinpath(*IFACE_REL.split("/"))
    ibak = game.joinpath(*IFACE_BAK.split("/"))
    if loc.get("created_file"):
        if ipath.is_file() and not is_link(ipath):
            # 게임이 켜질 때마다 이 파일을 다시 쓴다(화면 크기 등 사람 설정이 들어감). 해시가 아니라 내용으로 가른다 —
            # 2026-10-13 덱: 해시가 다르면 '되돌리지 못한 것' 으로 남겨 지우기가 매번 실패했고,
            # 재설치로 해시를 새로 적으면 사람 설정까지 파일째 지울 뻔했다.
            try:
                d = load_json(snap(ipath))
            except (ValueError, TypeError):
                d = None
            if isinstance(d, dict) and set(d) - {"locale"}:
                if unset_locale(ipath, False, None):      # 다른 설정이 있다 — 파일은 두고 우리 칸만 뺀다
                    removed += 1
            elif (isinstance(d, dict) and d.get("locale") == "ko") or sha256_file(ipath) == loc.get("after"):
                ipath.unlink()                            # 우리 칸만 있는 파일 → 파일째
                removed += 1
            # 사람이 다른 언어만 적어 뒀거나 못 읽는 파일이면 그대로 둔다
        prune_dirs(game, loc.get("created_dirs") or [])
    elif loc.get("existed") and loc.get("after"):
        cur = snap(ipath)
        if cur is not None and sha256_bytes(cur) == loc["after"] and ibak.is_file():
            put(ipath, ibak.read_bytes())                # 우리가 쓴 그대로 → 원래 모습 그대로
        elif cur is not None:
            # 백업이 없거나 게임이 그 사이 다시 썼다 — locale 이 아직 ko 면 그 칸만 원래대로
            unset_locale(ipath, loc.get("had_key"), loc.get("original"))
        # 사람이 그 사이 다른 언어로 바꿨으면 그대로 둔다(unset_locale 이 ko 일 때만 손댄다)
    if ibak.is_file():
        ibak.unlink()

    # 우리가 만든 파일 자리의 빈 폴더 정리
    prune_dirs(game, rec.get("dirs_created") or [])

    # 4) 영수증 ------------------------------------------------------------------------
    if kept:
        out.warn("되돌리지 못한 것 %d개가 남았어요 — 한 번 더 지우기를 해 주세요." % len(kept))
        rec["files"] = [r for r in (rec.get("files") or []) if r in kept]
        save_receipt(game, rec)   # 영수증을 남겨 다시 시도할 수 있게 한다(규약 3.3)
        res["ok"] = False
        res["error"] = "일부를 되돌리지 못했어요. 게임이 꺼져 있는지 확인하고 다시 해 주세요."
    else:
        rp = game / RECEIPT
        if rp.is_file():
            rp.unlink()
        res["ok"] = True
    res["removed"] = removed
    res["kept"] = kept
    res["installed"] = False
    out.say("다 지웠어요 (%d개 되돌림)." % removed)
    return res


# ================================================================ 실행

class _ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _ArgError(message)


def parse(argv):
    ap = _Parser(description="와일더미스 한글패치 설치기 (스팀덱)")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--yes", "-y", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--game")
    ap.add_argument("--steam-root")
    ap.add_argument("--payload")   # 시험용 — 기본은 이 파일 옆의 game/
    if deck_mode():
        args, _unknown = ap.parse_known_args(argv)   # 규약 2.2 — 모르는 인자는 무시
    else:
        args = ap.parse_args(argv)
    return args


def run(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    json_mode = "--json" in argv
    out = Out(json_mode=json_mode)
    try:
        args = parse(argv)
    except _ArgError as e:
        res = base_result("unknown")
        res["error"] = "명령줄을 알아듣지 못했어요: %s" % e
        out.say(res["error"])
        return 1, res
    action = "uninstall" if args.uninstall else "status" if args.status else "install"
    res = base_result(action)
    code = 0
    try:
        if action in ("install", "uninstall") and not args.yes:
            raise Stop("창 없이 돌릴 때는 --yes 를 붙여 주세요.")
        if action == "status":
            res = status(args, out)
        elif action == "uninstall":
            res = uninstall(args, out)
        else:
            res = install(args, out)
    except Stop as e:
        code = e.code
        res["error"] = str(e)
        res["code"] = e.kind
        if e.kind == "game_running":
            res["blocked"] = str(e)
        if e.detail:
            res["detail"] = e.detail
        out.say("")
        out.say(str(e))
    except Exception as e:
        code = 1
        res["error"] = "%s: %s" % (e.__class__.__name__, e)
        if action == "install" and getattr(e, "hps_rolled_back", False):
            out.say("설치하다 문제가 생겼어요. 이번에 바꾼 것은 되돌려 뒀어요.\n(%s)" % res["error"])
        elif action == "uninstall":
            out.say("지우다 멈췄어요. 한 번 더 지우기를 해 주세요.\n(%s)" % res["error"])
        else:
            out.say("문제가 생겼어요.\n(%s)" % res["error"])
    res["warnings"] = out.warnings
    return code, res


# PyInstaller 로 묶은 Decky 로더가 물려주는 자기 묶음(/tmp/_MEI…) 환경을 걷어낸다(규약 2.1, 타이탄폴 2 참고).
_BUNDLE_MARK = "/_MEI"


def clean_bundled_env(environ=None):
    """로더가 물려준 환경에서 로더 묶음(/tmp/_MEI…)을 가리키는 값을 걷어 낸 사본. 바꿀 것 없으면 None."""
    env = dict(os.environ if environ is None else environ)
    changed = False
    lp = env.get("LD_LIBRARY_PATH")
    if lp is not None and (_BUNDLE_MARK in lp or "LD_LIBRARY_PATH_ORIG" in env):
        orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if orig:
            env["LD_LIBRARY_PATH"] = orig
        else:
            env.pop("LD_LIBRARY_PATH", None)
        changed = True
    for k in ("SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "PYTHONHOME", "PYTHONPATH"):
        if _BUNDLE_MARK in env.get(k, ""):
            env.pop(k)
            changed = True
    return env if changed else None


def main():
    if sys.platform.startswith("linux") and not os.environ.get("HPS_WM_ENV_CLEANED"):
        env = clean_bundled_env()
        if env is not None:
            env["HPS_WM_ENV_CLEANED"] = "1"
            try:
                sys.stdout.flush()
                os.execve(sys.executable, [sys.executable] + sys.argv, env)
            except OSError:
                pass
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    code, res = run()
    if "--json" in sys.argv[1:]:
        try:
            print(json.dumps(res, ensure_ascii=False), flush=True)
        except (OSError, ValueError):
            pass
    sys.exit(code)


if __name__ == "__main__":
    main()
