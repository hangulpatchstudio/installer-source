"""Prehistoric Kingdom Korean patch. Shared Windows and Decky engine."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

VERSION = "20261225"
BASE = "BepInEx/plugins/Prehistoric-Kingdom-HangulPatch/"
DLL = BASE + "PrehistoricKingdom.HangulPatch.dll"
LIST = BASE + "installed_files.txt"
RECORD = BASE + "hps-install.json"
CORE = "BepInEx/core/BepInEx.dll"
CFG = "BepInEx/config/BepInEx.cfg"
# BepInEx와 플러그인이 실행 중에 만드는 기록. 우리가 넣은 로더를 지울 때 함께 지운다.
MADE = [BASE + "missing-keys.txt", "BepInEx/LogOutput.log", "BepInEx/cache"]
DEFAULT = b"[Logging.Console]\nEnabled = false\n"
LOADER_SHA = "82f9878551030f54657792c0740d9d51a09500eeae1fba21106b0c441e6732c4"
LOADER = {
    ".doorstop_version": "75a2f501000d4fe28f74bc7ee66dae5581959d28b6c44f0c1b0c05cd5ba261e6",
    "doorstop_config.ini": "4d5c6dfa0f771c6a5b1b0c559aca0bd0ece7d08b08fff894708dc3b73ce73cfc",
    "winhttp.dll": "8c6cdbc38836dee87e3368f5de1994d7c0ccebf29e4ce7aba3c0981f9375412c",
    "BepInEx/core/0Harmony.dll": "1a21cc03424fc82c3dd1346905d16494536b9595ae4162228d99fb7c285c1031",
    "BepInEx/core/0Harmony.xml": "d1f02fc3ada3a13da307de421225bfe56ebe24064370980979391c4be021672f",
    "BepInEx/core/0Harmony20.dll": "c755a5ab2712915a32f9a850d580a8c1b70ff1653bc76600f2767aa8ffccc663",
    "BepInEx/core/BepInEx.dll": "8255b28902886085c578b9e427d3073c97002db85176d2090cdeda90ef14ce70",
    "BepInEx/core/BepInEx.Harmony.dll": "00c8f2ac48593e4d45ce4eb26ce4e68b18113c5c489b38b8bf0850f65830d601",
    "BepInEx/core/BepInEx.Harmony.xml": "a04fedf08f7c81f5d01aba6f2840a7ffce50b79bbd24587d8dbe69ab73971d29",
    "BepInEx/core/BepInEx.Preloader.dll": "55d3895351a9d16b63b6f35f1c01b44ac650979e853d0bd3a442b92a082af64f",
    "BepInEx/core/BepInEx.Preloader.xml": "33275b2783b7b99495a02c098ee86d6a9a2783e884a5c9369021f20c94cf99e7",
    "BepInEx/core/BepInEx.xml": "7ba2266061b9f8a9f146218a312bfdd0d7f2b53a99a7e66c957215c6b66ca0d7",
    "BepInEx/core/HarmonyXInterop.dll": "7ce1342d3afa0334b59a3e38c0aed15e162b9abe9d46f95f34be44af47f3b493",
    "BepInEx/core/Mono.Cecil.dll": "7ae470288fff4a402899c254d0a76cefef55877f5c54f96e83c797cc5bb6e2f6",
    "BepInEx/core/Mono.Cecil.Mdb.dll": "5896d1898f616701fff18f3b2c71e6b844d2390ef9f41e1c5fccce8cb27c698e",
    "BepInEx/core/Mono.Cecil.Pdb.dll": "174db44a067f58561510af746f3caeb032037762c57a31c8d9ee32db25174984",
    "BepInEx/core/Mono.Cecil.Rocks.dll": "54ac539fb5ddc8b44c0e9acd0fcb7324f89d1a072edf8ebc1b06dd691e3d3927",
    "BepInEx/core/MonoMod.RuntimeDetour.dll": "40e49bb314391cd7bddc2644f8553eeba92c194b940836b103df16955c464e0c",
    "BepInEx/core/MonoMod.RuntimeDetour.xml": "54887808960d156550b37d602d08847607aa9e908d039f2765fb0b5e79394aa4",
    "BepInEx/core/MonoMod.Utils.dll": "9d1495f147ac93c4f81f84538c1a326e8f8a6aefc78d6289d798f3ce1162c5e9",
    "BepInEx/core/MonoMod.Utils.xml": "0577b362023a3432d6e8d7934c5eddc3e08fdbb19e191af083e341562c5ede38",
    "BepInEx/config/BepInEx.cfg": "b3dcf3d60eeaadb408d277d14418c6a487cd75bfe8a36f18f834084ba8d408df"
}
PLUGIN = {
    "PrehistoricKingdom.HangulPatch.dll": "43174d4e1cacb3c7a27b0e5895fcc63960518bc8f3560388117150bdc8a11ccc",
    "translations.json": "9b79151055817a8f75e0e824f49297edce4cb72edfc7649b9e4260f73033f69e",
    "display-translations.json": "fa67995c1c32b194af4873d2926d1227bee85bdb4ddbb6c09fdabaa1de71fbb9",
    "korean-font.bundle": "0dc7ba1d6cc38266119393209cb0ae2816f09f3ac4359924893b2590fbe9ed5a",
    "credit-overlay.png": "9c38ea6dffa0023954f27200841fd7c648d39a866074337a8241b60ed90ce616"
}
# 게임은 이 두 자리의 DLL을 BepInEx/core보다 먼저 읽는다. 원래 게임에는 아래 이름의 파일이 없다.
EARLY = ("", "Prehistoric Kingdom_Data/Managed")
STRAY = ("monomod", "0harmony", "harmonyx", "mono.cecil", "bepinex")
LAUNCH = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def game_ok(root):
    return ((root / "Prehistoric Kingdom.exe").is_file() and
            (root / "Prehistoric Kingdom_Data/Managed/Assembly-CSharp.dll").is_file())


def strays(root):
    """다른 모드 도구가 남긴 파일. 찾기만 하고 지우거나 옮기지 않는다."""
    return [p.relative_to(root).as_posix() for d in EARLY if (root / d).is_dir()
            for p in sorted((root / d).iterdir())
            if p.suffix.lower() == ".dll" and p.name.lower().startswith(STRAY) and p.is_file()]


def stray_notes(root):
    found = strays(root)
    if not found:
        return []
    return ["예전 모드 도구의 파일이 남아 있어 한글이 나오지 않을 수 있습니다. 아래 파일을 게임 폴더 밖으로 옮겨 주세요."] + (
        found if len(found) <= 5 else found[:4] + ["외 %d개" % (len(found) - 4)])


def safe(root, name):
    # Only constants from this source reach this function.
    target = root / name
    for item in (target, *target.parents):
        if item == root:
            break
        if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
            raise ValueError("연결된 폴더나 파일에는 설치할 수 없습니다. " + str(item))
    if not target.resolve().is_relative_to(root):
        raise ValueError("게임 폴더 밖을 가리키는 경로입니다.")
    return target


def write(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def commit(root, changes):
    undo = {}
    try:
        for name, data in changes.items():
            path = safe(root, name)
            old = path.read_bytes() if path.is_file() else None
            if old != data:
                write(path, data)
                undo[path] = old
    except Exception:
        for path, old in reversed(list(undo.items())):
            write(path, old)
        raise


def operate(game, here, action):
    root = Path(game).resolve()
    here = Path(here)
    if not game_ok(root):
        raise ValueError("Prehistoric Kingdom.exe와 게임 데이터가 있는 폴더를 선택해 주세요.")
    plugin = {BASE + k: v for k, v in PLUGIN.items()}
    for key in [*plugin, LIST, RECORD, *LOADER]:
        safe(root, key)
    record = root / RECORD
    state = json.loads(record.read_text("utf-8")) if record.exists() else {}
    owned = state.get("files", {})
    # Carry ownership of an earlier official installation only for matching loader files.
    legacy = (root / LIST).is_file() and not state and (root / DLL).is_file()
    if legacy:
        prior = set((root / LIST).read_text("utf-8-sig").replace("\\", "/").splitlines())
        owned = {k: v for k, v in LOADER.items() if k in prior}
    def same(name, digest):
        path = root / name
        return path.is_file() and sha(path.read_bytes()) == digest
    # BepInEx는 첫 실행 때 설정 파일을 다시 쓴다. 우리가 넣은 설정이면 내용이 달라져도 우리 것으로 본다.
    loader = {k: v for k, v in LOADER.items() if owned.get(k) == v and (same(k, v) or k == CFG and (root / k).is_file())}
    if action == "status":
        installed = (root / DLL).is_file() or record.exists()
        current = installed and all(same(k, v) for k, v in plugin.items())
        return dict(ok=True, installed=installed, blocked="", code="", notes=stray_notes(root),
                    version=VERSION if current else state.get("version", ""),
                    verified=current and (root / CORE).is_file() and (root / "winhttp.dll").is_file())
    if action == "uninstall":
        if not (state or legacy or same(DLL, plugin[DLL])):
            if (root / DLL).exists():
                raise ValueError("설치 기록이 없어 이전 파일을 안전하게 제거할 수 없습니다.")
            return dict(ok=True, removed=0, notes=[], warnings=[])
        changes = {}
        warnings = []
        for k, v in plugin.items():
            if (root / k).is_file():
                if not (legacy or same(k, owned.get(k, v)) or same(k, v)):
                    raise ValueError("설치 후 달라진 파일입니다. 먼저 별도로 보관해 주세요. " + k)
                changes[k] = None
        other = any(p for d in ("plugins", "patchers") for p in (root/"BepInEx"/d).rglob("*.dll")
                    if p.relative_to(root).as_posix() not in changes)
        if other or any(k in owned and k not in loader and (root/k).exists()
                        for k in LOADER if k != CFG):
            warnings.append("다른 모드 또는 변경된 파일이 있어 BepInEx를 보존했습니다.")
        else:
            changes.update({k: None for k in loader})
            if CORE in loader:
                for k in MADE:
                    path = safe(root, k)
                    found = [path] if path.is_file() else path.rglob("*") if path.is_dir() else []
                    changes.update({f.relative_to(root).as_posix(): None for f in found if f.is_file()})
        for k in [LIST, RECORD]:
            if (root/k).is_file():
                changes[k] = None
        commit(root, changes)
        for d in [BASE, "BepInEx/plugins", "BepInEx/patchers", "BepInEx/cache", "BepInEx/config", "BepInEx/core", "BepInEx"]:
            try:
                (root/d).rmdir()
            except OSError:
                pass
        return dict(ok=True, removed=len(changes), notes=[], warnings=warnings)
    if action != "install":
        raise ValueError("설치 동작을 지정해 주세요.")
    changes = {}
    if (root / CORE).is_file():
        if not (root / "winhttp.dll").is_file() or not (root/"doorstop_config.ini").is_file():
            raise ValueError("기존 BepInEx의 winhttp.dll과 doorstop_config.ini를 확인해 주세요.")
    else:
        archive = here / "bepinex/BepInEx_win_x64.zip"
        if sha(archive.read_bytes()) != LOADER_SHA:
            raise ValueError("BepInEx 파일이 손상되었습니다. 압축을 다시 풀어 주세요.")
        with zipfile.ZipFile(archive) as zf:
            for name, digest in LOADER.items():
                if (root / name).exists():
                    if name == CFG or same(name, digest):
                        continue
                    raise ValueError("기존 파일과 충돌합니다. " + name)
                changes[name] = DEFAULT if name == CFG else zf.read(name)
                if sha(changes[name]) != digest:
                    raise ValueError("로더 파일 검증 실패. " + name)
                loader[name] = digest
    for name, digest in PLUGIN.items():
        data = (here / "plugin" / name).read_bytes()
        if sha(data) != digest:
            raise ValueError("한글패치 파일 검증 실패. " + name)
        changes[BASE + name] = data
    files = {**loader, **plugin}
    changes[LIST] = ("# Prehistoric Kingdom Korean Patch " + VERSION + "\n" +
                     "\n".join(sorted(files)) + "\n").encode()
    changes[RECORD] = json.dumps(dict(version=VERSION, files=files), indent=2).encode()
    commit(root, changes)
    files.update({k: sha(changes[k]) for k in [LIST, RECORD]})
    receipt = dict(markers=[DLL], cleanup=[], files=[
        dict(path=k, before=None, after=v, on_change="keep") for k, v in files.items()])
    notes = stray_notes(root)
    return dict(ok=True, launch_line=LAUNCH, notes=notes, warnings=notes, receipt=receipt)


def main(here=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    for op in ("status", "install", "uninstall"):
        group.add_argument("--"+op, action="store_const", const=op, dest="op")
    parser.add_argument("--game", required=True)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--steam-root")
    args, _ = parser.parse_known_args()
    try:
        if args.op != "status" and not args.yes:
            raise ValueError("작업을 확인하려면 --yes가 필요합니다.")
        result = operate(args.game, here or Path(__file__).resolve().parent, args.op)
    except Exception as exc:
        result = dict(ok=False, error=str(exc), code="install_error")
    if sys.stdout:
        print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
