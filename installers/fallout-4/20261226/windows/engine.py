"""폴아웃 4 한글패치 설치 엔진 (표준 라이브러리만 — PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다).
Claude Opus 5.6, 2026-12-24

- 게임 원본 파일은 바꾸지 않는다. 지금 깔린 게임을 읽어 한국어 파일을 만들고 Data 폴더에 낱개로 더한다.
- 같은 자리에 다른 모드의 파일이 있으면 보관해 두고 한글패치 파일을 놓는다. 제거하면 되돌린다.
- 글꼴과 낱개 파일을 읽게 하는 설정 세 줄은 문서 폴더의 Fallout4Custom.ini 에 넣는다. 제거하면 원래 값으로 되돌린다.
- 게임 버전이 달라도 막지 않는다. 원문이 같은 줄만 한국어로 쓰고 나머지는 영어로 둔다.
- 도중에 끊겨도 기록이 남아 있어 다시 설치하거나 제거할 수 있다.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

import imgpatch
import langgen

APPID = 377160
EXE = "Fallout4.exe"
EXES = ("fallout4.exe", "fallout4launcher.exe")
STATE = ".hps-fallout4"
RECORD = STATE + "/installed.json"
ORIGINAL = STATE + "/original"
STAGE = STATE + "/stage"
ASSETS = {"strings.bin", "images.bin", "swf_plan.json", "plate.bin", "FontConfig_ko.txt", "fonts_ko.swf", "fonts_ko2.swf"}
FONTS = ("FontConfig_ko.txt", "fonts_ko.swf", "fonts_ko2.swf")
SETTINGS = (("Archive", "bInvalidateOlderFiles", "1"), ("Archive", "sResourceDataDirsFinal", ""),
            ("Fonts", "sFontConfigFile", "Interface\\FontConfig_ko.txt"))
LOGO = bytes.fromhex("66000100860606010065000040000000")     # 메인 화면의 로고 묶음(명판을 여기에 더한다)


class Problem(ValueError):
    """사용자에게 그대로 보여 줄 문장"""


# ── 경로 ─────────────────────────────────────────────────
def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def actual(base, rel):
    """base 아래의 실제 경로. 덱(리눅스)에서는 대소문자가 다른 기존 폴더·파일을 찾아 쓴다."""
    name = PurePosixPath(rel)
    if not name.parts or name.is_absolute() or ".." in name.parts or ":" in rel or "\\" in rel:
        raise Problem("설치 자료의 파일 경로가 올바르지 않습니다. " + rel)
    p = Path(base)
    for part in name.parts:
        q = p / part
        if os.name != "nt" and not q.exists() and p.is_dir():
            q = next((x for x in sorted(p.iterdir()) if x.name.casefold() == part.casefold()), q)
        p = q
    return p


def is_game(game):
    game = Path(game)
    return (game / EXE).is_file() and (game / "Data").is_dir() and any((game / "Data").glob("Fallout4 - Interface.ba2"))


def is_store(game):
    """Xbox 앱(PC 게임패스)판이나 그 DLC 폴더인지"""
    try:
        return b"BethesdaSoftworks.Fallout4" in (Path(game) / "MicrosoftGame.Config").read_bytes()
    except OSError:
        return False


def settings_dir(game):
    """Fallout4Custom.ini 가 있는 폴더"""
    name = "Fallout4 MS" if is_store(game) else "Fallout4"
    if os.name == "nt":
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf):
            raise Problem("문서 폴더를 찾지 못했습니다.")
        return Path(buf.value) / "My Games" / name
    game = Path(game)
    if game.parent.name != "common":
        raise Problem("스팀 라이브러리 안의 게임 폴더가 아닙니다.")
    home = game.parents[1] / f"compatdata/{APPID}/pfx/drive_c/users/steamuser"
    docs = next((home / n for n in ("Documents", "My Documents") if (home / n).is_dir()), home / "Documents")
    return actual(docs, "My Games/" + name)


def running(game):
    game = Path(game)
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, creationflags=0x08000000).stdout.lower()
        return any(b'"' + n.encode() + b'"' in out for n in EXES)
    for f in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if any(a.replace(b"\\", b"/").rsplit(b"/", 1)[-1].lower().decode("latin-1") in EXES for a in f.read_bytes().split(b"\0")):
                return True
        except OSError:
            continue
    return False


@contextmanager
def exclusive(game):
    game = Path(game)
    if not is_game(game):
        raise Problem("Fallout4.exe가 있는 게임 폴더를 선택해 주세요.")
    if running(game):
        raise Problem("폴아웃 4와 런처를 끈 뒤 다시 시도해 주세요.")
    state = game / STATE
    state.mkdir(exist_ok=True)
    lock = state / "lock"
    handle = open(lock, "a+b")
    try:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Problem("다른 설치 작업이 진행 중입니다.") from None
        yield
    finally:
        handle.close()
        try:
            lock.unlink()
            state.rmdir()                                    # 비었을 때만 지워진다
        except OSError:
            pass


def discover():
    """이 PC에 깔린 폴아웃 4 폴더들(스팀판 먼저, Xbox 앱판 다음)"""
    if os.name != "nt":
        return []
    import ctypes
    import winreg
    roots = []
    for hive, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(hive, key) as k:
                roots.append(Path(winreg.QueryValueEx(k, name)[0]))
        except OSError:
            pass
    libs = list(roots)
    for root in roots:
        try:
            text = (root / "steamapps/libraryfolders.vdf").read_text("utf-8", "replace")
        except OSError:
            continue
        libs += [Path(x.replace("\\\\", "\\")) for x in re.findall(r'"path"\s+"([^"]+)"', text)]
    found = [x / "steamapps/common/Fallout 4" for x in libs]
    drives = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        drive = Path(f"{chr(65 + i)}:/")
        if not drives >> i & 1 or ctypes.windll.kernel32.GetDriveTypeW(str(drive)) != 3:
            continue
        name = "XboxGames"
        try:
            b = (drive / ".GamingRoot").read_bytes()
            if b[:4] == b"RGBX":
                name = b[8:].decode("utf-16-le").split("\0")[0].strip("\\/") or name
        except (OSError, UnicodeError):
            pass
        found += sorted((drive / name).glob("*/Content"))
    out = []
    for g in found:
        try:
            if is_game(g) and g.resolve() not in out:
                out.append(g.resolve())
        except OSError:
            continue
    return out


# ── 설치 기록 ────────────────────────────────────────────
def read_record(game):
    p = Path(game) / RECORD
    if not p.is_file():
        return None
    r = json.loads(p.read_text("utf-8"))
    if r.get("appid") != APPID:
        raise Problem("설치 기록이 이 게임의 기록이 아닙니다.")
    for rel, x in r["files"].items():
        actual(game, rel)
        if not rel.casefold().startswith("data/") or not all(re.fullmatch("[0-9a-f]{64}", h) for h in x["sha"]):
            raise Problem("설치 기록이 손상되었습니다.")
    return r


def write_record(game, r):
    p = Path(game) / RECORD
    p.parent.mkdir(exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf-8")
    os.replace(t, p)


def kept_path(rel):
    """다른 모드의 파일을 보관하는 자리"""
    return ORIGINAL + "/" + hashlib.sha256(rel.casefold().encode()).hexdigest()[:32]


# ── 설정 파일 ────────────────────────────────────────────
def ini_get(text, section, key):
    """(값 | None, 그 줄의 자리)"""
    now, at = None, None
    lines = text.splitlines(keepends=True)
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("[") and "]" in s:
            now = s[1:s.index("]")].strip().casefold()
        elif now == section.casefold() and "=" in s and not s.startswith((";", "#")) and s.split("=", 1)[0].strip().casefold() == key.casefold():
            return s.split("=", 1)[1].strip(), i
    return None, at


def ini_set(text, section, key, value):
    """값을 넣거나(value=None 이면 그 줄을 뺀다) 바꾼다. 나머지 줄은 그대로 둔다."""
    nl = "\r\n" if "\r\n" in text or not text else "\n"
    old, i = ini_get(text, section, key)
    lines = text.splitlines(keepends=True)
    if i is not None:
        if value is None:
            del lines[i]
        else:
            lines[i] = lines[i][:len(lines[i]) - len(lines[i].lstrip())] + f"{key}={value}" + nl
        return "".join(lines)
    if value is None:
        return text
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("[") and "]" in s and s[1:s.index("]")].strip().casefold() == section.casefold():
            if not ln.endswith("\n"):
                lines[i] = ln + nl
            lines.insert(i + 1, f"{key}={value}{nl}")
            return "".join(lines)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += nl
    if lines and lines[-1].strip():
        lines.append(nl)
    return "".join(lines + [f"[{section}]{nl}", f"{key}={value}{nl}"])


def write_settings(path, text):
    """읽기 전용으로 잠가 둔 설정 파일도 바꾸고, 잠금은 그대로 돌려 놓는다."""
    data = text.encode("latin-1")
    mode = path.stat().st_mode if path.exists() else None
    if mode is not None and not mode & stat.S_IWRITE:
        path.chmod(mode | stat.S_IWRITE)
    fd, name = tempfile.mkstemp(prefix=".hps-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if mode is not None:
            os.chmod(name, mode)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def apply_settings(game, old):
    folder = settings_dir(game)
    p = actual(folder, "Fallout4Custom.ini")
    made = []
    for q in reversed([folder, *folder.parents]):
        if not q.exists():
            q.mkdir()
            made.append(str(q))
    text = p.read_bytes().decode("latin-1") if p.exists() else ""
    before = {(s, k): v for s, k, v in (old or {}).get("before", [])}
    rec = {"path": str(p), "created": (old or {}).get("created", not p.exists()), "folders": (old or {}).get("folders", []) + made, "before": []}
    for s, k, v in SETTINGS:
        now, _ = ini_get(text, s, k)
        # 업데이트할 때는 처음 설치하기 전 값을 이어 간다. 그사이 사용자가 바꿨으면 그 값을 새로 적는다.
        rec["before"].append([s, k, before[s, k] if (s, k) in before and now == v else now])
        if now != v:
            text = ini_set(text, s, k, v)
    write_settings(p, text)
    return rec


def restore_settings(game, rec, log):
    p = Path(rec["path"])
    if p.is_file():
        text = p.read_bytes().decode("latin-1")
        loose = any(s == "Archive" and v is None for s, _, v in rec["before"]) and loose_mods(game)
        for s, k, v in rec["before"]:
            want = next(x[2] for x in SETTINGS if x[:2] == (s, k))
            if ini_get(text, s, k)[0] != want or v == want:
                continue                                     # 사용자가 바꿨거나 원래 그 값이었다
            if s != "Archive" or v is not None or not loose:
                text = ini_set(text, s, k, v)
        if loose:
            log("다른 모드의 낱개 파일이 있어, 낱개 파일을 읽는 설정은 남겨 두었습니다.")
        # 게임이 창 위치 두 줄을 이 파일에 스스로 적는다. 우리가 만든 파일에 그것만 남았으면 파일째 지운다.
        body = [ln for ln in text.splitlines() if ln.strip() and not re.match(r"(?i)\s*(\[|ilocation [xy]\s*=)", ln)]
        if rec["created"] and not body:
            p.unlink()
        else:
            for s in {x[0] for x in SETTINGS}:               # 우리가 만든 빈 칸 제목은 치운다
                text = re.sub(rf"(?im)(?:^[ \t]*\r?\n)?^\[{s}\][ \t]*\r?\n(?=\s*(?:\[|\Z))", "", text)
            write_settings(p, text)
    for q in reversed(rec["folders"]):
        try:
            Path(q).rmdir()
        except OSError:
            pass


def loose_mods(game):
    """우리 파일을 뺀 뒤에도 Data 에 낱개 파일이 남아 있는지"""
    data = Path(game) / "Data"
    for d in data.iterdir():
        if d.is_dir() and d.name.casefold() in ("textures", "meshes", "materials", "interface", "sound", "music", "scripts", "strings", "vis", "programs"):
            if any(x.is_file() for x in d.rglob("*")):
                return True
    return False


# ── 메인 화면 명판 ───────────────────────────────────────
def swf_tags(d, p):
    while p < len(d):
        s = p
        h, = struct.unpack_from("<H", d, p)
        p += 2
        c, k = h >> 6, h & 63
        if k == 63:
            k, = struct.unpack_from("<I", d, p)
            p += 4
        yield c, s, p, p + k
        p += k
        if c == 0:
            return


def add_plate(raw, plate):
    """메인 화면 로고 묶음에 명판을 더한다. 메뉴 구조가 달라졌으면 그대로 돌려준다 → (바이트, 넣었나)"""
    if raw[:3] != b"CWS":
        return raw, False
    d = zlib.decompress(raw[8:])
    first = (5 + (d[0] >> 3) * 4 + 7) // 8 + 4
    n, = struct.unpack_from("<I", plate)
    define, place = plate[4:4 + n], plate[4 + n:]
    mine = {struct.unpack_from("<H", define, p)[0] for _, _, p, _ in swf_tags(define, 0)}
    logo, used = [], set()
    for c, s, p, e in swf_tags(d, first):
        if c in (2, 6, 7, 10, 11, 14, 20, 21, 22, 32, 33, 34, 35, 36, 37, 39, 46, 48, 60, 75, 83, 84, 87, 90, 91):
            used.add(struct.unpack_from("<H", d, p)[0])
        if c == 39 and d[p:e] == LOGO:
            logo.append((s, e))
    if len(logo) != 1 or used & mine:
        return raw, False
    (s, e), body = logo[0], LOGO[:-4] + place + LOGO[-4:]
    sprite = struct.pack("<H", 39 << 6 | min(len(body), 63)) + (struct.pack("<I", len(body)) if len(body) > 62 else b"") + body
    new = d[:s] + define + sprite + d[e:]
    return raw[:4] + struct.pack("<I", len(new) + 8) + zlib.compress(new, 9), True


# ── 한국어 파일 만들기 ───────────────────────────────────
def data_folders(game):
    """본편과 DLC 의 Data 폴더. Xbox 앱판은 DLC 가 따로 깔린다."""
    game = Path(game)
    out = [game / "Data"]
    if is_store(game):
        out += [p / "Data" for p in sorted(game.parents[1].glob("*/Content")) if p != game and is_store(p) and (p / "Data").is_dir()]
    return out


def load_assets(payload):
    with zipfile.ZipFile(payload) as z:
        man = json.loads(z.read("manifest.json"))
        if man.get("appid") != APPID or set(z.namelist()) != {"manifest.json", *ASSETS} or set(man["files"]) != ASSETS:
            raise Problem("설치 자료의 파일 목록이 맞지 않습니다. 배포물을 다시 내려받아 주세요.")
        got = {n: z.read(n) for n in ASSETS}
    if any(hashlib.sha256(b).hexdigest() != man["files"][n] for n, b in got.items()):
        raise Problem("설치 자료가 손상되었습니다. 배포물을 다시 내려받아 주세요.")
    return man, got


def generate(game, got, stage, step):
    """지금 깔린 게임을 읽어 stage 에 파일을 만든다 → (상대 경로 목록, 통계)"""
    made, stat = [], {}

    def put(rel, b):
        p = stage / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        made.append(rel)
    step(8, "게임 글 읽는 중")
    folders = data_folders(game)
    src = langgen.Game(folders[0])
    for extra in folders[1:]:
        for k, v in langgen.Game(extra).where.items():
            src.where.setdefault(k, v)
    pay = json.loads(zlib.decompress(got["strings.bin"]))
    files, st = langgen.build_strings(src, pay)
    if not files:
        raise Problem("게임에서 영어 글 파일을 찾지 못했습니다. 스팀에서 게임 언어를 영어로 두고 파일 무결성을 확인해 주세요.")
    ui, st_ui = langgen.build_ui(src, pay)
    step(30, "한국어 글 만드는 중")
    swf, st_swf = langgen.build_swf(src, json.loads(got["swf_plan.json"]))
    if "Interface/MainMenu.swf" in swf:
        swf["Interface/MainMenu.swf"], stat["plate"] = add_plate(swf["Interface/MainMenu.swf"], got["plate.bin"])
    for rel, b in {**files, **ui, **swf, **{"Interface/" + n: got[n] for n in FONTS}}.items():
        put(rel, b)
    stat["strings"] = {k: sum(x[k] for x in st.values()) for k in ("ko", "moved", "en", "empty")}
    base = [x for k, x in st.items() if k.startswith("Fallout4.")]
    stat["base"] = {k: sum(x[k] for x in base) for k in ("ko", "moved", "en")}
    stat["ui"], stat["swf"] = st_ui, st_swf
    step(40, "한글 그림 만드는 중")
    with tempfile.NamedTemporaryFile(prefix="hps-", dir=stage, delete=False) as f:
        f.write(got["images.bin"])
    try:
        done, skip = imgpatch.make(folders[0], stage, f.name, lambda i, n: step(40 + 30 * i // n, "한글 그림 만드는 중"))
    finally:
        Path(f.name).unlink()
    made += done
    stat["images"] = {"ko": len(done), "en": len(skip)}
    return made, stat


def source_mark(game):
    """게임이 업데이트됐는지 견줄 값(글이 든 묶음의 크기와 고친 시각)"""
    h = hashlib.sha256()
    for d in data_folders(game):
        for p in sorted(d.glob("*.ba2")):
            if re.fullmatch(r"(?i)(fallout4 - (interface|startup)|dlc.* - main|cc.* - main)\.ba2", p.name):
                s = p.stat()
                h.update(f"{p.name.casefold()}|{s.st_size}|{int(s.st_mtime)}\n".encode())
    return h.hexdigest()


# ── 설치 · 제거 ──────────────────────────────────────────
def install(game, payload, log=print, step=lambda n, t: None, fail_after=None):
    game = Path(game).resolve()
    with exclusive(game):
        man, got = load_assets(payload)
        first = read_record(game)
        old = first or {"files": {}, "dirs": []}
        stage = game / STAGE
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        try:
            if shutil.disk_usage(game).free < man["space"]:
                raise Problem(f"저장 공간이 모자랍니다. {man['space'] // 1_000_000}MB 이상 비워 주세요.")
            made, stat = generate(game, got, stage, step)
            step(72, "파일 확인 중")
            plan = {}
            for r in made:
                rel = "Data/" + r
                dest = actual(game, rel)
                rel = dest.relative_to(game).as_posix()
                new, prev = sha_file(stage / r), old["files"].get(rel)
                now = sha_file(dest) if dest.is_file() else None
                other = now is not None and now != new and now not in (prev or {}).get("sha", [])
                plan[rel] = {"from": r, "new": new, "now": now, "other": now if other else None, "prev": prev}
            # 먼저 무엇을 놓을지 적는다. 여기서 끊겨도 제거하거나 다시 설치하면 된다.
            rec = {"appid": APPID, "version": man["version"], "stage": man["stage"], "variant": man["variant"], "complete": False,
                   "files": {}, "dirs": list(old["dirs"]), "settings": old.get("settings"), "stat": stat, "source": source_mark(game)}
            for rel, x in plan.items():
                prev = x["prev"] or {}
                rec["files"][rel] = {"sha": sorted({x["new"], *prev.get("sha", [])}), "kept": x["other"] or prev.get("kept")}
            gone = {rel: x for rel, x in old["files"].items() if rel not in plan}
            rec["files"].update(gone)
            for rel in plan:
                for q in reversed(PurePosixPath(rel).parents):
                    if q.parts and not (game / q).exists() and q.as_posix() not in rec["dirs"]:
                        rec["dirs"].append(q.as_posix())
            write_record(game, rec)
            moved = 0
            for i, (rel, x) in enumerate(plan.items()):
                dest = game / rel
                if x["other"]:
                    keep = game / kept_path(rel)
                    keep.parent.mkdir(exist_ok=True)
                    os.replace(dest, keep)
                    moved += 1
                if x["now"] != x["new"]:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(stage / x["from"], dest)
                if fail_after == i:
                    raise OSError("모의 쓰기 오류")
                if not i % 20:
                    step(75 + 18 * i // len(plan), "게임에 넣는 중")
            for rel, x in gone.items():                      # 이번 버전에 없는 옛 파일
                put_back(game, rel, x)
                del rec["files"][rel]
            for rel, x in plan.items():
                rec["files"][rel]["sha"] = [x["new"]]
            step(95, "설정 넣는 중")
            rec["settings"] = apply_settings(game, old.get("settings"))
            rec["complete"] = True
            write_record(game, rec)
        except BaseException:
            shutil.rmtree(stage, ignore_errors=True)
            if first is None and (rec := read_record(game)):
                remove(game, rec, log, step)                 # 처음 설치하다 실패하면 설치 전으로 되돌린다
            raise
        shutil.rmtree(stage, ignore_errors=True)
        if moved:
            log(f"다른 모드의 파일 {moved}개를 보관하고 한글패치 파일로 바꿨습니다. 제거하면 되돌립니다.")
        for t in notices(rec):
            log(t)
        step(100, "설치 완료")
        log("한글패치를 설치했습니다.")
        return rec


def notices(rec):
    """설치 결과에서 사용자가 알아야 할 것"""
    s, out = rec["stat"], []
    base = s["base"]
    hit = base["ko"] + base["moved"]
    if hit < base["en"]:
        out.append("게임의 글이 영어 원본과 많이 달라 한국어가 거의 들어가지 않았습니다. 다른 한글패치를 쓰고 있다면 제거하고, "
                   "스팀에서 게임 파일 무결성을 확인한 뒤 다시 설치해 주세요.")
    elif s["strings"]["en"]:
        out.append(f"게임이 업데이트되어 새로 생긴 글 {s['strings']['en']:,}줄은 영어로 나옵니다.")
    if s["images"]["en"]:
        out.append(f"게임에서 바뀐 그림 {s['images']['en']}장은 원래 그림으로 나옵니다.")
    return out


def put_back(game, rel, x):
    """우리 파일을 빼고 보관한 것을 되돌린다 → 사용자가 바꾼 파일이라 남겼으면 True"""
    dest, keep = Path(game) / rel, Path(game) / kept_path(rel)
    if dest.is_file() and sha_file(dest) not in x["sha"]:
        keep.unlink(missing_ok=True)
        return True
    if x["kept"] and keep.is_file():
        os.replace(keep, dest)
    else:
        dest.unlink(missing_ok=True)
    return False


def remove(game, rec, log, step):
    left = []
    for i, (rel, x) in enumerate(rec["files"].items()):
        if put_back(game, rel, x):
            left.append(rel)
        if not i % 20:
            step(5 + 85 * i // len(rec["files"]), "제거하는 중")
    for d in sorted(rec["dirs"], key=len, reverse=True):
        try:
            (game / d).rmdir()                               # 비었을 때만
        except OSError:
            pass
    if rec.get("settings"):
        restore_settings(game, rec["settings"], log)
    shutil.rmtree(game / STAGE, ignore_errors=True)
    try:
        (game / ORIGINAL).rmdir()
    except OSError:
        pass
    (game / RECORD).unlink()
    return left


def uninstall(game, log=print, step=lambda n, t: None):
    """→ 남겨 둔 파일 목록 | None(설치되어 있지 않음)"""
    game = Path(game).resolve()
    with exclusive(game):
        rec = read_record(game)
        if rec is None:
            log("설치된 한글패치가 없습니다.")
            return None
        left = remove(game, rec, log, step)
        if left:
            log(f"설치한 뒤 바뀐 파일 {len(left)}개는 지우지 않았습니다.")
        step(100, "제거 완료")
        log("한글패치를 제거했습니다.")
        return left


def state(game):
    """→ {'installed', 'version', 'complete', 'stale'}. stale: 설치한 뒤 게임이 업데이트됨"""
    rec = read_record(game)
    if rec is None:
        return {"installed": False, "version": "", "complete": False, "stale": False}
    return {"installed": True, "version": rec["version"], "complete": rec["complete"], "stale": rec["source"] != source_mark(game)}
