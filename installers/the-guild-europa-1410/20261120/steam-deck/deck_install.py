"""더 길드1 리메이크: 유로파 1410 한글패치 — 스팀덱 설치 스크립트 (덱 설치 규약 deck/CONTRACT_DECK_SCRIPT.md).

표준 라이브러리만 쓴다. 게임 폴더 밖은 건드리지 않는다.
- 설치: 같은 폴더 files/ 의 패치 파일 셋(Europa1410-Windows_P.pak/.utoc/.ucas)을 manifest.json 의 sha256 으로 확인한 뒤
  <게임>/Europa1410/Content/Paks/ 에 넣는다. 같은 이름의 남의 파일이 있으면 ASCII 이름 백업 폴더에 옮겨 두고 제거 때 되돌린다.
- 한국어: 실행 옵션 `-culture=ko` 한 줄(launch_line) — 플러그인이 얹고 제거 때 걷어낸다.
- 기록: <게임>/hps_europa1410_deck.json (영수증 markers 에도 넣는다).

    python3 deck_install.py --status|--install --yes|--uninstall --yes --json --game <게임폴더>
"""
import argparse, hashlib, json, os, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAKS = "Europa1410/Content/Paks"
BASE_PAK = PAKS + "/Europa1410-Windows.pak"
NAMES = ["Europa1410-Windows_P.pak", "Europa1410-Windows_P.utoc", "Europa1410-Windows_P.ucas"]
RECORD = "hps_europa1410_deck.json"
BACKUP = "hps_europa1410_backup"
LAUNCH = "%command% -culture=ko"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def manifest():
    return json.loads((HERE / "manifest.json").read_text("utf-8"))


def check_game(game):
    if not (game / BASE_PAK).is_file():
        raise LookupError(f"게임 폴더가 아닙니다 — {BASE_PAK} 가 없습니다: {game}")


def load_record(game):
    p = game / RECORD
    return json.loads(p.read_text("utf-8")) if p.is_file() else None


def status(game):
    check_game(game)
    r = load_record(game)
    installed = bool(r) and all((game / f["path"]).is_file() for f in r["files"])
    return {"ok": True, "installed": installed, "version": (r or {}).get("version", ""), "blocked": "", "code": "", "notes": []}


def install(game):
    check_game(game)
    m = manifest()
    want = m["files"]
    for n in NAMES:   # 받은 묶음이 manifest 와 같은지 먼저 본다
        if sha(HERE / "files" / n) != want[n]:
            raise ValueError(f"패치 파일 해시가 manifest 와 다릅니다: {n}")
    old = load_record(game)
    old_after = {f["path"]: f["after"] for f in (old or {}).get("files", [])}
    old_backup = {f["path"]: f for f in (old or {}).get("files", []) if f.get("before")}
    files = []
    for n in NAMES:
        rel = f"{PAKS}/{n}"
        dst = game / rel
        entry = {"path": rel, "before": None, "after": want[n], "on_change": "keep"}
        if rel in old_backup:                        # 지난 설치가 남의 파일을 백업해 둔 자리 — 그 백업을 그대로 잇는다
            entry["before"], entry["backup"] = old_backup[rel]["before"], old_backup[rel]["backup"]
        elif dst.is_file() and sha(dst) != old_after.get(rel):
            if sha(dst) == want[n]:
                pass                                 # 이미 같은 파일 — PC 설치기 등으로 깔린 같은 판
            else:                                    # 남의 파일(또는 다른 판) — 옮겨 두고 제거 때 되돌린다
                b = f"{BACKUP}/{n}"
                (game / BACKUP).mkdir(exist_ok=True)
                entry["before"], entry["backup"] = sha(dst), b
                shutil.move(str(dst), str(game / b))
        tmp = dst.with_name(dst.name + ".hps_tmp")
        shutil.copyfile(HERE / "files" / n, tmp)
        os.replace(tmp, dst)
        if sha(dst) != want[n]:
            raise IOError(f"복사한 파일 해시가 다릅니다: {rel}")
        files.append(entry)
    rec = {"version": m["version"], "game_version": m.get("game_version", ""), "files": files}
    (game / RECORD).write_text(json.dumps(rec, ensure_ascii=False, indent=1), "utf-8")
    return {"ok": True, "launch_line": LAUNCH,
            "notes": [f"한글패치 {m['version']} · {m.get('tr_round', '')}차 검수본을 설치했습니다.",
                      "게임을 실행하면 바로 한국어로 나옵니다(실행 옵션 -culture=ko)."],
            "warnings": [],
            "receipt": {"markers": [RECORD, f"{PAKS}/{NAMES[0]}"], "files": files, "cleanup": [RECORD]}}


def uninstall(game):
    check_game(game)
    r = load_record(game)
    if not r:
        return {"ok": True, "removed": 0, "notes": ["설치 기록이 없어 지울 것이 없습니다."], "warnings": []}
    removed, warnings = 0, []
    for f in r["files"]:
        dst = game / f["path"]
        if dst.is_file():
            if sha(dst) == f["after"]:
                dst.unlink(); removed += 1
            else:
                warnings.append(f"설치 뒤 바뀐 파일은 지우지 않았습니다: {f['path']}")
        if f.get("before"):
            b = game / f["backup"]
            if b.is_file() and not dst.exists():
                shutil.move(str(b), str(dst))
            elif not b.is_file():
                warnings.append(f"원래 파일 백업이 없습니다: {f['backup']}")
    bdir = game / BACKUP
    if bdir.is_dir() and not any(bdir.iterdir()):
        bdir.rmdir()
    (game / RECORD).unlink(missing_ok=True)
    return {"ok": True, "removed": removed, "notes": [], "warnings": warnings}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--game", required=True)
    for a in ("--status", "--install", "--uninstall", "--yes", "--json"):
        p.add_argument(a, action="store_true")
    args, _ = p.parse_known_args()
    game = Path(args.game).resolve()
    code = 0
    try:
        if args.status:
            out = status(game)
        elif args.install or args.uninstall:
            if not args.yes:
                raise ValueError("--yes 가 필요합니다")
            out = install(game) if args.install else uninstall(game)
        else:
            raise ValueError("--status / --install / --uninstall 중 하나가 필요합니다")
    except LookupError as e:
        out, code = {"ok": False, "error": str(e), "code": "game_not_found"}, 3
    except Exception as e:
        out, code = {"ok": False, "error": str(e), "code": "install_error"}, 1
    print(json.dumps(out))   # ASCII 이스케이프 — 어떤 콘솔 인코딩에서도 안 깨진다
    return code


if __name__ == "__main__":
    sys.exit(main())
