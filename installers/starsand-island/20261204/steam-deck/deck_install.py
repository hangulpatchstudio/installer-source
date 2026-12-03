#!/usr/bin/env python3
"""스타샌드 아일랜드 한글패치 — 스팀덱 설치 스크립트 (덱 설치 규약 deck_script, deck/CONTRACT_DECK_SCRIPT.md).

표준 라이브러리만 쓴다. 인터넷을 쓰지 않는다.

PC 설치 마법사(installer.py)와 같은 일을 한다 — 덱의 스타샌드 아일랜드도 윈도우판(Proton)이라 게임이 읽는 자리가 같다.
  1. 언어팩 HPS-STARSAND-ISLAND-KOREAN.mod.zip 을 이 게임 Proton 프리픽스의
     drive_c/users/steamuser/AppData/LocalLow/SeedLab/StarsandIsland/Mods 에 넣는다(게임 공식 MOD 통로 — 기존 영어 자리를 덮는다).
  2. 언어팩 밖의 의뢰 중단 알림 1줄을 게임 폴더의 global-metadata.dat 에서 같은 공간 안에 바꾼다(원본은 게임 폴더 안에 백업).
  3. 같은 영어 자리를 덮는 다른 언어팩은 Mods 옆 Mods_hps_disabled 로 옮겨 두고, 꺼진 MOD 모드는 켜고,
     글자 언어가 일본어·중국어면 영어(=한국어 자리)로 맞춘다 — PC 마법사의 기본값과 같다.
⚠ 1·3 은 게임 폴더 밖(프리픽스)에 쓴다 — 규약 2.3. 무엇을 했는지 게임 폴더의 설치 기록에 남기고, 제거는 이 스크립트가 기록대로 되돌린다.

python3 deck_install.py --status|--install|--uninstall [--yes] [--json] --game <게임폴더> [--steam-root <스팀>]
"""
import base64
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

APPID = "2966320"
HERE = Path(__file__).resolve().parent
MOD_ID = "HPS-STARSAND-ISLAND-KOREAN"
MOD_FILE = MOD_ID + ".mod.zip"
GAME_EXE = "StarsandIsland.exe"
METADATA = "StarsandIsland_Data/il2cpp_data/Metadata/global-metadata.dat"
WORK = "hps_starsand_deck"                       # 게임 폴더 안 — 설치 기록·알림 원본 백업
RECORD = WORK + "/install_record.json"
META_BACKUP = WORK + "/global-metadata.original.dat"
DISABLED_DIR = "Mods_hps_disabled"
LANG_NAMES = {"en": "영어", "ja": "일본어", "zh-cn": "중국어 간체", "zh-hk": "중국어 번체", "zh-tw": "중국어 번체"}


def emit(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False), flush=True)
    return code


def progress(n, text):
    print("@hps progress %d %s" % (n, text), flush=True)


def arg(argv, name):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".hps-" + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_bytes(data)
        if sha(tmp) != sha_bytes(data):
            raise RuntimeError("파일 쓰기 검증에 실패했어요: %s" % path.name)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def write_json(path: Path, obj, indent=2):
    write_atomic(path, json.dumps(obj, ensure_ascii=False, indent=indent).encode("utf-8"))


def game_running() -> bool:
    if sys.platform == "win32":
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + GAME_EXE, "/FO", "CSV", "/NH"], capture_output=True, text=True)
        return GAME_EXE.lower() in (r.stdout or "").lower()
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if GAME_EXE.encode() in (p / "cmdline").read_bytes():
                return True
        except OSError:
            continue
    return False


def read_record(game: Path):
    try:
        return json.loads((game / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_manifest():
    try:
        return json.loads((HERE / "manifest.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------- 프리픽스 찾기


def steam_roots(given):
    out = []
    if given:
        out.append(Path(given))
    home = Path(os.environ.get("HOME") or Path.home())
    out += [home / ".local/share/Steam", home / ".steam/steam", home / ".steam/root"]
    return [p for p in out if p.is_dir()]


def data_dir(game: Path, roots):
    """이 게임 프리픽스 안의 LocalLow/SeedLab/StarsandIsland. 게임이 있는 라이브러리 → 스팀 루트 순(SD 카드 게임도 내장 쪽에 있을 수 있다)."""
    cands = [game.parent.parent / "compatdata" / APPID] + [r / "steamapps/compatdata" / APPID for r in roots]
    for c in cands:
        if (c / "pfx").is_dir():
            return c / "pfx/drive_c/users/steamuser/AppData/LocalLow/SeedLab/StarsandIsland"
    return None


# ------------------------------------------------------------------- 의뢰 알림 (installer/code_patch.py 와 같은 방식)


def transform(raw, rules):
    """global-metadata.dat 의 문자열 상수를 같은 공간 안에서 바꾼다. 길이 칸과 그 자리 바이트만 고친다."""
    if len(raw) < 24:
        raise RuntimeError("게임 알림 파일이 올바르지 않아요.")
    magic, version, offset, size, data_offset, data_size = struct.unpack_from("<6I", raw)
    if magic != 0xFAB11BAF or version != 31 or size % 8 or offset + size > len(raw) or data_offset + data_size > len(raw):
        raise RuntimeError("지원하지 않는 게임 알림 파일이에요.")
    result = bytearray(raw)
    for rule in rules:
        before, after = rule["before"].encode("utf-8"), rule["after"].encode("utf-8")
        if not before or not after or len(after) > len(before):
            raise RuntimeError("알림 번역 데이터가 올바르지 않아요.")
        hits = []
        for record in range(offset, offset + size, 8):
            length, index = struct.unpack_from("<II", raw, record)
            if index + length > data_size:
                raise RuntimeError("게임 알림 파일의 문자열 범위가 올바르지 않아요.")
            if length == len(before) and raw[data_offset + index:data_offset + index + length] == before:
                hits.append((record, index))
        if len(hits) != 1:
            raise RuntimeError("지금 게임의 알림 원문이 달라요.")
        record, index = hits[0]
        for other in range(offset, offset + size, 8):
            if other == record:
                continue
            ol, oi = struct.unpack_from("<II", raw, other)
            if max(index, oi) < min(index + len(before), oi + ol):
                raise RuntimeError("알림 문자열이 다른 데이터와 공간을 공유해 바꾸지 않았어요.")
        struct.pack_into("<I", result, record, len(after))
        result[data_offset + index:data_offset + index + len(before)] = after + b"\0" * (len(before) - len(after))
    return bytes(result)


# ------------------------------------------------------------------- Mods 폴더 (installer.py 와 같은 판단)


def read_mod_json(p: Path):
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


def scan_mods(mods: Path):
    ours, langs = [], []
    if not mods.is_dir():
        return ours, langs
    for p in sorted(mods.iterdir()):
        if p.name.startswith(".") or p.name.lower() == "mod_mode.json":
            continue
        m, names = read_mod_json(p)
        if m is None:
            continue
        if str(m.get("ModId", "")).upper() == MOD_ID:
            ours.append(p)
            continue
        ext = (m.get("Extensions") or {}).get("GameLocalization")
        if ext or any("/localization/" in ("/" + n.lower()) for n in names):
            langs.append(p)
    return ours, langs


def set_json_value(path: Path, keys, value, indent=2):
    try:
        d = json.loads(path.read_text("utf-8-sig"))
    except (OSError, ValueError):
        d = {}
    cur = d
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value
    write_json(path, d, indent)


# ------------------------------------------------------------------- 할 일


def do_status(game: Path, roots):
    rec = read_record(game)
    blocked, code = "", ""
    if not (game / METADATA).is_file():
        blocked, code = "윈도우판(Proton) 스타샌드 아일랜드 폴더가 아니에요. 호환성에서 Proton 을 켠 뒤 다시 받아 주세요.", "needs_proton"
    elif data_dir(game, roots) is None:
        blocked = "게임을 한 번 켰다가 끈 뒤 설치해 주세요(게임 저장 폴더가 아직 없어요)."
    elif game_running():
        blocked = "게임이 켜져 있어요. 게임을 끈 뒤 다시 설치해 주세요."
    return emit({"ok": True, "installed": bool(rec), "version": (rec or {}).get("version", ""), "blocked": blocked, "code": code, "notes": []})


def do_install(game: Path, roots):
    man = load_manifest()
    src = HERE / MOD_FILE
    if not src.is_file():
        return emit({"ok": False, "error": "배포물 안에 한글패치 파일(%s)이 없어요." % MOD_FILE, "code": ""}, 1)
    if man.get("mod_sha256") and sha(src) != man["mod_sha256"]:
        return emit({"ok": False, "error": "한글패치 파일이 손상됐어요. 다시 받아 주세요.", "code": ""}, 1)
    if not (game / METADATA).is_file():
        return emit({"ok": False, "error": "윈도우판(Proton) 게임 폴더가 아니에요.", "code": "needs_proton"}, 3)
    if game_running():
        return emit({"ok": False, "error": "게임이 켜져 있어요. 게임을 끈 뒤 다시 설치해 주세요.", "code": ""}, 2)
    dd = data_dir(game, roots)
    if dd is None:
        return emit({"ok": False, "error": "게임을 한 번 켰다가 끈 뒤 설치해 주세요(게임 저장 폴더가 아직 없어요).", "code": ""}, 1)

    prev = read_record(game) or {}
    rec = {"version": man.get("version", ""), "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "data_dir": str(dd), "mod_sha256": sha(src),
           "moved": list(prev.get("moved", [])), "mod_mode_before": prev.get("mod_mode_before", "untouched"),
           "language_before": dict(prev.get("language_before", {})), "metadata": prev.get("metadata"),
           "file_before": dict(prev.get("file_before", {}))}   # 고친 설정 파일의 원래 글 — 제거 때 바이트 그대로 되살린다
    notes, warnings = [], []
    mods = dd / "Mods"
    undo = []
    try:
        progress(10, "의뢰 알림 번역")
        meta = game / METADATA
        raw = meta.read_bytes()
        cur = sha_bytes(raw)
        info = rec["metadata"]
        source = raw
        if info and cur == info.get("patched_sha256") and (game / META_BACKUP).is_file():
            source = (game / META_BACKUP).read_bytes()          # 다시 설치 — 원본에서 다시 만든다
        try:
            with zipfile.ZipFile(src) as z:
                raw_rules = z.read("data/hps/code_strings.json")
            if man.get("code_patch_sha256") and sha_bytes(raw_rules) != man["code_patch_sha256"]:
                raise RuntimeError("알림 번역 데이터가 손상됨")
            updated = transform(source, json.loads(raw_rules))
            if sha_bytes(updated) != cur:
                write_atomic(game / META_BACKUP, source)
                write_atomic(meta, updated)
                undo.append(("meta", cur, raw))
            rec["metadata"] = {"original_sha256": sha_bytes(source), "patched_sha256": sha_bytes(updated)}
        except Exception as e:
            rec["metadata"] = None
            notes.append("의뢰 중단 알림 1줄은 원문으로 나와요(지금 게임 파일과 맞지 않음: %s)." % e)

        progress(35, "다른 언어팩 확인")
        mods.mkdir(parents=True, exist_ok=True)
        ours, langs = scan_mods(mods)
        stale = [p for p in ours if p.name != MOD_FILE and p.is_file()]
        for p in langs:
            dst = dd / DISABLED_DIR / p.name
            if dst.exists():
                dst = dd / DISABLED_DIR / ("%s.%s" % (p.name, uuid.uuid4().hex[:6]))
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dst))
            undo.append(("move", str(dst), str(p)))
            rec["moved"].append({"from": str(p), "to": str(dst)})
            notes.append("같은 자리를 덮는 다른 언어팩을 옆 폴더로 옮겼어요: %s" % p.name)

        progress(50, "MOD 모드·글자 언어")
        mp = mods / "mod_mode.json"
        if mp.is_file():
            try:
                enabled = bool(json.loads(mp.read_text("utf-8-sig")).get("Enabled", True))
            except ValueError:
                enabled = True
            if not enabled:
                rec["file_before"].setdefault(str(mp), base64.b64encode(mp.read_bytes()).decode())
                set_json_value(mp, ["Enabled"], True, 4)
                undo.append(("modmode", str(mp)))
                if rec["mod_mode_before"] == "untouched":
                    rec["mod_mode_before"] = False
        for gs in sorted((dd / "steam").glob("*/global_setting.json")) if (dd / "steam").is_dir() else []:
            try:
                lang = str(((json.loads(gs.read_text("utf-8-sig")).get("Language") or {}).get("TextLanguage")) or "")
            except ValueError:
                continue
            if lang and lang != "en":
                rec["file_before"].setdefault(str(gs), base64.b64encode(gs.read_bytes()).decode())
                set_json_value(gs, ["Language", "TextLanguage"], "en")
                undo.append(("lang", str(gs), lang))
                rec["language_before"].setdefault(str(gs), lang)
                notes.append("게임 글자 언어를 한국어로 맞췄어요 (%s → 한국어)." % LANG_NAMES.get(lang, lang))

        progress(70, "한글패치 넣기")
        tmp = mods / (MOD_FILE + ".hps-new")
        shutil.copyfile(src, tmp)
        if sha(tmp) != rec["mod_sha256"]:
            tmp.unlink()
            raise RuntimeError("복사한 파일이 원본과 달라요. 저장 공간을 확인해 주세요.")
        os.replace(tmp, mods / MOD_FILE)
        for p in stale:
            p.unlink()
        rec["mod_path"] = str(mods / MOD_FILE)
        rec["file_after"] = {p: sha(Path(p)) for p in rec["file_before"] if Path(p).is_file()}
        write_json(game / RECORD, rec)
    except Exception as e:
        for step in reversed(undo):
            try:
                if step[0] == "meta":
                    write_atomic(game / METADATA, step[2])
                elif step[0] == "move":
                    shutil.move(step[1], step[2])
                elif step[0] == "modmode":
                    set_json_value(Path(step[1]), ["Enabled"], False, 4)
                elif step[0] == "lang":
                    set_json_value(Path(step[1]), ["Language", "TextLanguage"], step[2])
            except Exception:
                pass
        return emit({"ok": False, "error": "설치하지 못했어요: %s" % e, "code": ""}, 1)

    progress(100, "끝")
    warnings.append("게임 폴더 밖(Proton 프리픽스의 LocalLow/SeedLab/StarsandIsland)에 언어팩을 넣었어요. 제거하면 이 스크립트가 기록대로 되돌립니다.")
    files = []
    if rec.get("metadata"):
        files.append({"path": METADATA, "before": rec["metadata"]["original_sha256"], "after": rec["metadata"]["patched_sha256"],
                      "backup": META_BACKUP, "on_change": "keep"})   # 게임 업데이트가 덮어쓰면 제거 때 건드리지 않는다
    notes.insert(0, "게임 언어 목록에는 '[M] 한국어'로 보여요.")
    return emit({"ok": True, "launch_line": "", "notes": notes[:6], "warnings": warnings,
                 "receipt": {"markers": [RECORD], "files": files, "cleanup": []}})


def do_uninstall(game: Path):
    if game_running():
        return emit({"ok": False, "error": "게임이 켜져 있어요. 게임을 끈 뒤 다시 지워 주세요.", "code": ""}, 2)
    rec = read_record(game)
    if not rec:
        return emit({"ok": True, "removed": 0, "notes": ["설치 기록이 없어 지울 것이 없어요."], "warnings": []})
    notes, removed = [], 0
    try:
        info = rec.get("metadata")
        meta, bak = game / METADATA, game / META_BACKUP
        if info and meta.is_file():
            cur = sha(meta)
            if cur == info["patched_sha256"]:
                if not bak.is_file() or sha(bak) != info["original_sha256"]:
                    raise RuntimeError("의뢰 알림 원본 백업이 맞지 않아 되돌리지 못했어요.")
                write_atomic(meta, bak.read_bytes())
                removed += 1
            elif cur != info["original_sha256"]:
                notes.append("게임이 업데이트한 알림 파일은 그대로 뒀어요.")
        dd = Path(rec["data_dir"])
        mods = dd / "Mods"
        ours, _ = scan_mods(mods)
        for p in ours:
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                shutil.rmtree(p)
            removed += 1
        for m in rec.get("moved", []):
            s, d = Path(m["to"]), Path(m["from"])
            if s.exists() and not d.exists():
                shutil.move(str(s), str(d))
                notes.append("옮겨 뒀던 언어팩을 제자리로 돌렸어요: %s" % d.name)
        dis = dd / DISABLED_DIR
        if dis.is_dir() and not any(dis.iterdir()):
            dis.rmdir()
        exact = set()
        for p, text in (rec.get("file_before") or {}).items():
            if Path(p).is_file() and sha(Path(p)) == (rec.get("file_after") or {}).get(p):
                write_atomic(Path(p), base64.b64decode(text))   # 그 뒤 아무도 안 고쳤다 — 원래 파일 바이트 그대로
                exact.add(p)
        if rec.get("mod_mode_before") is False and (mods / "mod_mode.json").is_file() and str(mods / "mod_mode.json") not in exact:
            set_json_value(mods / "mod_mode.json", ["Enabled"], False, 4)
        for p, before in (rec.get("language_before") or {}).items():
            if p in exact:
                notes.append("게임 글자 언어를 설치 전으로 돌렸어요 (%s)." % LANG_NAMES.get(before, before))
                continue
            p = Path(p)
            try:
                cur = (json.loads(p.read_text("utf-8-sig")).get("Language") or {}).get("TextLanguage")
            except (OSError, ValueError):
                continue
            if cur == "en":   # 그 사이 사람이 직접 바꿨으면 건드리지 않는다
                set_json_value(p, ["Language", "TextLanguage"], before)
                notes.append("게임 글자 언어를 설치 전으로 돌렸어요 (%s)." % LANG_NAMES.get(before, before))
    except Exception as e:
        return emit({"ok": False, "error": "지우지 못했어요: %s" % e, "code": ""}, 1)   # 기록은 남긴다 — 다시 시도할 수 있게
    shutil.rmtree(game / WORK, ignore_errors=True)
    return emit({"ok": True, "removed": removed, "notes": notes[:6], "warnings": []})


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # 플러그인은 UTF-8 로 읽는다(윈도우 시험에서도 같게)
    except (AttributeError, ValueError):
        pass
    game = arg(argv, "--game")
    if not game:
        return emit({"ok": False, "error": "--game 이 필요해요.", "code": ""}, 1)
    game = Path(game)
    roots = steam_roots(arg(argv, "--steam-root"))
    if "--status" in argv:
        return do_status(game, roots)
    if "--install" in argv:
        return do_install(game, roots)
    if "--uninstall" in argv:
        return do_uninstall(game)
    return emit({"ok": False, "error": "--status / --install / --uninstall 중 하나가 필요해요.", "code": ""}, 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
